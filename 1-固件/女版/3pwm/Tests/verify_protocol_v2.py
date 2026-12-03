"""Production ARM protocol2 mapping, decimal targets, strict framing and faults."""
from firmware_emulator import *
from itertools import product
HOME={1:0,2:44,3:70,4:64,5:84,7:7.2,9:135,10:30,11:80,12:0,13:0,14:0,15:180,16:180,17:85,18:95,19:90,21:0,22:0,23:180,24:180,25:90,26:175,27:5}
STARTUP={**HOME,25:95}
TARGETS={10:{},11:{1:0,2:44,3:70,4:64},12:{1:62,2:67,3:28,4:35},20:{9:100,10:65,11:50,12:30},21:{9:135,10:30,11:80,12:0},22:{9:100,10:65},23:{9:135,10:30},24:{11:50,12:30},25:{11:80,12:0},30:{13:60,15:120},31:{13:0,15:180},32:{14:30,16:155},33:{14:0,16:180},40:{7:15.2},41:{7:7.2},42:{7:7.2},50:{17:115,18:61.7,19:70},51:{17:85,18:95,19:90},60:{25:145,26:135,27:38},61:{25:90,26:175,27:5},70:{21:20,22:50,23:160,24:130},71:{21:0,22:0,23:180,24:180},72:{21:50,22:20,23:130,24:160},80:{c:HOME[c] for c in (7,17,18,19,25,26,27)},81:{c:HOME[c] for c in (7,17,18,19,25,26,27)},98:{},99:HOME}
def us(angle):return 500+(round(angle*10)*2000+900)//1800
def pulse(m,ch):return m.var('g_pca9685_ch%d_pulse_us'%(ch-1) if ch<=16 else 'g_pca9685_pwm%d_pulse_us'%ch)
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def finish(m,duration=3000):
    for _ in range(duration//20):tick(m,20)
def fmt(v):return f'{v:g}'

HOME[6]=150
STARTUP[6]=150
TARGETS.update({13:{5:84},14:{5:84},15:{6:150},16:{6:150}})
m=fresh();check('PWM25 startup is95deg and other channels keep calibrated positions',all(pulse(m,ch)==us(a) for ch,a in STARTUP.items()))
m.send('\r\n\n\r\n');check('empty line separators are inert',m.tx==[] and m.var('g_serial_command_count')==0)
for code in (90,91):
    n=m.transfers;m.send(f'{code}\r\n');check('read-only query '+str(code),m.transfers==n and m.tx[-1].startswith(f'{code} '))
check('protocol version2',m.tx[0]=='90 INFO PROTOCOL=2 FW=20261203.1\r\n')
for code,targets in TARGETS.items():
    m=fresh();m.send(f'{code}\r\n');check('new code acknowledged '+str(code),m.tx[0]==f'{code} ACK\r\n')
    finish(m,20000 if code==80 else 6000 if code==42 else 1400)
    check('new code completed '+str(code),m.tx[-1]==f'{code} DONE\r\n')
    check('new code exact targets '+str(code),all(pulse(m,ch)==us(a) for ch,a in targets.items()))
    unaffected=set(HOME)-set(targets)-({1,2,3,4} if code==10 else set())
    check('unrelated positions retained '+str(code),all(pulse(m,ch)==us(HOME[ch] if ch==25 and code in (60,61,80,81,84,85,86,87,88,89,99) else STARTUP[ch]) for ch in unaffected))

def targets(code,v):
    x=round(v*10)
    if code==20:
        inner=(350*x+500)//1000;outer=(3*x+5)//10
        return {9:(1350-inner)/10,10:(300+inner)/10,11:(800-outer)/10,12:outer/10}
    if code==22:return {9:135-v,10:30+v}
    if code==24:return {11:80-v,12:v}
    if code==30:return {13:v,15:180-v}
    if code==40:return {7:v}
    minor=((4*x+5)//10)/10;lift,pull=(minor,v) if code==70 else (v,minor)
    return {21:lift,22:pull,23:180-lift,24:180-pull}

for code,lo,hi in ((20,0,100),(22,0,35),(24,0,30),(30,0,60),(40,7.2,103),(70,0,50),(72,0,50)):
    values=sorted({lo,hi,lo+0.1,hi-0.1,(lo+hi)/2,round((lo+hi)/3,1)})
    for value,ending in product(values,('\n','\r\n')):
        m=fresh();m.send(f'{code},{fmt(value)}'+ending)
        check('decimal ACK '+str((code,value,repr(ending))),m.tx[-1]==f'{code} ACK {fmt(value)}\r\n')
        finish(m)
        check('decimal DONE and endpoints '+str((code,value,repr(ending))),m.tx[-1]==f'{code} DONE {fmt(value)}\r\n' and all(pulse(m,ch)==us(a) for ch,a in targets(code,value).items()))
    for value in (lo-0.1,hi+0.1):
        m=fresh();n=m.transfers;m.send(f'{code},{fmt(value)}\n');finish(m)
        check('decimal limit rejection '+str((code,value)),m.transfers==n and 'ERROR' in m.tx[-1])

bad=('1','01','07','09','13','19','26','27','28','29','34','37','90,1','80,20','50,5','10,1','100','401','1041','22,-1','22,1.23','22,7.','22,.5','40,1e2','40,30x','40,30\r41','x41','@J1,300','@S1,1','?','!','%','&','10\x00','10\t',' 10','40,100000000000000000000000000')
bad=tuple(frame for frame in bad if frame!='13')+('17,1','18,1')
for frame in bad:
    m=fresh();n=m.transfers;m.send(frame+'\n');finish(m)
    check('bad frame inert '+repr(frame),m.transfers==n and m.var('g_serial_command_count')==0 and 'ERROR' in m.tx[-1])
    m.send('40,20\n');finish(m);check('resync after invalid line '+repr(frame),m.tx[-1]=='40 DONE 20\r\n' and pulse(m,7)==us(20))
for delay in (0,60,500,1999):
    m=fresh();n=m.transfers;m.send('1');m.poll_after(delay);m.send('0');check('no prefix movement '+str(delay),m.transfers==n)
    m.send('\r\n');check('two chars work above old50ms '+str(delay),m.tx[-1]=='10 ACK\r\n')
m=fresh();n=m.transfers;m.send('4');m.poll_after(2000);m.send('0,30\n');finish(m);check('expired line no suffix motion',m.transfers==n and m.tx[-1]=='00 ERROR FRAME\r\n')
for start in (1000,0xffffff80):
    m=fresh();m.now=start;m.send('40,50\n');tick(m,1128);check('jaw not early '+str(start),m.tx[-1]=='40 ACK 50\r\n')
    tick(m,1);check('jaw wrap-safe complete '+str(start),m.tx[-1]=='40 DONE 50\r\n')
m=fresh();m.send('30,50\n');tick(m,40);p=pulse(m,13);m.send('30,15\n')
check('retarget no jump',pulse(m,13)==p);finish(m);check('retarget latest only',m.tx[-1]=='30 DONE 15\r\n' and '30 DONE 50\r\n' not in m.tx)
m=fresh();m.send('22,7.5\n');m.send('24,15\n');check('shared brow movement rejected',m.tx[-1]=='24 BUSY\r\n');finish(m)
m=fresh();m.send('10\n30,15\n70,10\n');finish(m);check('independent simultaneous gestures',all(x in m.tx for x in ('10 DONE\r\n','30 DONE 15\r\n','70 DONE 10\r\n')))
m=fresh();m.send('80\n');tick(m,2000);m.send('40,30\n50\n60\n99\n')
check('speech collisions rejected',m.tx[-4:]==['40 BUSY\r\n','50 BUSY\r\n','60 BUSY\r\n','99 BUSY\r\n'])
m.send('81\n');finish(m);check('speech stop only81done',m.tx[-1]=='81 DONE\r\n' and '80 DONE\r\n' not in m.tx and all(pulse(m,ch)==us(a) for ch,a in TARGETS[81].items()))
m=fresh();m.send('80\n');tick(m,19999);check('speech full20s not early',m.tx[-1]=='80 ACK\r\n');tick(m,1);check('speech full20s home',m.tx[-1]=='80 DONE\r\n')
m=fresh();m.send('40,50\n');m.send('98\n');finish(m);check('98 keeps accepted move',pulse(m,7)==us(50) and '98 DONE\r\n' in m.tx)

for code,setup,offset in ((12,'',1),(20,'',1),(30,'',1),(40,'',1),(50,'',2),(60,'',2),(70,'',2),(80,'',1),(99,'50\n60\n12\n',2)):
    for error,persistent in product((1,2,3),(False,True)):
        m=fresh()
        if setup:m.send(setup);finish(m)
        m.fail_at=m.transfers+offset;m.fail_status=error;m.fail_forever=persistent;m.send(f'{code}\n');finish(m,20000 if code==80 else 1400)
        check('I2C error never reports success '+str((code,error,persistent)),any(x.startswith(f'{code} ERROR') for x in m.tx) and f'{code} DONE\r\n' not in m.tx)
        n=m.transfers;finish(m);check('fault stops automatic writes '+str((code,error,persistent)),m.transfers==n)

def irq(m,data):
    for byte in data:
        m.u.mem_write(0x40013800,struct.pack('<I',0x20));m.u.mem_write(0x40013804,struct.pack('<I',byte));m.call('USART1_IRQHandler');m.u.mem_write(0x40013800,bytes(4))
    for _ in range(len(data)+3):m.call('SerialCommand_Poll')
m=fresh();m.mock_uart_reader=False;irq(m,b'40,30\r\n');finish(m);check('real IRQ fractional line',m.tx==['40 ACK 30\r\n','40 DONE 30\r\n'])
m=fresh();m.mock_uart_reader=False;n=m.transfers;irq(m,b'98\n40,50\n');finish(m)
check('98 flushes not-executed receive lines',m.tx==['98 ACK\r\n','98 DONE\r\n'] and m.transfers==n)
m=fresh();m.mock_uart_reader=False;n=m.transfers;irq(m,b'X'*100+b'\n40,50\n');finish(m)
check('IRQ overflow never executes suffix',m.transfers==n)
irq(m,b'\n40,20\n');finish(m);check('IRQ overflow resync',pulse(m,7)==us(20))
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False,'commands':list(TARGETS)+[90,91]}
(PROJECT/'Objects/protocol_v2_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'production ARM protocol2 checks')
