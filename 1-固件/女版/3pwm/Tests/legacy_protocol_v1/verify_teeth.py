"""Execute production ARM binary for teeth19/20, parser, isolation and faults."""
from firmware_emulator import *
from itertools import product

HOME = (1444, 1556, 1500)  # 85/95/90: upper center PWM19 remains90.
ACTIVE = (1778, 1186, 1278)  # 115/61.7/70 degrees, independent expected pulses.
REG_HOME = (bytes([0, 0, 40, 1]), bytes([0, 0, 63, 1]), bytes([0, 0, 51, 1]))
REG_ACTIVE = (bytes([0, 0, 108, 1]), bytes([0, 0, 243, 0]), bytes([0, 0, 6, 1]))
REPLIES = {
    19: '19 TEETH PWM17-19 115/61.7/70 DEG HOLD\r\n',
    20: '20 TEETH PWM17-19 85/95/90 DEG HOLD\r\n',
}

def pulses(m):
    return tuple(m.var('g_pca9685_pwm%d_pulse_us' % n) for n in (17, 18, 19))

def channels(m):
    return tuple(bytes(m.extra_regs[6+4*c:10+4*c]) for c in range(3))

def writes(m, before):
    return [(e[1], bytes(e[2])) for e in m.extra_events[before:] if e[0] == 'write']

def settle(m):
    for _ in range(600): m.service(20)

m = fresh()
check('teeth power-on baseline85/95/90 with center unchanged', pulses(m) == HOME and channels(m) == REG_HOME)
for command, ending, gap, start in product((19, 20), ('', '\n', '\r\n', ' ', '\t'), (0, 49), (1000, 0xfffffff0)):
    m = fresh()
    m.send('2\n41317')  # Non-neutral primary face and brows must be preserved.
    if command == 20: m.send('19')
    primary = bytes(m.regs)
    unused = bytes(m.extra_regs[18:70])
    n, p = len(m.extra_events), len(m.events)
    count = m.var('g_serial_command_count')
    m.now = start
    m.send(str(command)[0])
    m.now += gap
    tick = m.now
    m.send(str(command)[1] + ending)
    target = ACTIVE if command == 19 else HOME
    regs = REG_ACTIVE if command == 19 else REG_HOME
    label = str((command, repr(ending), gap, start))
    check('exact three-channel teeth targets and register writes ' + label,
          pulses(m) == target and channels(m) == regs
          and writes(m, n) == list(zip((6, 10, 14), regs)))
    check('teeth preserves primary and unused extension channels ' + label,
          bytes(m.regs) == primary and len(m.events) == p
          and bytes(m.extra_regs[18:70]) == unused)
    check('complete pair executes once without delay or prefix actions ' + label,
          m.now == tick and m.var('g_serial_command_count') == count + 1
          and m.var('g_serial_last_command') == command and m.tx[-1] == REPLIES[command]
          and m.var('g_pca9685_blink_started') == 0
          and m.var('g_pca9685_extra_started') == 0)
    n = m.transfers
    m.send(str(command)); m.service(60000)
    check('teeth holds and repeat does not accumulate or rewrite ' + label,
          pulses(m) == target and m.transfers == n and m.var('g_pca9685_extra_state') == 0)

m = fresh(); n = m.transfers; m.send('20'); m.service(60000)
check('home from boot keeps enabled85/95/90 without writes', m.transfers == n and channels(m) == REG_HOME)
for sequence in product((19, 20), repeat=3):
    m = fresh(); m.send(''.join(map(str, sequence)))
    check('back-to-back teeth commands remain absolute ' + str(sequence),
          pulses(m) == (ACTIVE if sequence[-1] == 19 else HOME)
          and m.var('g_serial_command_count') == 3
          and m.var('g_pca9685_blink_started') == 0)

# Past the protocol deadline, the prefix is the documented single command.
for command, gap in product((19, 20), (50, 51)):
    m = fresh(); m.send(str(command)[0]); m.now += gap; m.send(str(command)[1]); m.poll_after(100)
    check('late teeth suffix follows single-prefix protocol ' + str((command, gap)),
          pulses(m) == HOME and m.var('g_serial_command_count') == 1
          and m.var('g_serial_last_command') == (1 if command == 19 else 2)
          and not any(reply.startswith(str(command) + ' ') for reply in m.tx))

for data in (b'\x13', b'\x14', b'9', b'28', b'29', b'1x9', b'2x0'):
    m = fresh(); n = m.transfers; m.send(data); m.poll_after(100)
    check('binary and malformed inputs do not move teeth ' + repr(data),
          m.transfers == n and pulses(m) == HOME and not m.tx)

for command in ('26', '27'):
    m = fresh(); n = len(m.extra_events); m.send(command); m.service(600)
    check('gentle cheek motion does not touch teeth ' + command,
          len(m.extra_events) == n and pulses(m) == HOME
          and m.var('g_serial_last_command') == int(command))

for command, kind in product((19, 20), ('hal', 'overrun', 'reinit')):
    m = fresh(); m.send(str(command)[0])
    if kind == 'hal':
        m.uart_status = 1; m.poll_after(1); m.uart_status = 0
    elif kind == 'overrun':
        m.u.mem_write(0x40013800, (8).to_bytes(4, 'little')); m.poll_after(1)
        m.u.mem_write(0x40013800, bytes(4))
    else: m.call('SerialCommand_Init')
    n = m.transfers; m.send(str(command)[1]); m.poll_after(100)
    check('UART error/reset cancels incomplete teeth command ' + str((command, kind)),
          m.transfers == n and pulses(m) == HOME and not m.tx)

# 19/20 override21 in every phase; the90-degree midpoint differs from home85.
for command, phase in product((19, 20), ('settle', 'outward', 'high', 'return', 'midpoint')):
    m = fresh(); m.send('21')
    if phase != 'settle': m.service(1000)
    if phase == 'outward': m.service(500)
    if phase == 'midpoint': m.service(1500)
    if phase in ('high', 'return'): m.service(3000)
    if phase == 'return': m.service(500); m.service(500)
    n = m.transfers
    m.send(str(command)); settle(m)
    check('teeth cancels sweep and holds target ' + str((command, phase)),
          pulses(m) == (ACTIVE if command == 19 else HOME)
          and m.var('g_pca9685_extra_state') == 0
          and m.var('g_pca9685_extra_completed') == 0 and m.tx[-1] == REPLIES[command])
    if command == 20 and phase == 'midpoint':
        check('home cancels midpoint sweep with one PWM17 correction to85', m.transfers == n+1)

# Even when no PWM write is needed, explicit home must cancel the running test.
m=fresh();m.send('21')
assert m.call('PCA9685_SetPulseUs',symbols['extra_pca9685'],0,1444)==0
m.u.mem_write(symbols['g_pca9685_pwm17_pulse_us'],struct.pack('<I',1444))
n=m.transfers;m.send('20');settle(m)
check('home cancels active sweep when all targets already match85/95/90',
      m.transfers==n and pulses(m)==HOME and channels(m)==REG_HOME
      and m.var('g_pca9685_extra_state')==0 and m.var('g_pca9685_extra_completed')==0)

m = fresh(); m.send('1921'); m.service(1000); m.service(3000); m.service(500); m.service(3000)
check('explicit21 after teeth retains PWM18/19 targets', pulses(m) == (500, 1186, 1278)
      and m.var('g_pca9685_extra_completed') == 1)
m.send('20')
check('home20 restores all channels after explicit21', pulses(m) == HOME)

for command in (19, 20):
    m = fresh()
    if command == 20: m.send('19')
    m.send('81\n'); m.service(210); m.send(str(command)); m.service(23)
    check('teeth does not disturb compensated blink ' + str(command),
          m.var('g_pca9685_blink_completed') == 1
          and tuple(m.var('g_pca9685_ch%d_pulse_us' % c) for c in range(4)) == (611, 989, 1167, 1211))
    settle(m)
    check('mouth animation and teeth complete independently ' + str(command),
          m.var('g_pca9685_mouth_completed') == 1 and pulses(m) == (ACTIVE if command == 19 else HOME))

# Each failed write, including failed ALL_OFF, preserves truthful target caches.
for command, failed_index, error, persistent in product((19, 20), range(3), (1, 2, 3), (False, True)):
    m = fresh()
    if command == 20: m.send('19')
    before = pulses(m); primary = bytes(m.regs); n = len(m.extra_events)
    target = ACTIVE if command == 19 else HOME
    regs = REG_ACTIVE if command == 19 else REG_HOME
    m.fail_at = m.transfers + failed_index + 1; m.fail_status = error; m.fail_forever = persistent
    m.send(str(command))
    expected = target[:failed_index] + before[failed_index:] if persistent else (0, 0, 0)
    label = str((command, failed_index, error, persistent))
    check('teeth failure stops after failed channel and reports ' + label,
          m.var('g_pca9685_extra_state') == 5 and pulses(m) == expected
          and m.tx[-1] == str(command) + ' ERROR ADDR=0x41; RESET AFTER CHECK\r\n'
          and writes(m, n) == list(zip((6, 10, 14)[:failed_index+1], regs[:failed_index+1])) + [(253, bytes([16]))])
    check('teeth failure isolates primary and reports shutdown status ' + label,
          bytes(m.regs) == primary and m.state == 0
          and m.var('g_pca9685_extra_shutdown_status') == (error if persistent else 0))
    n = m.transfers; m.send('192021'); settle(m)
    check('teeth fault never silently retries ' + label, m.transfers == n and pulses(m) == expected)
    m.fail_at = None; m.fail_forever = False
    check('reset after teeth fault restores85/95/90 ' + label,
          m.init() == 0 and pulses(m) == HOME and m.var('g_pca9685_extra_state') == 0)

for command in (19, 20):
    m = Machine(); m.extra_present = False; m.init(); primary = bytes(m.regs); n = m.transfers
    m.send(str(command))
    check('teeth command with missing board fails without primary motion ' + str(command),
          m.transfers == n and bytes(m.regs) == primary and m.state == 0
          and m.tx[-1] == str(command) + ' ERROR ADDR=0x41; RESET AFTER CHECK\r\n')

m = fresh(); m.send('19'); m.fail_at = m.transfers + 1; m.send('2\n'); n = m.transfers; m.send('1920')
check('primary fault blocks teeth and shuts all three outputs off', m.state == 4
      and pulses(m) == (0, 0, 0) and m.var('g_pca9685_extra_state') == 5 and m.transfers == n)
m = fresh(); m.send('19')
check('explicit reinit restores teeth startup pose', m.init() == 0 and pulses(m) == HOME)

report = {'passed': len(checks), 'checks': checks,
          'binary_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
          'hardware_programmed': False,
          'method': 'Production ARM binary; emulated UART/I2C/time. Startup,19/20 parser, exact writes, isolation, hold,21 override, blink, faults and recovery.'}
(PROJECT/'Objects/teeth_verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('PASS', len(checks), 'teeth19/20 binary checks; no hardware programmed')
