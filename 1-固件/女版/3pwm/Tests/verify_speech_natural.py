"""Measure compiled ARM speech output, bounds, cadence, stop and faults."""
from firmware_emulator import *

CHANNELS=(7,17,18,19,25,26,27)
HOME=(580,1444,1556,1500,1500,2444,556)
STARTUP=(580,1444,1556,1500,1556,2444,556)
BOUNDS=((700,967),(1444,1556),(1444,1556),(1427,1500),(1500,1589),(2356,2444),(556,644))
def pose(m):return (m.var('g_pca9685_ch6_pulse_us'),)+tuple(m.var(f'g_pca9685_pwm{c}_pulse_us') for c in CHANNELS[1:])
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def other(m):return tuple(m.channel(c) for c in range(16) if c!=6),tuple(bytes(m.extra_regs[6+4*c:10+4*c]) for c in range(16) if c not in (0,1,2,8,9,10))
for start in (1000,0xffffff00):
    m=fresh();m.now=start;base=other(m);samples=[pose(m)];m.send('80\n')
    check('speech start ACK '+str(start),m.tx==['80 ACK\r\n'] and samples[0]==STARTUP)
    for ms in range(20,20001,20):
        tick(m,20);p=pose(m);samples.append(p)
        check('unrelated channels unchanged '+str((start,ms)),other(m)==base)
        if 1200<=ms<=18800:check('speech calibrated travel '+str((start,ms)),all(lo<=v<=hi for v,(lo,hi) in zip(p,BOUNDS)))
        if ms<20000:check('no early completion '+str((start,ms)),m.var('g_pca9685_speech_state')==1 and m.tx==['80 ACK\r\n'])
    check('speech done at20s and home '+str(start),pose(m)==HOME and m.tx[-1]=='80 DONE\r\n')
    check('upper10deg and lower8deg peaks reached '+str(start),max(p[1] for p in samples)==1556 and max(p[4] for p in samples)==1589 and min(p[3] for p in samples)==1427)
    max_steps=[max(abs(a[i]-b[i]) for a,b in zip(samples,samples[1:])) for i in range(7)]
    check('continuous bounded motion '+str(start),max_steps[0]<=40 and all(v<=20 for v in max_steps[1:4]) and all(v<=15 for v in max_steps[4:]))
    peaks=sum(samples[i][0]>=965 and samples[i-1][0]<965 for i in range(1,len(samples)))
    check('seven emphatic jaw openings in20s '+str(start),peaks==7)
    check('phrase repeats every2500ms '+str(start),all(samples[i]==samples[i+125] for i in range(60,800)))
    n=m.transfers;tick(m,30000);check('holds home without writes '+str(start),m.transfers==n)

for elapsed in (0,100,1500,1740,2500,18780,19980):
    m=fresh();m.send('80\n');tick(m,elapsed);before=pose(m);m.send('81\n')
    check('stop no jump '+str(elapsed),pose(m)==before and m.tx[-1]=='81 ACK\r\n')
    tick(m,1199);check('stop not early '+str(elapsed),m.var('g_pca9685_speech_state')==2)
    tick(m,1);check('stop1200ms home '+str(elapsed),pose(m)==HOME and m.tx[-1]=='81 DONE\r\n' and '80 DONE\r\n' not in m.tx)

for offset in range(1,8):
    for error in (1,2,3):
        m=fresh();m.send('80\n');tick(m,1740);m.fail_at=m.transfers+offset;m.fail_status=error;tick(m,200)
        check('write fault cancels '+str((offset,error)),m.var('g_pca9685_speech_state')==3 and any('ERROR' in s for s in m.tx))
        n=m.transfers;tick(m,20000);check('fault cannot report done '+str((offset,error)),m.transfers==n and '80 DONE\r\n' not in m.tx)
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'jaw_max_step_us':max_steps[0],'lip_max_steps_us':max_steps[1:],'phrase_ms':2500,'emphatic_openings':peaks,'hardware_programmed':False}
(PROJECT/'Objects/speech_natural_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'compiled ARM speech checks; max20ms steps',max_steps)
