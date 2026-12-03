"""Execute real ARM slider parser and motion, including rejected frames."""
from firmware_emulator import *


def tick(m,ms):
    prior=m.var('g_pca9685_cheek_state');m.service(ms)
    m.call('SerialCommand_ReportCheekCompletion',prior)


def pair(m):return m.var('g_pca9685_ch12_pulse_us'),m.var('g_pca9685_ch14_pulse_us')


m=fresh();before=m.transfers;m.send('?\n')
check('capability query is read only',m.transfers==before and m.tx==['CAP CHEEK_SLIDER V1 RANGE=0-60\r\n'])
for angle in range(61):
    for ending in ('\n','\r\n'):
        m=fresh();start=m.transfers;other=[m.channel(c) for c in range(16)];extra=bytes(m.extra_regs)
        m.send(f'@C123,{angle}'+ending)
        check('slider accepts bounded angle '+str((angle,repr(ending))),m.tx[-1]==f'30 ACK 123 {angle}/{180-angle}\r\n' and m.transfers==start)
        samples=[pair(m)]
        for _ in range(60):tick(m,10);samples.append(pair(m))
        target=(500+(2000*angle+90)//180,500+(2000*(180-angle)+90)//180)
        check('exact final PWM and DONE '+str((angle,repr(ending))),pair(m)==target and m.tx[-1]==f'30 DONE 123 {angle}/{180-angle}\r\n')
        check('bounded trajectory '+str(angle),all(500<=l<=target[0] and target[1]<=r<=2500 for l,r in samples))
        check('only cheek channels changed '+str(angle),all(m.channel(c)==other[c] for c in range(16) if c not in (12,14)) and bytes(m.extra_regs)==extra)

bad=('@C1,61','@C1,999','@C1,-1','@C1,1.5','@C1,','@C,15','@C65536,15','@C1,15x','@X1,15','@C1,1522','@C1,15\r2','@C'+'1'*40+',15')
for frame in bad:
    m=fresh();n=m.transfers;m.send(frame+'\n');tick(m,2000)
    check('invalid frame never executes numeric suffix '+repr(frame),m.transfers==n and pair(m)==(500,2500) and m.var('g_serial_command_count')==0 and m.tx[-1].startswith('30 ERROR'))
    m.send('@C2,15\n');tick(m,150)
    check('newline restores clean framing '+repr(frame),pair(m)==(667,2333) and m.tx[-1]=='30 DONE 2 15/165\r\n')

for start in (1000,0xffffff80):
    m=fresh();m.now=start;m.send('@C1,');m.now+=250;m.send('15\n');tick(m,1000)
    check('frame deadline and wrap prevents movement '+str(start),pair(m)==(500,2500) and m.var('g_serial_command_count')==0)
    m.send('@C2,60\n');tick(m,599);check('no early done '+str(start),m.var('g_pca9685_cheek_state')==1)
    tick(m,1);check('600ms full-travel completion across wrap '+str(start),pair(m)==(1167,1833))

for error in ('hal','overrun'):
    m=fresh();m.send('@C1,');n=m.transfers
    if error=='hal':m.uart_status=1;m.poll_after(1);m.uart_status=0
    else:m.u.mem_write(0x40013800,(8).to_bytes(4,'little'));m.poll_after(1);m.u.mem_write(0x40013800,bytes(4))
    m.send('15\n');tick(m,1000)
    check('RX error discards rest of frame '+error,m.transfers==n and not any(' ACK ' in r for r in m.tx))

m=fresh();m.send('@C1,60\n');tick(m,50);middle=pair(m);m.send('@C2,5\n')
check('retarget starts from current PWM without jump',pair(m)==middle)
tick(m,150)
check('latest target wins without old completion',pair(m)==(556,2444) and m.tx[-1]=='30 DONE 2 5/175\r\n' and not any(r.startswith('30 DONE 1') for r in m.tx))
m=fresh();m.send('@C1,15\n');tick(m,100);m.send('@C2,15\n');tick(m,50)
check('same target does not postpone completion',pair(m)==(667,2333) and m.tx[-1]=='30 DONE 2 15/165\r\n')
for legacy in ('26','27'):
    m=fresh();m.send(legacy);m.send('@C1,30\n')
    check('legacy timed motion rejects conflicting slider '+legacy,m.tx[-1]=='30 BUSY\r\n')
for legacy,target in (('2\n',(1167,1833)),('3',(500,2500))):
    m=fresh();m.send('@C1,30\n');tick(m,50);m.send(legacy);tx=list(m.tx);n=m.transfers;tick(m,2000)
    check('manual legacy command cancels slider '+legacy,pair(m)==target and m.transfers==n and m.tx==tx)
m=fresh();m.send('@C1,30\n');tick(m,50);m.init();n=m.transfers;tick(m,1000)
check('reset cancels slider with no replay',pair(m)==(500,2500) and m.transfers==n)
for index in (1,2):
    for persistent in (False,True):
        m=fresh();m.send('@C1,60\n');m.fail_at=m.transfers+index;m.fail_forever=persistent;tick(m,50)
        check('partial I2C failure blocks DONE '+str((index,persistent)),m.state==4 and m.tx[-1]=='30 ERROR I2C; OUTPUT NOT GUARANTEED\r\n')
        n=m.transfers;m.send('@C2,20\n');tick(m,1000)
        check('fault blocks retarget and retry',m.transfers==n)

report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False,'method':'Production ARM binary in Unicorn; framed slider protocol, bounds, latest-target trajectories, RX errors, timing wrap, legacy compatibility and I2C faults.'}
(PROJECT/'Objects/cheek_slider_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'slider firmware checks')
