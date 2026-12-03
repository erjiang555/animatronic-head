"""ARM binary checks for second-board startup and PWM17 command21; no hardware."""
from firmware_emulator import *

def pulse(m):return m.var('g_pca9685_pwm17_pulse_us')
def state(m):return m.var('g_pca9685_extra_state')
def extra(m,ch):return bytes(m.extra_regs[6+4*ch:10+4*ch])
def extra_pulses(m):
    return tuple(m.var('g_pca9685_pwm%d_pulse_us' % n) for n in (17,18,19))
def fixed_pulses(m):
    return tuple(m.var('g_pca9685_pwm%d_pulse_us' % n) for n in (21,22,23,24))
def fixed_pose(m):
    return fixed_pulses(m)==(500,500,2500,2500) and tuple(extra(m,ch) for ch in (4,5,6,7))==(ZERO,ZERO,HIGH,HIGH)
def startup_only_pulses(m):
    return tuple(m.var('g_pca9685_pwm%d_pulse_us' % n) for n in (25,26,27))
def startup_only_pose(m):
    return startup_only_pulses(m)==LIP_HOME and tuple(extra(m,ch) for ch in (8,9,10))==LIP_REG_HOME
def move_updates(m,ms):
    for _ in range(ms//20):m.service(20)

TEETH_HOME = (1444,1556,1500)  # Upper lip85/95/90; center PWM19 unchanged.
TEETH_REG_HOME = (bytes([0,0,40,1]),bytes([0,0,63,1]),bytes([0,0,51,1]))
LIP_HOME = (556,2444,556)  # Lower lip5/175/5.
LIP_REG_HOME = (bytes([0,0,114,0]),bytes([0,0,245,1]),bytes([0,0,114,0]))
ZERO = bytes([0,0,102,0])  # 500us, enabled0-degree signal on physical PWM21.
HIGH = bytes([0,0,0,2])  # 2500us rounds to512 ticks; PWM23/24 enabled at180 degrees.
OFF = bytes([0,0,0,16])
m=fresh()
primary_boot=bytes(m.regs)
primary_init_transfers=len(m.events)
extra_init_transfers=len(m.extra_events)
check('boot initializes PWM17/18/19 to85/95/90 without a serial command',
      extra_pulses(m)==TEETH_HOME and tuple(extra(m,ch) for ch in range(3))==TEETH_REG_HOME
      and state(m)==0 and m.var('g_serial_command_count')==0
      and m.var('g_pca9685_extra_started')==0 and m.var('g_pca9685_extra_completed')==0)
check('boot uses second address and50Hz, leaving CH3/11..15 disabled',
      m.extra_regs[0]==0x20 and m.extra_regs[1]==4 and m.extra_regs[254]==121
      and all(extra(m,ch)==OFF for ch in (3,*range(11,16))))
check('physical PWM21 CH4 starts enabled at0 degrees without a command',
      extra(m,4)==ZERO and m.var('g_pca9685_pwm21_pulse_us')==500)
check('physical PWM23/24 CH6/7 start enabled at180 without a command',fixed_pose(m))
check('physical PWM25/26/27 start enabled at5/175/5 without a command',startup_only_pose(m))
check('boot writes only configured ten targets after all-off',
      [(e[1],bytes(e[2])) for e in m.extra_events if e[0]=='write' and 6<=e[1]<70]
      ==[(6,TEETH_REG_HOME[0]),(10,TEETH_REG_HOME[1]),(14,TEETH_REG_HOME[2]),(22,ZERO),(26,ZERO),(30,HIGH),(34,HIGH),
         (38,LIP_REG_HOME[0]),(42,LIP_REG_HOME[1]),(46,LIP_REG_HOME[2])])
n=m.transfers;m.service(60000)
check('boot home pose is held indefinitely without an automatic sweep',
      m.transfers==n and extra_pulses(m)==TEETH_HOME and state(m)==0)
check('physical PWM21 holds zero indefinitely',
      extra(m,4)==ZERO and m.var('g_pca9685_pwm21_pulse_us')==500)
check('physical PWM23/24 hold180 without rewrites',fixed_pose(m) and m.transfers==n)
check('physical PWM25/26/27 hold enabled without repeated writes',startup_only_pose(m) and m.transfers==n)
n=len(m.extra_events);m.send('171813141011122\n3451\n8');move_updates(m,12000)
check('primary facial commands leave all three extension channels at home',
      len(m.extra_events)==n and extra_pulses(m)==TEETH_HOME
      and tuple(extra(m,ch) for ch in range(3))==TEETH_REG_HOME)
check('primary facial commands preserve physical PWM21 zero',
      extra(m,4)==ZERO and m.var('g_pca9685_pwm21_pulse_us')==500)
check('primary facial commands preserve PWM23/24 at180',fixed_pose(m))
check('primary facial commands preserve PWM25/26/27 startup targets',startup_only_pose(m))

# A fault at any extension setup/center write must not disable the primary.
for step in range(1,extra_init_transfers+1):
 for persistent in (False,True):
  for error in (1,2,3):
    m=Machine();m.fail_at=primary_init_transfers+step;m.fail_forever=persistent;m.fail_status=error
    result=m.init();label=str((step,persistent,error))
    check('extension boot fault isolated and reported '+label,
          result==0 and m.state==0 and state(m)==5 and bytes(m.regs)==primary_boot
          and m.var('g_pca9685_extra_status')==error
          and m.var('g_pca9685_extra_shutdown_status')==(error if persistent else 0))
    expected=tuple(TEETH_HOME[i] if 8+i<step else 0 for i in range(3)) if persistent else (0,0,0)
    check('extension boot fault caches and shutdown remain truthful '+label,
          extra_pulses(m)==expected and len(m.extra_events)==step+1
          and m.extra_events[-1][:3]==('write',253,[16])
          and fixed_pulses(m)==tuple(us if persistent and at<step else 0
                                    for at,us in ((11,500),(12,500),(13,2500),(14,2500)))
          and startup_only_pulses(m)==tuple(us if persistent and at<step else 0
                                           for at,us in ((15,556),(16,2444),(17,556))))
    n=m.transfers;m.service(20000);m.send('21')
    check('extension boot fault does not retry or start a sweep '+label,
          m.transfers==n and m.var('g_pca9685_extra_started')==0
          and m.tx[-1]=='21 ERROR ADDR=0x41; RESET AFTER CHECK\r\n')
    m.fail_at=None;m.fail_forever=False;m.send('2\n')
    check('primary commands work after extension boot failure '+label,
          m.state==0 and m.var('g_pca9685_ch12_pulse_us')==1167
          and m.var('g_pca9685_ch14_pulse_us')==1833)

# A reinitialization can fail after some fixed targets have already been written.
for failed_write in (11,12,13,14,15,16,17):
 for persistent in (False,True):
  m=fresh();m.fail_at=m.transfers+primary_init_transfers+failed_write;m.fail_forever=persistent
  check('reinit partial fixed-target failure latches '+str((failed_write,persistent)),
        m.init()==0 and state(m)==5 and fixed_pulses(m)==tuple(
            us if persistent and at<failed_write else 0 for at,us in ((11,500),(12,500),(13,2500),(14,2500)))
        and startup_only_pulses(m)==tuple(us if persistent and at<failed_write else 0
                                         for at,us in ((15,556),(16,2444),(17,556))))
  m.fail_at=None;m.fail_forever=False
  check('reinit recovers every fixed target '+str((failed_write,persistent)),m.init()==0 and fixed_pose(m) and startup_only_pose(m))

m=Machine();m.extra_present=False
check('missing second board at boot is isolated',m.init()==0 and m.state==0 and state(m)==5)
check('missing second board has no successful fixed targets',fixed_pulses(m)==(0,0,0,0))
check('missing board leaves PWM25/26/27 caches disabled',startup_only_pulses(m)==(0,0,0))
m.extra_present=True;n=m.transfers;m.send('21');m.service(1000)
check('connecting board after fault does not unexpectedly move it',m.transfers==n and extra_pulses(m)==(0,0,0))
check('explicit reinit recovers extension to85/95/90',m.init()==0 and state(m)==0 and extra_pulses(m)==TEETH_HOME)
check('reconnected board initializes PWM23/24 at180',fixed_pose(m))
check('reconnected board initializes PWM25/26/27 to5/175/5',startup_only_pose(m))

# Reinitialization during a sweep must restore all three home targets and cancel motion.
for elapsed in (0,2000,4500,7500):
    m=fresh();m.send('21');move_updates(m,elapsed)
    check('reinit restores extension home at every sweep phase '+str(elapsed),
          m.init()==0 and state(m)==0 and extra_pulses(m)==TEETH_HOME
          and tuple(extra(m,ch) for ch in range(3))==TEETH_REG_HOME
          and fixed_pose(m) and startup_only_pose(m))
    n=m.transfers;m.service(60000)
    check('reinit cancels pending extension animation '+str(elapsed),m.transfers==n)
for step in (1,8,21):
 for persistent in (False,True):
    m=fresh();m.fail_at=m.transfers+step;m.fail_forever=persistent
    check('primary reinit failure also stops enabled extension '+str((step,persistent)),
          m.init()!=0 and m.state==4 and state(m)==5
          and extra_pulses(m)==(TEETH_HOME if persistent else (0,0,0))
          and fixed_pulses(m)==((500,500,2500,2500) if persistent else (0,0,0,0))
          and startup_only_pulses(m)==(LIP_HOME if persistent else (0,0,0)))
m=fresh();m.i2c_init_fail=True
check('HAL reinit failure also stops extension',m.init()==1 and state(m)==5 and extra_pulses(m)==(0,0,0))
check('HAL reinit failure clears fixed-output caches',fixed_pulses(m)==(0,0,0,0))
check('HAL reinit failure clears PWM25/26/27 caches',startup_only_pulses(m)==(0,0,0))

for start in (100,0xffffff00):
    m=fresh();primary=bytes(m.regs);m.now=start;n=len(m.events);m.send('21\r\n')
    check('command21 writes only 0x41 '+str(start),bytes(m.regs)==primary and len(m.events)==n)
    check('PWM18/19 stay95/90 and other extension channels disabled '+str(start),
          extra(m,1)==TEETH_REG_HOME[1] and extra(m,2)==TEETH_REG_HOME[2]
          and fixed_pose(m) and startup_only_pose(m) and all(extra(m,ch)==OFF for ch in (3,*range(11,16))))
    check('test initialized once '+str(start),state(m)==1 and pulse(m)==500 and m.var('g_pca9685_extra_started')==1)
    m.service(999);check('settle boundary before '+str(start),state(m)==1)
    m.service(1);check('settle boundary at '+str(start),state(m)==2)
    track=[]
    for _ in range(150):m.service(20);track.append(pulse(m))
    check('smooth monotone outward and midpoint '+str(start),track==sorted(track) and track[74]==1500 and track[-1]==2500 and state(m)==3)
    n=m.transfers;m.send('21');m.service(499)
    check('busy no restart and full high hold '+str(start),m.tx[-1]=='21 BUSY\r\n' and state(m)==3 and m.transfers==n and m.var('g_pca9685_extra_started')==1)
    m.service(1);check('high hold end '+str(start),state(m)==4)
    track=[]
    for _ in range(150):m.service(20);track.append(pulse(m))
    check('smooth monotone return and midpoint '+str(start),track==sorted(track,reverse=True) and track[74]==1500 and track[-1]==500 and state(m)==0)
    check('one completion without primary or PWM18/19 changes '+str(start),
          m.var('g_pca9685_extra_completed')==1 and bytes(m.regs)==primary
          and extra_pulses(m)[1:]==TEETH_HOME[1:] and extra(m,1)==TEETH_REG_HOME[1] and extra(m,2)==TEETH_REG_HOME[2])
    n=m.transfers;m.service(60000)
    check('finished holds zero signal enabled '+str(start),m.transfers==n and extra(m,0)==bytes([0,0,102,0]))
    check('command21 test preserves physical PWM21 zero '+str(start),
          extra(m,4)==ZERO and m.var('g_pca9685_pwm21_pulse_us')==500)
    check('command21 test preserves physical PWM23/24 at180 '+str(start),fixed_pose(m))
    check('command21 preserves physical PWM25/26/27 startup targets '+str(start),startup_only_pose(m))
    m.send('21');check('idle can repeat on explicit command '+str(start),state(m)==1 and m.var('g_pca9685_extra_started')==2)

# First sweep write must fail closed, without first-board writes.
for persistent in (False,True):
    m=fresh();primary=bytes(m.regs);m.fail_at=m.transfers+1;m.fail_forever=persistent
    m.send('21');n=m.transfers;m.service(20000);m.send('21')
    check('extension first sweep write fault latched '+str(persistent),state(m)==5
          and m.var('g_pca9685_extra_completed')==0 and m.transfers==n and bytes(m.regs)==primary
          and extra_pulses(m)==(TEETH_HOME if persistent else (0,0,0)))
for phase in ('outward','high','return','end'):
 for persistent in (False,True):
    m=fresh();m.send('21');m.service(1000)
    if phase in ('high','return','end'):m.service(3000)
    if phase in ('return','end'):m.service(500)
    if phase=='high': # No write during high hold; fail first returning step.
      m.service(500)
    primary=bytes(m.regs);last=pulse(m);m.fail_at=m.transfers+1;m.fail_forever=persistent
    m.service(3000 if phase=='end' else 1000)
    check('motion failure no completion '+str((phase,persistent)),state(m)==5 and m.var('g_pca9685_extra_completed')==0 and bytes(m.regs)==primary)
    check('motion failure cache truthful '+str((phase,persistent)),
          extra_pulses(m)==((last,*TEETH_HOME[1:]) if persistent else (0,0,0)))
    n=m.transfers;m.service(20000);m.send('21');check('no retries after motion fault '+str((phase,persistent)),m.transfers==n)

m=fresh();m.send('21');m.service(1000);m.send('81\n2\n4');move_updates(m,12000)
check('concurrent actions finish independently',state(m)==0 and pulse(m)==500 and m.var('g_pca9685_blink_completed')==1 and m.var('g_pca9685_eye_sweep_completed')==0 and m.var('g_pca9685_mouth_completed')==1 and m.var('g_pca9685_ch12_pulse_us')==1167)
m=fresh();m.send('21');m.fail_at=m.transfers+1;m.send('2\n')
check('primary bus fault also stops extension',m.state==4 and state(m)==5 and extra_pulses(m)==(0,0,0))
m=fresh();m.extra_present=False;m.send('21');m.send('2\n')
check('missing extension leaves primary commands usable',state(m)==5 and m.state==0 and m.var('g_pca9685_ch12_pulse_us')==1167)
for msg in (b'\x15',b'26',b'27',b'28',b'2x1'):
 m=fresh();n=len(m.extra_events);m.send(msg);m.poll_after(100)
 check('non-command does not trigger PWM17 '+repr(msg),len(m.extra_events)==n
       and extra_pulses(m)==TEETH_HOME and m.var('g_pca9685_extra_started')==0
       and fixed_pose(m))

for command in ('19','20'):
 m=fresh();m.send('19');m.send(command);m.service(60000)
 check('teeth command preserves physical PWM21 zero '+command,
       extra(m,4)==ZERO and m.var('g_pca9685_pwm21_pulse_us')==500)
 check('teeth command preserves physical PWM23/24 at180 '+command,fixed_pose(m))
 check('teeth command preserves physical PWM25/26/27 '+command,startup_only_pose(m))
 for persistent in (False,True):
  m=fresh()
  if command=='20':m.send('19')
  m.fail_at=m.transfers+1;m.fail_forever=persistent;m.send(command)
  check('extension fault handles physical PWM21 cache truthfully '+str((command,persistent)),
        state(m)==5 and fixed_pulses(m)==((500,500,2500,2500) if persistent else (0,0,0,0))
        and startup_only_pulses(m)==(LIP_HOME if persistent else (0,0,0))
        and (persistent or m.extra_regs[253]==16))
  m.fail_at=None;m.fail_forever=False
  check('reinit after extension fault restores physical PWM21 zero '+str((command,persistent)),
        m.init()==0 and fixed_pose(m) and startup_only_pose(m))

for command in ('22','23'):
 m=fresh();m.send('22');before=bytes(m.extra_regs[38:50]);m.send(command);m.service(60000)
 check('mouth corners preserve PWM25/26/27 '+command,
       startup_only_pose(m) and bytes(m.extra_regs[38:50])==before)
 for persistent in (False,True):
  m=fresh()
  if command=='23':m.send('22')
  m.fail_at=m.transfers+1;m.fail_forever=persistent;m.send(command)
  check('corner faults preserve truthful PWM25/26/27 cache '+str((command,persistent)),
        startup_only_pulses(m)==(LIP_HOME if persistent else (0,0,0)))

m=fresh()
for ch in (8,9,10):assert m.call('PCA9685_SetPulseUs',symbols['extra_pca9685'],ch,1500)==0
check('explicit reinit writes physical PWM25/26/27 back to5/175/5',m.init()==0 and startup_only_pose(m))
for command in ('26','27'):
 m=fresh();n=len(m.extra_events);m.send(command);m.poll_after(100);m.service(600)
 check('cheek commands26/27 never move physical lip channels26/27 '+command,
       len(m.extra_events)==n and m.var('g_serial_command_count')==1 and startup_only_pose(m)
       and (m.var('g_pca9685_ch12_pulse_us'),m.var('g_pca9685_ch14_pulse_us'))==((667,2333) if command=='26' else (500,2500)))
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/pwm17_verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('PASS',len(checks),'PWM17 binary checks; no hardware programmed')
