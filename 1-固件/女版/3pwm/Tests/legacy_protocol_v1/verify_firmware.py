"""Production ARM binary regression checks for current command map.
Usage: python Tests/verify_firmware.py --deps <directory containing unicorn>
UART, I2C and time mocked by firmware_emulator; no hardware programming.
"""
from firmware_emulator import *
from itertools import product

PULL_CH=(12,13,14,15)
START=(500,500,2500,2500)
ACTIVE=(1167,833,1833,2222)
OPEN=(611,989,1167,1211)
CLOSED=(1189,1244,811,889)
def pulses(m,chs):return tuple(m.var('g_pca9685_ch%d_pulse_us'%c) for c in chs)
def face(m):return pulses(m,PULL_CH)
def eyes(m):return pulses(m,range(4))
def regs(us):
    count=(us*25000000+61000000)//122000000
    return [0,0,count&255,count>>8]
def finish(m,ms=11000):
    for _ in range(ms//20):m.service(20)
def changed(m,before):return [e[1] for e in m.events[before:] if e[0]=='write']
def exercise(m,cmd):m.send(str(cmd)+'\r\n')
def pulse_cache(m):return pulses(m,(0,1,2,3,4,6,8,9,10,11,12,13,14,15))

m=fresh()
check('startup face order and mapped endpoint pulses',face(m)==START and [m.channel(c) for c in PULL_CH]==[regs(v) for v in START])
check('startup exact face-register writes',[(e[1],e[2]) for e in m.events if e[0]=='write' and e[1] in (54,58,62,66)]==list(zip((54,58,62,66),map(regs,START))))
check('startup open eyes, eye90, mouth7.2, eyebrow neutral',eyes(m)==OPEN and pulses(m,(4,6,8,9,10,11))==(1500,580,2000,833,1389,500))
check('physical PWM7 startup preserves fractional angle as enabled CH6 count119',m.channel(6)==[0,0,119,0])
check('only unused CH5 and CH7 disabled',all(m.channel(c)==[0,0,0,16] for c in (5,7)))
check('prescale121, I2C100k, UART115200 8N1',m.regs[254]==121 and m.word(0x4000541C)==40 and m.word(0x40013808)==69)
check('PB6 PB7 AF OD, PA9 PA10 UART',m.word(0x40010C00)==0xFF000000 and m.word(0x40010804)&0xFF0==0x8B0)
n=m.transfers;m.service(60000)
check('startup holds without background motion',m.transfers==n and face(m)==START and eyes(m)==OPEN and m.var('g_pca9685_ch6_pulse_us')==580 and m.channel(6)==[0,0,119,0])
check('old diagnostic code eliminated','PCA9685_StartTestSweep' not in symbols and 'WriteTestPulse' not in symbols)
check('old serial test reply eliminated',b'20 START CH15' not in image.read_bytes() and b'20 DONE CH15 OFF' not in image.read_bytes())

CMDS={2:((12,14),(1167,1833),'2 CHEEK PWM13/15 60/120 DEG HOLD\r\n'),
      3:((12,14),(500,2500),'3 CHEEK PWM13/15 0/180 DEG HOLD\r\n'),
      4:((13,15),(833,2222),'4 NOSE PWM14/16 30/155 DEG HOLD\r\n'),
      5:((13,15),(500,2500),'5 NOSE PWM14/16 0/180 DEG HOLD\r\n')}
for cmd,(chs,target,reply) in CMDS.items():
    for ending in ('','\n','\r\n',' ','\t'):
        m=fresh();m.send('2\n4' if cmd in (3,5) else '35')
        prior=[m.channel(c) for c in range(16)];before=len(m.events);tick=m.now;count=m.var('g_serial_command_count')
        m.send(str(cmd)+ending)
        if cmd==2 and not ending:
            m.poll_after(50);tick+=50
        label=str((cmd,repr(ending)))
        check('face pair target and no blocking '+label,pulses(m,chs)==target and m.now==tick)
        check('face pair register-only writes '+label,changed(m,before)==[6+4*c for c in chs] and [m.channel(c) for c in chs]==[regs(v) for v in target])
        check('other12-14 channels untouched '+label,all(m.channel(c)==prior[c] for c in range(16) if c not in chs))
        check('one ASCII command and correct reply '+label,m.var('g_serial_command_count')==count+1 and m.var('g_serial_last_command')==cmd and m.tx[-1]==reply)
        n=m.transfers
        for _ in range(4):exercise(m,cmd);m.service(1000)
        m.service(60000)
        check('repeated target does not accumulate or turn off '+label,m.transfers==n and pulses(m,chs)==target)

# Command 21 uses the independently addressed second PCA9685 (0x41), CH0,
# and must leave the original 0x40 board untouched.
m=fresh(); primary_before=pulse_cache(m); extra_before=len(m.extra_events)
exercise(m,21)
check('21 starts second-board PWM17 test',m.tx[-1]=='21 START PWM17 ADDR=0x41 CH0 0-180-0\r\n' and
      m.var('g_pca9685_extra_state')==1 and m.var('g_pca9685_pwm17_pulse_us')==500 and
      pulse_cache(m)==primary_before and len(m.extra_events)>extra_before)
check('21 preserves initialized 0x41 and primary',m.extra_regs[254]==121 and
      m.extra_regs[0]==0x20 and m.extra_regs[1]==0x04 and pulse_cache(m)==primary_before)
m.service(1000); check('21 settles at zero before outward motion',m.var('g_pca9685_extra_state')==2 and m.var('g_pca9685_pwm17_pulse_us')==500)
m.service(3000); check('21 reaches 180 degrees',m.var('g_pca9685_extra_state')==3 and m.var('g_pca9685_pwm17_pulse_us')==2500)
m.send('21'); check('21 is busy while moving or holding',m.tx[-1]=='21 BUSY\r\n')
m.service(500); m.service(3000)
check('21 returns to zero and completes',m.var('g_pca9685_extra_state')==0 and
      m.var('g_pca9685_pwm17_pulse_us')==500 and m.var('g_pca9685_extra_completed')==1)
m=fresh();m.extra_present=False;exercise(m,21)
check('21 reports missing 0x41 without changing primary',m.tx[-1]=='21 ERROR ADDR=0x41; RESET AFTER CHECK\r\n' and
      m.var('g_pca9685_extra_state')==5 and pulse_cache(m)==pulse_cache(fresh()))

# Every ordering leaves cheek and nose targets independent and absolute.
for seq in product(CMDS,repeat=3):
    m=fresh();expected=list(START)
    for cmd in seq:
        exercise(m,cmd);chs,target,_=CMDS[cmd]
        for ch,v in zip(chs,target):expected[ch-12]=v
    check('independent face sequence '+str(seq),face(m)==tuple(expected) and eyes(m)==OPEN and m.var('g_serial_command_count')==3)

for data in (b'\x11\x12\x13\x14',b'\x00\xff','22','23','24','25','28','1x7','1x8','1x9','2x0'):
    m=fresh();m.send(data);m.poll_after(100)
    check('other inputs do not act on cheeks or nose '+repr(data),face(m)==START)
# Retained eyelid and brow commands, using exact independently listed targets.
single={6:(6,580),7:(6,669)}
for cmd,(ch,target) in single.items():
    m=fresh();m.send('2\n4');prior=[m.channel(c) for c in range(16)];exercise(m,cmd)
    check('retained single command '+str(cmd),m.channel(ch)==regs(target) and all(m.channel(c)==prior[c] for c in range(16) if c!=ch))
    n=m.transfers;exercise(m,cmd);m.service(10000)
    check('retained single command idempotent '+str(cmd),m.transfers==n)
for cmd,targets in [(10,(1833,1000,1056,833)),(11,(2000,833,1389,500)),(12,(2111,722,1389,500))]:
    m=fresh();m.send('2\n410');exercise(m,cmd)
    check('retained brow pose '+str(cmd),pulses(m,(8,9,10,11))==targets and face(m)==ACTIVE)
for cmd,target in [(13,(1833,1000)),(14,(2000,833))]:
    m=fresh();m.send('2\n410');exercise(m,cmd)
    check('inner eyebrow command is not PWM number '+str(cmd),pulses(m,(8,9))==target and pulses(m,(10,11))==(1056,833) and face(m)==ACTIVE)
for lu,ll,ru,rl in product((10,25,62),(40,44,67),(28,60,100),(35,64,85)):
    m=fresh()
    # Establish independent positions through the actual driver, then set caches.
    for ch,deg in enumerate((lu,ll,ru,rl)):
        us=500+(2000*deg+90)//180
        assert m.call('PCA9685_SetPulseUs',symbols['g_pca9685'],ch,us)==0
        m.u.mem_write(symbols['g_pca9685_ch%d_pulse_us'%ch],struct.pack('<I',us))
    m.send('2\n4');prior=face(m)
    for cmd,target in [(15,CLOSED),(16,OPEN)]:
        exercise(m,cmd);check('both eyes from independent pose '+str((lu,ll,ru,rl,cmd)),eyes(m)==target and face(m)==prior)

for priorcmd,expected in [('16',OPEN),('15',CLOSED)]:
    m=fresh();m.send(priorcmd);m.send('1\n');m.service(100);m.send('2\n4');m.service(133)
    check('blink restores own previous pose with face actions '+priorcmd,eyes(m)==expected and face(m)==ACTIVE and m.var('g_pca9685_blink_completed')==1)
for command,expected in [('16',OPEN),('15',CLOSED)]:
    m=fresh();m.send('1\n');m.service(100);m.send(command);m.service(133)
    check('manual eye pose overrides blink restore '+command,eyes(m)==expected)
m=fresh();m.send('1\n');m.service(50);n=m.transfers;m.send('1\n')
check('blink busy does not restart',m.transfers==n and m.tx[-1]=='1 BUSY\r\n');m.service(183)
check('blink compensated deadline retained',eyes(m)==OPEN and m.var('g_pca9685_blink_completed')==1)

# Camera compensation: left restores at200ms; right restores at233ms.
# Exercise exact edges, wraparound, late scheduling and mid-gap overrides.
for start in (1000,0xFFFFFF80):
    m=fresh();m.now=start;m.send('1\n');n=m.transfers
    m.service(199)
    check('no early eye restore '+str(start),eyes(m)==CLOSED and m.transfers==n)
    before=len(m.events);m.service(1)
    check('left-only restore at200 '+str(start),eyes(m)==OPEN[:2]+CLOSED[2:] and changed(m,before)==[6,10] and m.var('g_pca9685_blink_state')==1)
    n=m.transfers
    for _ in range(32):m.service(1)
    check('right remains closed and no repeated left writes to232 '+str(start),eyes(m)==OPEN[:2]+CLOSED[2:] and m.transfers==n and m.var('g_pca9685_blink_completed')==0)
    m.send('1\n')
    check('busy during right compensation '+str(start),m.tx[-1]=='1 BUSY\r\n' and m.transfers==n)
    before=len(m.events);m.service(1)
    check('right-only restore and completion at233 '+str(start),eyes(m)==OPEN and changed(m,before)==[14,18] and m.var('g_pca9685_blink_state')==0 and m.var('g_pca9685_blink_completed')==1)
    n=m.transfers;m.service(1000)
    check('completed blink remains still '+str(start),m.transfers==n and m.var('g_pca9685_blink_completed')==1)
m=fresh();m.send('1\n');m.service(500)
check('late scheduler catches up both eyes without added delay',eyes(m)==OPEN and m.var('g_pca9685_blink_completed')==1)
for command,expected in [('15',CLOSED),('16',OPEN)]:
    m=fresh();m.send('1\n');m.service(210);exercise(m,command);n=m.transfers;m.service(23)
    check('manual command wins inside compensation window '+command,eyes(m)==expected and m.var('g_pca9685_blink_completed')==1)
    if command in ('15','16'):check('manual both-eye override does not pulse old targets '+command,m.transfers==n)
m=fresh();m.send('1\n');m.service(210);m.init();n=m.transfers;m.service(1000)
check('reinit cancels pending delayed right restore',eyes(m)==OPEN and m.transfers==n and m.var('g_pca9685_blink_state')==0)
for failindex,err,persistent in product(range(4),(1,2,3),(False,True)):
    m=fresh();m.send('1\n');before=len(m.events)
    m.fail_at=m.transfers+failindex+1;m.fail_status=err;m.fail_forever=persistent
    m.service(200);m.service(33)
    expected=OPEN[:failindex]+CLOSED[failindex:] if persistent else (0,0,0,0)
    label=str((failindex,err,persistent))
    check('restore fault stops at failed eyelid '+label,m.state==4 and eyes(m)==expected and changed(m,before)==[6+4*i for i in range(failindex+1)]+[253])
    check('restore fault never reports completion '+label,m.var('g_pca9685_blink_state')==2 and m.var('g_pca9685_blink_completed')==0)
    n=m.transfers;m.service(1000);m.send('1\n')
    check('no delayed output or retry after restore fault '+label,m.transfers==n)
for baseline in (False,True):
    m=fresh();m.send('2\n4' if baseline else '35');target=face(m);m.send('8');before=m.now
    for t in range(20,9520,20):
        m.service(20)
        if t==100:m.send('1\n')
        if t in (1000,4000,8000):exercise(m,2 if baseline else 3)
    check('mouth and blink complete beside face holds; eye stays centered '+str(baseline),m.var('g_pca9685_eye_sweep_completed')==0 and m.var('g_pca9685_mouth_completed')==1 and pulses(m,(4,6))==(1500,580) and face(m)==target)
m=fresh();m.send('8');m.service(300);m.send('7');finish(m)
check('manual mouth cancels cycle and holds15.2',m.var('g_pca9685_mouth_state')==0 and m.var('g_pca9685_ch6_pulse_us')==669)

# Verify fractional mouth targets at the compiled driver/UART boundary.
m=fresh();m.send('7')
check('command7 reports15.2 and writes enabled CH6 count137',
      m.var('g_pca9685_ch6_pulse_us')==669 and m.channel(6)==[0,0,137,0]
      and m.tx[-1]=='7 CH6 MOUTH OPEN 15.2 DEG HOLD\r\n')
for start_command in ('','6','7'):
    m=fresh()
    if start_command:m.send(start_command)
    primary_before=[m.channel(c) for c in range(16)]
    extra_before=bytes(m.extra_regs)
    m.send('8');previous=m.var('g_pca9685_mouth_state');open_holds=[];closed_holds=[];samples=[]
    for _ in range(400):
        m.service(20);state=m.var('g_pca9685_mouth_state')
        samples.append(m.var('g_pca9685_ch6_pulse_us'))
        if state!=previous and state==2:open_holds.append((m.var('g_pca9685_ch6_pulse_us'),m.channel(6)))
        if state!=previous and state==4:closed_holds.append((m.var('g_pca9685_ch6_pulse_us'),m.channel(6)))
        previous=state
        if state==0:break
    check('command8 has three complete15.2/7.2 cycles from '+repr(start_command),
          open_holds==[(669,[0,0,137,0])]*3 and closed_holds==[(580,[0,0,119,0])]*3
          and m.var('g_pca9685_mouth_completed')==1 and state==0)
    check('all mouth interpolation stays between7.2 and15.2 from '+repr(start_command),
          samples and min(samples)==580 and max(samples)==669)
    check('mouth cycles preserve other physical channels from '+repr(start_command),
          all(m.channel(c)==primary_before[c] for c in range(16) if c!=6)
          and bytes(m.extra_regs)==extra_before)
m=fresh();m.send('7');check('reinit from15.2 restores7.2',m.init()==0 and m.var('g_pca9685_ch6_pulse_us')==580 and m.channel(6)==[0,0,119,0])
m=fresh();m.send('7');m.send('6')
check('command6 closes to7.2 with exact reply and PWM',m.var('g_pca9685_ch6_pulse_us')==580
      and m.channel(6)==[0,0,119,0] and m.tx[-1]=='6 CH6 MOUTH CLOSED 7.2 DEG HOLD\r\n')
n=m.transfers;m.send('6');finish(m)
check('repeated close holds7.2 without extra writes',m.transfers==n and m.var('g_pca9685_ch6_pulse_us')==580)
m=fresh();m.send('8');m.service(300);m.send('6');finish(m)
check('close cancels mouth animation and holds7.2',m.var('g_pca9685_mouth_state')==0
      and m.var('g_pca9685_mouth_cycles_remaining')==0 and m.var('g_pca9685_mouth_completed')==0
      and m.var('g_pca9685_ch6_pulse_us')==580 and m.channel(6)==[0,0,119,0])
check('compiled cycle completion reply says closed7.2',b'8 DONE CH6 MOUTH CLOSED 7.2 DEG HOLD\r\n' in image.read_bytes()
      and b'MOUTH CLOSED 0 DEG HOLD' not in image.read_bytes())

# Failure on first or second paired write: stop, all-off attempt, cache truth.
for cmd,(chs,target,_) in CMDS.items():
    for failindex,err,persistent in product(range(2),(1,2,3),(False,True)):
        m=fresh();m.send('2\n4' if cmd in (3,5) else '35');m.send('81\n');prior=face(m);before=len(m.events)
        m.fail_at=m.transfers+failindex+1;m.fail_status=err;m.fail_forever=persistent
        exercise(m,cmd);expected=list(prior)
        for ch,v in zip(chs[:failindex],target[:failindex]):expected[ch-12]=v
        if not persistent:expected=[0]*4
        label=str((cmd,failindex,err,persistent))
        check('paired fault stops and reports '+label,m.state==4 and face(m)==tuple(expected) and m.tx[-1]==str(cmd)+' ERROR I2C; RESET AFTER CHECK\r\n')
        check('paired fault attempts one shutdown '+label,changed(m,before)==[6+4*c for c in chs[:failindex+1]]+[253] and m.var('g_pca9685_shutdown_status')==(err if persistent else 0))
        if not persistent:check('all caches clear after successful all-off '+label,not any(pulse_cache(m)))
        n=m.transfers;m.send('2\n34515161\n81011121314');finish(m)
        check('fault blocks all later actions '+label,m.transfers==n and face(m)==tuple(expected))
        m.fail_at=None;m.fail_forever=False
        check('explicit reinit recovers '+label,m.init()==0 and face(m)==START and eyes(m)==OPEN)
for step,err,persistent in product(range(1,22),(1,2,3),(False,True)):
    m=Machine();m.fail_at=step;m.fail_status=err;m.fail_forever=persistent
    result=m.init();n=m.transfers;m.send('2\n34515161\n8');m.service(10000)
    expected=tuple(START[i] if 18+i<step else 0 for i in range(4)) if persistent else (0,0,0,0)
    check('startup fault gates all actions '+str((step,err,persistent)),result==err and m.state==4 and m.transfers==n and face(m)==expected)
m=Machine();m.i2c_init_fail=True
check('HAL init failure has no output',m.init()==1 and m.transfers==0 and face(m)==(0,0,0,0))
for cmd in (15,2,4,5,8):
    for persistent in (False,True):
        m=fresh();m.send('2\n4' if cmd in (15,5) else '35');prior=face(m)
        m.fail_at=m.transfers+1;m.fail_forever=persistent;exercise(m,cmd)
        if cmd==8:m.service(200)  # Timed motion writes on later updates.
        check('cross function bus fault cache '+str((cmd,persistent)),m.state==4 and face(m)==(prior if persistent else (0,0,0,0)))
m=fresh();m.send('2\n481\n');m.init();n=m.transfers;m.service(60000)
check('reset cancels all animation and restores every baseline',face(m)==START and eyes(m)==OPEN and pulses(m,(4,6))==(1500,580) and m.channel(6)==[0,0,119,0] and m.transfers==n)
for cmd in (3,5):
    m=fresh();before=len(m.events);exercise(m,cmd);finish(m)
    check('home from startup keeps PWM on and no old diagnostic '+str(cmd),face(m)==START and changed(m,before)==[] and all(m.channel(c)[3]!=16 for c in PULL_CH))

report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'binary_bytes':image.stat().st_size,
        'hardware_programmed':False,'method':'Actual production ARM binary executed in Unicorn; UART/I2C/time mocked; verifies startup, command map, timers, parser, partial-write failures and recovery; not physical motion validation.'}
(PROJECT/'Objects/verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS',len(checks),'checks; no hardware programmed')
