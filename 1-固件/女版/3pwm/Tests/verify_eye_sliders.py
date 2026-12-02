"""Actual ARM independent eye axes, every0.1deg endpoint, faults and home99."""
from firmware_emulator import *
from itertools import product
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def pose(m,axis):return m.var('g_pca9685_ch%d_pulse_us'%(4+axis))
def state(m,axis):return m.word(symbols['g_pca9685_gaze_state']+4*axis)
def pulse(x):return 500+(2000*x+900)//1800
def other(m,axis):return tuple(m.channel(c) for c in range(16) if c!=4+axis),bytes(m.extra_regs)
def text(x):return f'{x/10:g}'

HOME=(840,1500)
m=fresh();check('both eye axes initialized84/150deg',pose(m,0)==pulse(840) and pose(m,1)==pulse(1500) and state(m,0)==state(m,1)==0)
for axis,code,lo,hi in ((0,13,600,1100),(1,15,800,1500)):
    for x in range(lo,hi+1):
        m=fresh();baseline=other(m,axis);n=m.transfers;m.send(f'{code},{text(x)}\r\n')
        check('ACK before writes '+str((axis,x)),m.transfers==n and m.tx[-1]==f'{code} ACK {text(x)}\r\n' and pose(m,axis)==pulse(HOME[axis]))
        tick(m,900)
        check('exact endpoint and done '+str((axis,x)),pose(m,axis)==pulse(x) and m.tx[-1]==f'{code} DONE {text(x)}\r\n' and state(m,axis)==0)
        check('other channels unchanged '+str((axis,x)),other(m,axis)==baseline)
        n=m.transfers;tick(m,5000);check('holding without writes '+str((axis,x)),m.transfers==n)
    for x in (lo-1,hi+1,0,1800):
        m=fresh();n=m.transfers;m.send(f'{code},{text(x)}\n');tick(m,900)
        check('range rejection '+str((axis,x)),m.transfers==n and m.tx[-1]==f'{code} ERROR RANGE\r\n')
    for start,end in product((lo,900,hi),repeat=2):
        m=fresh();m.send(f'{code},{text(start)}\n');tick(m,900);samples=[pose(m,axis)]
        m.send(f'{code},{text(end)}\n')
        for _ in range(45):tick(m,20);samples.append(pose(m,axis))
        check('bounded monotonic smoothing '+str((axis,start,end)),samples[-1]==pulse(end) and all(min(pulse(start),pulse(end))<=v<=max(pulse(start),pulse(end)) for v in samples) and all((b-a)*(end-start)>=0 for a,b in zip(samples,samples[1:])) and max(abs(b-a) for a,b in zip(samples,samples[1:]))<=30)
    m=fresh();m.send(f'{code},{text(lo)}\n');tick(m,900);m.tx.clear();m.send(f'{code},{text(hi)}\n');tick(m,60);p=pose(m,axis);m.send(f'{code},{text(lo)}\n')
    check('retarget keeps current position '+str(axis),pose(m,axis)==p);tick(m,900)
    check('latest target only completed '+str(axis),m.tx[-1]==f'{code} DONE {text(lo)}\r\n' and f'{code} DONE {text(hi)}\r\n' not in m.tx)
    near=text(HOME[axis]-1)
    m=fresh();m.send(f'{code},{near}\n');tick(m,100);m.send(f'{code},{near}\n');tick(m,50)
    check('same target no timing extension '+str(axis),m.tx[-1]==f'{code} DONE {near}\r\n')
    for error,persistent in product((1,2,3),(False,True)):
        m=fresh();m.send(f'{code},{text(lo)}\n');m.fail_at=m.transfers+1;m.fail_status=error;m.fail_forever=persistent;tick(m,100)
        check('write error cancels both axes '+str((axis,error,persistent)),state(m,0)==state(m,1)==2 and m.tx[-1].startswith(f'{code} ERROR'))
        n=m.transfers;tick(m,5000);m.send(f'{code},90\n');check('no fault replay '+str((axis,error,persistent)),m.transfers==n)
        m.fail_at=None;m.fail_forever=False;check('reset recovers both '+str((axis,error,persistent)),m.init()==0 and pose(m,0)==pulse(840) and pose(m,1)==pulse(1500))
    m=fresh();m.send(f'{code},{text(lo)}\n');tick(m,100);m.init();n=m.transfers;tick(m,5000)
    check('initialization cancels track '+str(axis),pose(m,axis)==pulse(HOME[axis]) and state(m,axis)==0 and m.transfers==n)

for start in (1000,0xffffff80):
    m=fresh();m.send('13,60\n');tick(m,900);m.now=start;m.send('13,110\n');tick(m,599)
    check('full span not early '+str(start),state(m,0)==1);tick(m,1);check('full span wrap-safe '+str(start),m.tx[-1]=='13 DONE 110\r\n')
m=fresh();m.send('13,60\n15,149\n10\n');tick(m,233)
check('blink and independent axes run together','10 DONE\r\n' in m.tx and pose(m,0)!=pulse(840) and pose(m,1)==pulse(1490))
tick(m,400);check('both axes reach targets',pose(m,0)==pulse(600) and pose(m,1)==pulse(1490))
m.send('14\n16\n');tick(m,900);check('both home codes',pose(m,0)==pulse(840) and pose(m,1)==pulse(1500) and '14 DONE\r\n' in m.tx and '16 DONE\r\n' in m.tx)
m=fresh();m.send('13,60\n');tick(m,900);m.send('15,100\n');tick(m,900);m.send('99\n');n=m.transfers
check('99 accepts before smooth gaze home',m.tx[-1]=='99 ACK\r\n' and pose(m,0)==pulse(600))
m.send('15,95\n');check('99 blocks conflicting new commands',m.tx[-1]=='15 BUSY\r\n');tick(m,900)
check('99 done confirms both centered',m.tx[-1]=='99 DONE\r\n' and pose(m,0)==pulse(840) and pose(m,1)==pulse(1500))
m=fresh();m.send('13,60\n');m.send('99\n');check('99 waits for existing movement',m.tx[-1]=='99 BUSY\r\n')
m=fresh();m.send('13,110\n15,100\n80\n');tick(m,900);tick(m,19400)
check('speech keeps gaze target',pose(m,0)==pulse(1100) and pose(m,1)==pulse(1000) and '80 DONE\r\n' in m.tx)
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/eye_sliders_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'eye slider firmware checks')
