"""ARM combined mouth lift: one ratio-controlled trajectory on four outputs."""
from firmware_emulator import *
from itertools import product

HOME=(500,500,2500,2500)
def pose(m):return tuple(m.var('g_pca9685_pwm%d_pulse_us'%ch) for ch in (21,22,23,24))
def tick(m,ms):
    before=m.var('g_pca9685_corner_state');m.service(ms)
    m.call('SerialCommand_ReportMouthPullCompletion',before)
def expected(pull):
    values=(pull*10,pull*4,1800-pull*10,1800-pull*4)
    return tuple(500+(2000*v+900)//1800 for v in values)
def reply(kind,seq,pull):return f'32 {kind} {seq} {pull*10}/{pull*4}/{1800-pull*10}/{1800-pull*4}\r\n'

m=fresh();n=m.transfers;m.send('^\n')
check('mouth capability read only',m.transfers==n and m.tx==['CAP MOUTH_LIFT V1 RANGE=0-50 PULL=0-20\r\n'])
for pull,ending in product(range(51),('\n','\r\n')):
    m=fresh();primary=bytes(m.regs);outside=bytes(m.extra_regs[:22])+bytes(m.extra_regs[38:]);n=m.transfers
    m.send(f'@L123,{pull}'+ending)
    check('single frame schedules whole gesture '+str((pull,repr(ending))),m.tx[-1]==reply('ACK',123,pull) and m.transfers==n and pose(m)==HOME)
    target=expected(pull);previous=HOME;last_done=None
    for index in range(30):
        tick(m,20);current=pose(m)
        assert all(min(HOME[i],target[i])<=current[i]<=max(HOME[i],target[i]) for i in range(4))
        assert current[0]>=previous[0] and current[1]>=previous[1] and current[2]<=previous[2] and current[3]<=previous[3]
        # All four channels share one normalized progress (within rounding).
        if target[1]!=500:
            fraction=(current[1]-500)/(target[1]-500)
            assert all(abs(current[i]-(HOME[i]+(target[i]-HOME[i])*fraction))<=3 for i in range(4))
        previous=current
    check('four mirrored endpoints and one DONE '+str(pull),pose(m)==target and m.tx[-1]==reply('DONE',123,pull) and sum(r.startswith('32 DONE') for r in m.tx)==1)
    check('other channels unaffected '+str(pull),bytes(m.regs)==primary and bytes(m.extra_regs[:22])+bytes(m.extra_regs[38:])==outside)
    n=m.transfers;tick(m,5000);check('hold produces no delayed writes '+str(pull),m.transfers==n)

for frame in ('@L1,51','@L1,60','@L1,-1','@L1,2.5','@L1,','@L65536,20','@L1,2522','@L1,20x','@L1,20\r2','@L'+('3'*40)):
    m=fresh();n=m.transfers;m.send(frame+'\n');tick(m,1000)
    check('malformed frame has no suffix movement '+repr(frame),m.transfers==n and pose(m)==HOME and m.var('g_serial_command_count')==0 and 'ERROR' in m.tx[-1])
    m.send('@L2,25\n');tick(m,600);check('clean recovery '+repr(frame),pose(m)==expected(25))

for start in (1000,0xffffff80):
    m=fresh();m.now=start;m.send('@L1,50\n');tick(m,599)
    check('full travel not complete early '+str(start),m.var('g_pca9685_corner_state')==1)
    tick(m,1);check('600ms full travel wrap '+str(start),pose(m)==expected(50) and m.tx[-1]==reply('DONE',1,50))
    m=fresh();m.now=start;m.send('@L1,');m.now+=250;m.send('25\n');tick(m,1000)
    check('timed-out frame inert '+str(start),pose(m)==HOME and m.var('g_serial_command_count')==0)

m=fresh();m.send('@L1,50\n');tick(m,100);current=pose(m);m.send('@L2,5\n')
check('retarget no jump',pose(m)==current);tick(m,600)
check('retarget cancels previous done',pose(m)==expected(5) and m.tx[-1]==reply('DONE',2,5) and not any(r.startswith('32 DONE 1') for r in m.tx))
m=fresh();m.send('@L1,5\n');tick(m,100);m.send('@L2,5\n');tick(m,50)
check('same target keeps deadline with latest sequence',pose(m)==expected(5) and m.tx[-1]==reply('DONE',2,5))
for legacy,target in (('22',(722,1056,2278,1944)),('23',HOME)):
    m=fresh();m.send('@L1,25\n');tick(m,80);m.send(legacy);n=m.transfers;tx=list(m.tx);tick(m,2000)
    check('legacy pose cancels slider '+legacy,pose(m)==target and m.transfers==n and m.tx==tx)
m=fresh();m.send('@L1,50\n');tick(m,80);m.init();n=m.transfers;tick(m,1000)
check('reinit cancels slider',pose(m)==HOME and m.transfers==n and m.var('g_pca9685_corner_state')==0)
m=fresh();m.send('@L1,25\n');m.send('19');m.send('24');m.send('@C2,15\n');m.send('1\n');tick(m,600)
check('other motions remain independent',pose(m)==expected(25) and m.var('g_pca9685_blink_completed')==1 and m.var('g_pca9685_ch12_pulse_us')==667 and m.var('g_pca9685_pwm25_pulse_us')==1167)
m=fresh();m.send('@L1,50\n');m.send('21');tick(m,600)
check('PWM17 sweep independent of corner motion',pose(m)==expected(50) and m.var('g_pca9685_extra_state')!=0)

for index,status,persistent in product(range(1,5),(1,2,3),(False,True)):
    m=fresh();m.send('@L1,50\n');primary=bytes(m.regs);m.fail_at=m.transfers+index;m.fail_status=status;m.fail_forever=persistent;tick(m,300)
    check('partial write fault latches and no DONE '+str((index,status,persistent)),m.var('g_pca9685_corner_state')==2 and m.tx[-1]=='32 ERROR ADDR=0x41; OUTPUT NOT GUARANTEED\r\n' and bytes(m.regs)==primary)
    n=m.transfers;m.send('@L2,10\n');tick(m,1000)
    check('fault blocks retry',m.transfers==n)
    m.fail_at=None;m.fail_forever=False;check('explicit reset recovers',m.init()==0 and pose(m)==HOME)
m=Machine();m.extra_present=False;m.init();n=m.transfers;m.send('@L1,20\n')
check('missing board cannot ACK',m.transfers==n and m.tx[-1]=='32 ERROR ADDR=0x41; RESET AFTER CHECK\r\n')

# Exercise the actual IRQ buffer with a complete mouth frame.
m=fresh();m.mock_uart_reader=False
for byte in b'@L9,25\n':
    m.u.mem_write(0x40013800,struct.pack('<I',0x20));m.u.mem_write(0x40013804,struct.pack('<I',byte))
    m.call('USART1_IRQHandler');m.u.mem_write(0x40013800,bytes(4))
for _ in range(30):m.call('SerialCommand_Poll')
tick(m,600)
check('actual IRQ buffered combined frame',m.tx==[reply('ACK',9,25),reply('DONE',9,25)] and pose(m)==expected(25))
# Switch the shared channels between two independent gesture ratios.
for first,second,last_code in (('M','L',32),('L','M',31)):
    m=fresh();m.send(f'@{first}1,40\n');tick(m,80);before=pose(m)
    m.send(f'@{second}2,25\n')
    check('ratio switch starts at current pose '+first+second,pose(m)==before)
    tick(m,600)
    target=expected(25) if second=='L' else (611,778,2389,2222)
    check('ratio switch reaches correct four targets '+first+second,pose(m)==target and m.tx[-1].startswith(f'{last_code} DONE 2 ')
          and not any(' DONE 1 ' in r for r in m.tx))

report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False,'method':'Actual production ARM: combined ratio, fractional lift, four shared trajectories, mirror, limits, retarget, timeout, fault, IRQ, cancellation and isolation.'}
(PROJECT/'Objects/mouth_lift_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'combined mouth-lift checks')
