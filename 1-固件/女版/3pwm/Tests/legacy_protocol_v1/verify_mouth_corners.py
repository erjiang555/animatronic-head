"""Production ARM binary: commands22/23, mirrored corners, parser and faults."""
from firmware_emulator import *
from itertools import product

HOME = (500, 500, 2500, 2500)
ACTIVE = (722, 1056, 2278, 1944)  # Nominal20/50/160/130 degrees.
REG_HOME = (bytes([0,0,102,0]), bytes([0,0,102,0]), bytes([0,0,0,2]), bytes([0,0,0,2]))
REG_ACTIVE = (bytes([0,0,148,0]), bytes([0,0,216,0]), bytes([0,0,211,1]), bytes([0,0,142,1]))
REPLIES = {22: '22 MOUTH CORNERS PWM21-24 20/50/160/130 DEG HOLD\r\n',
           23: '23 MOUTH CORNERS PWM21-24 0/0/180/180 DEG HOLD\r\n'}

def pulses(m):
    return tuple(m.var('g_pca9685_pwm%d_pulse_us' % n) for n in (21,22,23,24))

def channels(m):
    return tuple(bytes(m.extra_regs[6+4*c:10+4*c]) for c in (4,5,6,7))

def writes(m, n):
    return [(e[1],bytes(e[2])) for e in m.extra_events[n:] if e[0]=='write']

def outside(m):
    return bytes(m.extra_regs[:22])+bytes(m.extra_regs[38:])

def settle(m):
    for _ in range(600):m.service(20)

m=fresh()
check('startup enables corners0/0/180/180 without a command',
      pulses(m)==HOME and channels(m)==REG_HOME and m.var('g_serial_command_count')==0)
n=m.transfers;m.send('23');m.service(60000)
check('home from startup holds without writes',m.transfers==n and pulses(m)==HOME and m.tx[-1]==REPLIES[23])

for command, ending, gap, start in product((22,23), ('','\n','\r\n',' ','\t'), (0,49), (1000,0xfffffff0)):
    m=fresh();m.send('2\n4131719')
    if command==23:m.send('22')
    primary=bytes(m.regs);others=outside(m);n=len(m.extra_events)
    count=m.var('g_serial_command_count');m.now=start
    m.send('2');m.now+=gap;tick=m.now;m.send(str(command)[1]+ending)
    target=ACTIVE if command==22 else HOME
    regs=REG_ACTIVE if command==22 else REG_HOME
    label=str((command,repr(ending),gap,start))
    check('exact four targets and physical CH4..7 writes '+label,
          pulses(m)==target and channels(m)==regs and writes(m,n)==list(zip((22,26,30,34),regs)))
    check('pair executes once and preserves other outputs '+label,
          m.now==tick and m.var('g_serial_command_count')==count+1
          and m.var('g_serial_last_command')==command and m.tx[-1]==REPLIES[command]
          and bytes(m.regs)==primary and outside(m)==others)
    n=m.transfers;m.send(str(command));m.poll_after(100);m.service(60000)
    check('repeated commands hold without accumulating or delayed prefix '+label,
          m.transfers==n and pulses(m)==target and bytes(m.regs)==primary)

for sequence in product((22,23),repeat=3):
    m=fresh();m.send(''.join(map(str,sequence)))
    check('back-to-back corners remain absolute '+str(sequence),
          pulses(m)==(ACTIVE if sequence[-1]==22 else HOME) and m.var('g_serial_command_count')==3)

for command,gap in product((22,23),(50,51)):
    m=fresh();m.send('2');m.now+=gap;m.send(str(command)[1]);m.poll_after(100)
    check('late suffix cannot move corners '+str((command,gap)),
          pulses(m)==HOME and not any(r.startswith(str(command)+' ') for r in m.tx))

for data in (b'\x16',b'\x17',b'24',b'25',b'26',b'27',b'29',b'2x2',b'2x3'):
    m=fresh();m.send(data);m.poll_after(100)
    check('other inputs preserve corners '+repr(data),
          pulses(m)==HOME and not any(r.startswith(('22 ','23 ')) for r in m.tx))

for command,kind in product((22,23),('hal','overrun','reinit')):
    m=fresh();m.send('2')
    if kind=='hal':m.uart_status=1;m.poll_after(1);m.uart_status=0
    elif kind=='overrun':
        m.u.mem_write(0x40013800,(8).to_bytes(4,'little'));m.poll_after(1)
        m.u.mem_write(0x40013800,bytes(4))
    else:m.call('SerialCommand_Init')
    m.send(str(command)[1]);m.poll_after(100)
    check('UART errors cancel corner prefix '+str((command,kind)),
          pulses(m)==HOME and not any(r.startswith(str(command)+' ') for r in m.tx))

for command,elapsed in product((22,23),(0,2000,4500,6500)):
    m=fresh()
    if command==23:m.send('22')
    m.send('21')
    for _ in range(elapsed//20):m.service(20)
    oldstate=m.var('g_pca9685_extra_state');oldpulse=m.var('g_pca9685_pwm17_pulse_us')
    m.send(str(command))
    check('corner commands leave active PWM17 sweep intact '+str((command,elapsed)),
          m.var('g_pca9685_extra_state')==oldstate and m.var('g_pca9685_pwm17_pulse_us')==oldpulse)
    settle(m)
    check('PWM17 completes independently of corners '+str((command,elapsed)),
          m.var('g_pca9685_extra_completed')==1 and m.var('g_pca9685_pwm17_pulse_us')==500
          and pulses(m)==(ACTIVE if command==22 else HOME))

for command in (22,23):
    m=fresh()
    if command==23:m.send('22')
    m.send('81\n');m.service(210);m.send(str(command));m.service(23)
    check('corners preserve blink recovery '+str(command),m.var('g_pca9685_blink_completed')==1)
    settle(m);m.send('1920171813142\n45')
    check('teeth face brows and jaw preserve corner targets '+str(command),
          pulses(m)==(ACTIVE if command==22 else HOME) and m.var('g_pca9685_mouth_completed')==1)

for command,index,error,persistent in product((22,23),range(4),(1,2,3),(False,True)):
    m=fresh();m.send('19')
    if command==23:m.send('22')
    before=pulses(m);primary=bytes(m.regs);n=len(m.extra_events)
    target=ACTIVE if command==22 else HOME;regs=REG_ACTIVE if command==22 else REG_HOME
    m.fail_at=m.transfers+index+1;m.fail_status=error;m.fail_forever=persistent
    m.send(str(command));label=str((command,index,error,persistent))
    expected=target[:index]+before[index:] if persistent else (0,0,0,0)
    check('partial corner write stops and fault latches '+label,
          m.var('g_pca9685_extra_state')==5 and pulses(m)==expected
          and m.tx[-1]==str(command)+' ERROR ADDR=0x41; RESET AFTER CHECK\r\n'
          and writes(m,n)==list(zip((22,26,30,34)[:index+1],regs[:index+1]))+[(253,bytes([16]))])
    check('shutdown cache and primary isolation '+label,
          bytes(m.regs)==primary and m.state==0
          and m.var('g_pca9685_extra_shutdown_status')==(error if persistent else 0)
          and tuple(m.var('g_pca9685_pwm%d_pulse_us'%c) for c in (17,18,19))==
              ((1778,1186,1278) if persistent else (0,0,0)))
    n=m.transfers;m.send('2223192021');settle(m)
    check('corner fault never retries '+label,m.transfers==n and pulses(m)==expected)
    m.fail_at=None;m.fail_forever=False
    check('reset recovers all four home targets '+label,m.init()==0 and pulses(m)==HOME and channels(m)==REG_HOME)

for command in (22,23):
    m=Machine();m.extra_present=False;m.init();primary=bytes(m.regs);n=m.transfers
    m.send(str(command))
    check('missing board blocks corners without primary motion '+str(command),
          pulses(m)==(0,0,0,0) and bytes(m.regs)==primary and m.transfers==n
          and m.tx[-1]==str(command)+' ERROR ADDR=0x41; RESET AFTER CHECK\r\n')

for persistent in (False,True):
    m=fresh();m.send('22');m.fail_at=m.transfers+1;m.fail_forever=persistent;m.send('2\n')
    n=m.transfers;m.send('2223');settle(m)
    check('primary bus fault blocks and shuts down corners '+str(persistent),
          m.state==4 and m.var('g_pca9685_extra_state')==5 and m.transfers==n
          and pulses(m)==(ACTIVE if persistent else (0,0,0,0)))
    m.fail_at=None;m.fail_forever=False
    check('explicit reset restores corner homes '+str(persistent),m.init()==0 and pulses(m)==HOME)

m=fresh();m.send('2221');m.service(1000);m.service(1000)
check('reinit from active corners restores startup and cancels sweep',
      m.init()==0 and pulses(m)==HOME and channels(m)==REG_HOME and m.var('g_pca9685_extra_state')==0)
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),
        'hardware_programmed':False,'method':'Production ARM binary, emulated UART/I2C/time:22/23 framing, exact mirrored targets, hold, isolation, concurrency, faults and reinit.'}
(PROJECT/'Objects/mouth_corners_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'mouth corner22/23 binary checks; no hardware programmed')
