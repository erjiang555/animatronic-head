"""Execute actual ARM mouth-opening slider, bounds, isolation and cancellation."""
from firmware_emulator import *
from itertools import product

def pulse(m):return m.var('g_pca9685_ch6_pulse_us')
def target(value):return 500+(2000*value+900)//1800
def tick(m,ms):
    prev=m.var('g_pca9685_jaw_slider_state');m.service(ms);m.call('SerialCommand_ReportJawCompletion',prev)
def reply(kind,seq,value):return f'36 {kind} {seq} {value}\r\n'

m=fresh();n=m.transfers;m.send('%\n')
check('capability query read only',m.transfers==n and m.tx==['CAP JAW_SLIDER V1 RANGE=72-500 UNIT=0.1DEG\r\n'])
for value in range(72,501):
    m=fresh();primary=bytes(m.regs);extra=bytes(m.extra_regs);n=m.transfers
    ending='\r\n' if value%2 else '\n';m.send(f'@J7,{value}'+ending)
    check('accept absolute tenths without jump '+str(value),m.tx[-1]==reply('ACK',7,value) and m.transfers==n and pulse(m)==580)
    tick(m,1200)
    check('exact endpoint and single DONE '+str(value),pulse(m)==target(value) and m.tx[-1]==reply('DONE',7,value) and m.var('g_pca9685_jaw_slider_completed')==1)
    check('only PWM7 changed '+str(value),bytes(m.extra_regs)==extra and all(m.channel(c)==list(primary[6+4*c:10+4*c]) for c in range(16) if c!=6))
    n=m.transfers;tick(m,5000);check('endpoint held without new writes '+str(value),m.transfers==n)

for start_value,end_value in product((72,152,300,500),(72,100,152,300,301,500)):
    m=fresh();m.send(f'@J1,{start_value}\n');tick(m,1200);start=pulse(m);m.send(f'@J2,{end_value}\n');samples=[start]
    for _ in range(60):tick(m,20);samples.append(pulse(m))
    end=target(end_value)
    check('bounded monotonic smooth trajectory '+str((start_value,end_value)),samples[-1]==end and all(min(start,end)<=x<=max(start,end) for x in samples)
          and all((b-a)*(end-start)>=0 for a,b in zip(samples,samples[1:])) and max(abs(b-a) for a,b in zip(samples,samples[1:]))<=14)

for frame in ('@J1,0','@J1,71','@J1,501','@J1,999','@J1,-1','@J1,7.2','@J1,','@J65536,72','@J1,72x','@J1,726','@J'+('1'*40)):
    m=fresh();n=m.transfers;m.send(frame+'\n');tick(m,1000)
    check('bad frame cannot trigger legacy suffix '+frame,m.transfers==n and m.var('g_serial_command_count')==0 and 'ERROR' in m.tx[-1])
    m.send('@J2,72\n');tick(m,600);check('clean recovery '+frame,m.tx[-1]==reply('DONE',2,72))
for start in (1000,0xffffff80):
    m=fresh();m.now=start;m.send('@J1,500\n');tick(m,1128)
    check('50deg retains original speed '+str(start),m.var('g_pca9685_jaw_slider_state')==1)
    tick(m,1);check('50deg exact completion and wrap '+str(start),pulse(m)==1056 and m.tx[-1]==reply('DONE',1,500))
    m=fresh();m.now=start;m.send('@J1,300\n');tick(m,599)
    check('full travel no early completion '+str(start),m.var('g_pca9685_jaw_slider_state')==1)
    tick(m,1);check('600ms wrap-safe completion '+str(start),pulse(m)==833 and m.tx[-1]==reply('DONE',1,300))
    m=fresh();m.now=start;m.send('@J1,');m.now+=250;m.send('152\n');tick(m,1000)
    check('expired frame inert '+str(start),pulse(m)==580 and m.var('g_serial_command_count')==0)
m=fresh();m.send('@J1,500\n');tick(m,100);p=pulse(m);m.send('@J2,100\n')
check('retarget no jump',pulse(m)==p);tick(m,600)
check('latest target supersedes old DONE',pulse(m)==611 and m.tx[-1]==reply('DONE',2,100) and not any(' DONE 1 ' in r for r in m.tx))
m=fresh();m.send('@J1,80\n');tick(m,100);m.send('@J2,80\n');tick(m,50)
check('identical target does not delay completion',m.tx[-1]==reply('DONE',2,80))
for cmd,expected in (('6',580),('7',669)):
    m=fresh();m.send('@J1,300\n');tick(m,100);m.send(cmd);n=m.transfers;tx=list(m.tx);tick(m,2000)
    check('manual command cancels slider '+cmd,pulse(m)==expected and m.transfers==n and m.tx==tx and m.var('g_pca9685_jaw_slider_state')==0)
m=fresh();m.send('@J1,300\n');tick(m,300);m.send('8')
for _ in range(600):tick(m,20)
check('mouth cycles cancel slider and end closed',m.var('g_pca9685_jaw_slider_state')==0 and m.var('g_pca9685_mouth_completed')==1 and pulse(m)==580 and not any(r.startswith('36 DONE') for r in m.tx))
m=fresh();m.send('8');m.send('@J1,300\n');check('active cycles reject slider',m.tx[-1]=='36 BUSY\r\n')
m=fresh();m.send('@J1,300\n');tick(m,100);m.init();n=m.transfers;tick(m,2000)
check('reinit cancels slider',pulse(m)==580 and m.transfers==n)
m=fresh();m.send('@J1,300\n');m.send('1\n');m.send('@M2,5\n');m.send('@B3,20\n');tick(m,600)
check('other face functions independent',pulse(m)==833 and m.var('g_pca9685_blink_completed')==1 and m.var('g_pca9685_pwm22_pulse_us')==556 and m.var('g_pca9685_ch8_pulse_us')==1967)
for status,persistent in product((1,2,3),(False,True)):
    m=fresh();m.send('@J1,300\n');m.fail_at=m.transfers+1;m.fail_status=status;m.fail_forever=persistent;tick(m,100)
    check('I2C error cannot report success '+str((status,persistent)),m.state==4 and m.var('g_pca9685_jaw_slider_state')==2 and m.tx[-1]=='36 ERROR I2C; OUTPUT NOT GUARANTEED\r\n')
    n=m.transfers;m.send('@J2,72\n');tick(m,1000);check('fault blocks retry',m.transfers==n)
    m.fail_at=None;m.fail_forever=False;check('reset recovers mouth',m.init()==0 and pulse(m)==580)
m=fresh();m.mock_uart_reader=False
for byte in b'@J9,153\n':
    m.u.mem_write(0x40013800,struct.pack('<I',0x20));m.u.mem_write(0x40013804,struct.pack('<I',byte));m.call('USART1_IRQHandler');m.u.mem_write(0x40013800,bytes(4))
for _ in range(30):m.call('SerialCommand_Poll')
tick(m,600);check('actual IRQ frame preserves fractional angle',m.tx==[reply('ACK',9,153),reply('DONE',9,153)] and pulse(m)==670)
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False,'method':'Actual ARM PWM7 absolute7.2..50deg; every0.1deg endpoint, smooth trajectories, error bounds, isolation, retarget, cycles, legacy override, IRQ, I2C faults and reset.'}
(PROJECT/'Objects/jaw_slider_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'jaw slider firmware checks')
