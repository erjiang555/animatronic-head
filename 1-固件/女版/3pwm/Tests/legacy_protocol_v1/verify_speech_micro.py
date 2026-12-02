"""Exercise the production ARM20s jaw/lip gesture, stop and board faults."""
from firmware_emulator import *
from itertools import product

HOME=(580,1444,1556,1500,556,2444,556)
CHANNELS=(7,17,18,19,25,26,27)
CAP='CAP SPEECH_MICRO V1 DURATION=20000 JAW=180-420 UPPER=30 LOWER=40 UNIT=0.1DEG\r\n'
def state(m):return m.var('g_pca9685_speech_state')
def poses(m):return (m.var('g_pca9685_ch6_pulse_us'),)+tuple(m.var('g_pca9685_pwm%d_pulse_us'%c) for c in CHANNELS[1:])
def tick(m,ms):
    previous=state(m);m.service(ms);m.call('SerialCommand_ReportSpeechCompletion',previous)
def other(m):
    return tuple(m.channel(c) for c in range(16) if c!=6),tuple(bytes(m.extra_regs[6+4*c:10+4*c]) for c in range(16) if c not in (0,1,2,8,9,10))

m=fresh();n=m.transfers;m.send('&\n')
check('capability query never moves',m.transfers==n and m.tx==[CAP])
for start in (1000,0xffffff00):
    m=fresh();m.now=start;baseline=other(m);n=m.transfers;m.send('@S7,1\n')
    check('start acknowledged before movement '+str(start),m.tx[-1]=='37 START 7 20000\r\n' and m.transfers==n and poses(m)==HOME)
    samples=[]
    for elapsed in range(20,20001,20):
        tick(m,20);p=poses(m);samples.append(p)
        check('only seven speech channels '+str((start,elapsed)),other(m)==baseline)
        check('lips stay within micro bounds '+str((start,elapsed)),1444<=p[1]<=1478 and 1522<=p[2]<=1556 and 1478<=p[3]<=1500 and 556<=p[4]<=600 and 2400<=p[5]<=2444 and 556<=p[6]<=600)
        if 1200<=elapsed<=18800:check('jaw18..42 bounds '+str((start,elapsed)),700<=p[0]<=967)
        if elapsed<20000:check('no early completion '+str((start,elapsed)),state(m)==1 and not any(' DONE ' in r for r in m.tx))
    check('20s completion and calibrated home '+str(start),state(m)==0 and poses(m)==HOME and m.tx[-1]=='37 DONE 7 HOME\r\n')
    check('jaw and both lips visibly varying in command space '+str(start),max(p[0] for p in samples)==967 and max(p[1] for p in samples)==1478 and max(p[4] for p in samples)==600)
    check('bounded per20ms jaw/lip increments '+str(start),all(abs(a[0]-b[0])<=25 and all(abs(x-y)<=7 for x,y in zip(a[1:],b[1:])) for a,b in zip(samples,samples[1:])))
    n=m.transfers;tick(m,30000);check('home holds without further writes '+str(start),m.transfers==n)

for elapsed in (0,100,2500,18780,19980):
    m=fresh();m.send('@S1,1\n');tick(m,elapsed);before=poses(m);n=m.transfers;m.send('@S2,0\n')
    check('stop accepted without jump '+str(elapsed),m.tx[-1]=='37 STOPPING 2\r\n' and m.transfers==n and poses(m)==before)
    tick(m,100);m.send('@S3,0\n');tick(m,1099)
    check('stop has not finished early '+str(elapsed),state(m)==2)
    tick(m,1);check('repeated stop does not extend return '+str(elapsed),state(m)==0 and poses(m)==HOME and m.tx[-1]=='37 DONE 3 HOME\r\n')

for command in ('6','7','8','19','20','21','24','25','@J2,500\n','@S2,1\n'):
    m=fresh();m.send('@S1,1\n');tick(m,2400);before=poses(m);n=m.transfers;m.send(command)
    check('conflicting command rejected '+command,m.transfers==n and poses(m)==before and 'BUSY' in m.tx[-1] and state(m)==1)

for command in ('8','21','@J1,500\n'):
    m=fresh();m.send(command);n=m.transfers;m.send('@S2,1\n')
    check('speech respects existing movement '+command,m.tx[-1]=='37 BUSY\r\n' and state(m)==0 and m.transfers==n)

for frame in ('@S1,2','@S1,-1','@S65536,1','@S1,','@S1,1x','@S1,17','@S1,0001','@S'+'1'*40):
    m=fresh();n=m.transfers;m.send(frame+'\n');tick(m,20000)
    check('invalid frame never executes suffix '+frame,m.transfers==n and state(m)==0 and m.var('g_serial_command_count')==0 and 'ERROR' in m.tx[-1])

for index,error,persistent in product(range(1,8),(1,2,3),(False,True)):
    m=fresh();m.send('71924');m.send('@S1,1\n');m.fail_at=m.transfers+index;m.fail_status=error;m.fail_forever=persistent;tick(m,600)
    check('every channel write failure terminates speech '+str((index,error,persistent)),state(m)==3 and m.tx[-1]=='37 ERROR I2C; OUTPUT NOT GUARANTEED\r\n')
    n=m.transfers;tick(m,20000);m.send('@S2,0\n');m.send('@S3,1\n')
    check('fault has no success or auto replay '+str((index,error,persistent)),m.transfers==n and not any(' DONE ' in r for r in m.tx))
    m.fail_at=None;m.fail_forever=False;check('reset recovers speech '+str((index,error,persistent)),m.init()==0 and state(m)==0 and poses(m)==HOME)

m=fresh();m.send('@J8,500\n');tick(m,1200);m.send('1924');start=poses(m);m.send('@S1,1\n');tick(m,20)
check('start from existing lip and50deg poses is smooth',all(abs(a-b)<=2 for a,b in zip(start,poses(m))))
tick(m,1180);check('prepare adopts speech baseline',poses(m)==(700,1444,1556,1500,556,2444,556))
m.init();n=m.transfers;tick(m,30000);check('reinit cancels pending speech',state(m)==0 and m.transfers==n)
m=fresh();m.mock_uart_reader=False
for byte in b'@S9,1\n':
    m.u.mem_write(0x40013800,struct.pack('<I',0x20));m.u.mem_write(0x40013804,struct.pack('<I',byte));m.call('USART1_IRQHandler');m.u.mem_write(0x40013800,bytes(4))
for _ in range(20):m.call('SerialCommand_Poll')
tick(m,20000);check('actual UART IRQ starts and ends speech',m.tx==['37 START 9 20000\r\n','37 DONE 9 HOME\r\n'] and poses(m)==HOME)
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/speech_micro_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'speech micro firmware checks')
