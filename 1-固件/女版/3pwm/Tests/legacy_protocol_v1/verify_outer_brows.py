"""Execute production ARM binary for commands17/18: outer brows only."""
from firmware_emulator import *
from itertools import product

OUTER = (10, 11)
HOME = (1389, 500)       # 80/0 degrees, independently converted to microseconds.
ACTIVE = (1056, 833)     # 50/30 degrees: both outer brows travel30 degrees from home.
OUTPUTS = (0, 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 13, 14, 15)

def pulses(m, channels=OUTER):
    return tuple(m.var('g_pca9685_ch%d_pulse_us' % c) for c in channels)

def regs(us):
    count = (us * 25000000 + 61000000) // 122000000
    return [0, 0, count & 255, count >> 8]

def writes(m, before):
    return [e[1] for e in m.events[before:] if e[0] == 'write']

for command, target, reply in (
    (17, ACTIVE, '17 OUTER BROW CH10-11 50/30 DEG HOLD\r\n'),
    (18, HOME, '18 OUTER BROW CH10-11 80/0 DEG HOLD\r\n'),
):
    for ending in ('', '\r\n', '\n', ' ', '\t'):
        for inner_pose in ('11', '12', '13'):
            m = fresh()
            m.send('2\n4' + inner_pose)
            if command == 18:
                m.send('17')
            before = [m.channel(c) for c in range(16)]
            extra_before = (bytes(m.extra_regs), len(m.extra_events))
            n = len(m.events)
            count = m.var('g_serial_command_count')
            tick = m.now
            m.send(str(command) + ending)
            label = str((command, repr(ending), inner_pose))
            check('outer targets and exact writes ' + label,
                  pulses(m) == target and writes(m, n) == [46, 50]
                  and [m.channel(c) for c in OUTER] == [regs(v) for v in target])
            check('inner brows and all other channels preserved ' + label,
                  all(m.channel(c) == before[c] for c in range(16) if c not in OUTER)
                  and (bytes(m.extra_regs), len(m.extra_events)) == extra_before)
            check('one command, correct reply, no blocking ' + label,
                  m.tx[-1] == reply and m.now == tick
                  and m.var('g_serial_command_count') == count + 1
                  and m.var('g_serial_last_command') == command
                  and m.var('g_pca9685_blink_started') == 0
                  and m.var('g_pca9685_mouth_started') == 0)
            n = m.transfers
            for _ in range(3):
                m.send(str(command))
                m.service(1000)
            m.service(60000)
            check('repeat and hold do not accumulate or rewrite ' + label,
                  m.transfers == n and pulses(m) == target)

# Inner and outer brow commands compose in any order without overwriting
# each other. Include full poses to exercise the shared helper's ranges.
poses = {
    10: (1833, 1000, 1056, 833),
    11: (2000, 833, 1389, 500),
    12: (2111, 722, 1389, 500),
}
for seq in product((13, 14, 17, 18), repeat=2):
    m = fresh()
    expected = list(poses[11])
    for command in seq:
        m.send(str(command))
        if command == 13: expected[:2] = (1833, 1000)
        elif command == 14: expected[:2] = (2000, 833)
        elif command == 17: expected[2:] = ACTIVE
        else: expected[2:] = HOME
    check('independent inner/outer sequence ' + str(seq),
          pulses(m, (8, 9, 10, 11)) == tuple(expected))
for command, target in poses.items():
    m = fresh()
    m.send('1317' if command != 10 else '1418')
    m.send(str(command))
    check('full brow poses still set all four ' + str(command),
          pulses(m, (8, 9, 10, 11)) == target)

for command in (17, 18):
    for gap in (0, 1, 49):
        for start in (1000, 0xfffffff0):
            m = fresh()
            if command == 18: m.send('17')
            count = m.var('g_serial_command_count')
            m.now = start
            m.send('1')
            m.now += gap
            m.send(str(command)[1] + '\n')
            check('two-digit priority and tick wrap ' + str((command, gap, start)),
                  pulses(m) == (ACTIVE if command == 17 else HOME)
                  and m.var('g_serial_command_count') == count + 1
                  and m.var('g_serial_last_command') == command
                  and m.var('g_pca9685_blink_started') == 0
                  and m.var('g_pca9685_mouth_started') == 0
                  and m.var('g_pca9685_ch6_pulse_us') == 580)
    for kind in ('hal', 'overrun', 'reinit'):
        m = fresh()
        if command == 18: m.send('17')
        before = pulses(m)
        m.send('1')
        if kind == 'hal':
            m.uart_status = 1
            m.call('SerialCommand_Poll')
            m.uart_status = 0
        elif kind == 'overrun':
            m.u.mem_write(0x40013800, struct.pack('<I', 8))
            m.call('SerialCommand_Poll')
            m.u.mem_write(0x40013800, b'\0' * 4)
        else:
            m.call('SerialCommand_Init')
        m.send(str(command)[1])
        m.poll_after(100)
        check('RX fault/reset cancels outer command prefix ' + str((command, kind)),
              pulses(m) == before and m.var('g_serial_last_command') != command
              and m.var('g_pca9685_blink_started') == 0)

# On any partial pair failure the existing shared bus fault policy must run.
for command in (17, 18):
    for failindex, status, persistent in product(range(2), (1, 2, 3), (False, True)):
        m = fresh()
        if command == 18: m.send('17')
        before = pulses(m)
        target = ACTIVE if command == 17 else HOME
        n = len(m.events)
        m.fail_at = m.transfers + failindex + 1
        m.fail_status = status
        m.fail_forever = persistent
        m.send(str(command))
        expected = target[:failindex] + before[failindex:] if persistent else (0, 0)
        label = str((command, failindex, status, persistent))
        check('partial outer write stops and latches error ' + label,
              m.state == 4 and pulses(m) == expected
              and m.tx[-1] == str(command) + ' ERROR I2C; RESET AFTER CHECK\r\n'
              and writes(m, n) == [46, 50][:failindex + 1] + [253])
        check('shutdown outcome and cache truth ' + label,
              m.var('g_pca9685_shutdown_status') == (status if persistent else 0)
              and (persistent or not any(pulses(m, OUTPUTS))))
        n = m.transfers
        m.send('171813141011122\n3451\n')
        m.service(10000)
        check('fault prevents further motion ' + label, m.transfers == n)
        m.fail_at = None
        m.fail_forever = False
        check('explicit init restores brow baseline ' + label,
              m.init() == 0 and pulses(m, (8, 9, 10, 11)) == poses[11])

for command in (17, 18):
    m = fresh()
    m.send('2\n413')
    if command == 18: m.send('17')
    preserved = pulses(m, (8, 9, 12, 13, 14, 15))
    m.send('81\n21')
    m.service(210)
    m.send(str(command))
    m.service(23)
    check('outer brow command preserves running blink ' + str(command),
          m.var('g_pca9685_blink_completed') == 1
          and pulses(m, (0, 1, 2, 3)) == (611, 989, 1167, 1211))
    for _ in range(600): m.service(20)
    check('other timed actions complete independently ' + str(command),
          m.var('g_pca9685_mouth_completed') == 1
          and m.var('g_pca9685_extra_completed') == 1
          and pulses(m, (8, 9, 12, 13, 14, 15)) == preserved
          and pulses(m) == (ACTIVE if command == 17 else HOME))

report = {'passed': len(checks), 'checks': checks,
          'binary_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
          'hardware_programmed': False,
          'method': 'Production ARM binary with UART/I2C/time modeled; 17/18 outer-brow targets, isolation, parser, idempotence, concurrent motion and partial I2C faults.'}
(PROJECT/'Objects/outer_brow_verification.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('PASS', len(checks), 'outer-brow checks; no hardware programmed')
