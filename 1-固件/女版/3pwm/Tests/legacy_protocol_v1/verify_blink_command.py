"""Command 1 blink and face command remap to2/3/4/5: execute production ARM firmware without hardware."""
from firmware_emulator import *

OPEN = (611, 989, 1167, 1211)
CLOSED = (1189, 1244, 811, 889)

def eyes(m):
    return tuple(m.var('g_pca9685_ch%d_pulse_us' % ch) for ch in range(4))

def update(m, ms):
    previous = m.var('g_pca9685_blink_state')
    m.service(ms)
    m.call('SerialCommand_ReportBlinkCompletion', previous)

m=fresh();m.send('15')
check('close15 right upper28 has correct reply and enabled CH2 count166',
      m.channel(2)==[0,0,166,0] and eyes(m)==CLOSED
      and m.tx[-1]=='15 BOTH EYES CLOSED CH0-3 62/67/28/35 DEG HOLD\r\n')
m.send('16');m.send('1\n')
check('blink1 shares right upper28 while startup/open remain60',m.channel(2)==[0,0,166,0])
update(m,233)
check('blink1 restores right upper60 exact PWM',m.channel(2)==[0,0,239,0] and eyes(m)==OPEN)

for ending in ('\r\n', '\n', ' ', '\t', ''):
    for start in (1000, 0xfffffff0):
        m = fresh()
        m.now = start
        before = [m.channel(ch) for ch in range(16)]
        extra_before = (bytes(m.extra_regs), len(m.extra_events))
        tick = m.now
        m.send('1' + ending)
        label = str((repr(ending), start))
        if not ending:
            check('bare 1 waits for suffix ' + label,
                  eyes(m) == OPEN and m.var('g_serial_command_count') == 0)
            m.poll_after(49)
            check('bare 1 not executed before 50ms ' + label, eyes(m) == OPEN)
            m.poll_after(1)
        else:
            check('delimited 1 starts without blocking ' + label, m.now == tick)
        check('1 starts one four-eyelid blink ' + label,
              eyes(m) == CLOSED and m.var('g_pca9685_blink_started') == 1
              and m.var('g_serial_last_command') == 1
              and m.var('g_serial_command_count') == 1
              and m.tx[-1] == '1 START BOTH EYES BLINK\r\n')
        check('1 leaves all non-eyelid outputs alone ' + label,
              all(m.channel(ch) == before[ch] for ch in range(4, 16))
              and (bytes(m.extra_regs), len(m.extra_events)) == extra_before)
        update(m, 199)
        check('1 holds closed until 200ms ' + label, eyes(m) == CLOSED)
        update(m, 1)
        check('1 left reopens at 200ms ' + label,
              eyes(m) == OPEN[:2] + CLOSED[2:]
              and not any('DONE' in reply for reply in m.tx))
        update(m, 32)
        check('1 right waits until 233ms ' + label, eyes(m) == OPEN[:2] + CLOSED[2:])
        update(m, 1)
        check('1 completes with its own reply ' + label,
              eyes(m) == OPEN and m.var('g_pca9685_blink_completed') == 1
              and m.tx[-1] == '1 DONE BOTH EYES\r\n')
        n = m.transfers
        update(m, 5000)
        check('1 does not repeat or duplicate DONE ' + label,
              m.transfers == n and m.tx.count('1 DONE BOTH EYES\r\n') == 1)

# Complete two-digit commands must not trigger the newly mapped single digit.
for command in range(10, 19):
    m = fresh()
    m.send(str(command) + '\r\n')
    m.poll_after(100)
    check('two-digit priority ' + str(command),
          m.var('g_serial_command_count') == 1
          and m.var('g_serial_last_command') == command
          and m.var('g_pca9685_blink_started') == 0)

for data in (b'\x01', b'1x', b'1\x00', b'1\xff'):
    m = fresh()
    m.send(data)
    m.poll_after(100)
    check('invalid input does not blink ' + repr(data), m.var('g_pca9685_blink_started') == 0)

for kind in ('hal', 'overrun', 'reinit'):
    m = fresh()
    m.send('1')
    m.now += 50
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
    m.poll_after(100)
    check('fault/reset cancels pending 1 ' + kind,
          eyes(m) == OPEN and m.var('g_pca9685_blink_started') == 0)

for command, target in ((13, (1833, 1000)), (14, (2000, 833))):
    for gap in (0, 49):
        m = fresh()
        m.send('10')
        before = bytes(m.regs)
        count = m.var('g_serial_command_count')
        m.send('1')
        m.now += gap
        m.send(str(command)[1] + '\n')
        check('fragmented 13/14 still only control inner brows ' + str((command, gap)),
              tuple(m.var('g_pca9685_ch%d_pulse_us' % ch) for ch in (8, 9)) == target
              and all(m.channel(ch) == list(before[6+4*ch:10+4*ch])
                      for ch in range(16) if ch not in (8, 9))
              and m.var('g_serial_last_command') == command
              and m.var('g_serial_command_count') == count + 1
              and m.var('g_pca9685_blink_started') == 0)

for command in (21, 22, 23):
    for gap in (0, 49):
        m = fresh()
        m.send('4')
        count = m.var('g_serial_command_count')
        m.send('2')
        m.now += gap
        m.send(str(command)[1] + '\n')
        check('retained 2-prefix command ' + str((command, gap)),
              m.var('g_serial_last_command') == command
              and m.var('g_serial_command_count') == count + 1
              and m.tx[-1].startswith(str(command) + ' ')
              and m.var('g_pca9685_blink_started') == 0)

for ending in ('', '\n', '\r\n', ' ', '\t'):
    for gap in (0, 1, 49):
        m = fresh()
        n = m.transfers
        m.send('2')
        m.now += gap
        m.send('9' + ending)
        m.poll_after(100)
        check('removed 29 never becomes standalone 2/9 ' + str((repr(ending), gap)),
              m.transfers == n and eyes(m) == OPEN
              and m.var('g_serial_command_count') == 0
              and m.var('g_pca9685_blink_started') == 0 and not m.tx)

for ending in ('', '\n', '\r\n', ' ', '\t'):
    for gap in (0, 49):
        for start in (1000, 0xfffffff0):
            m = fresh()
            m.send('4')
            m.now = start
            before = bytes(m.regs)
            n = m.transfers
            count = m.var('g_serial_command_count')
            replies = list(m.tx)
            m.send('2')
            m.now += gap
            m.send('0' + ending)
            m.poll_after(1000)
            check('teeth home20 does not restore active nose ' + str((repr(ending), gap, start)),
                  bytes(m.regs) == before and m.transfers == n
                  and m.tx == replies + ['20 TEETH PWM17-19 85/95/90 DEG HOLD\r\n']
                  and m.var('g_serial_command_count') == count + 1
                  and m.var('g_serial_last_command') == 20)

for second in (1, 9, 28, 29):
    m = fresh()
    m.send('1\n')
    update(m, 210)
    n = m.transfers
    replies = list(m.tx)
    m.send(str(second) + '\n')
    label = str(second)
    check('repeat 1 is BUSY and removed commands are ignored ' + label,
          (m.tx[-1] == '1 BUSY\r\n' if second == 1 else m.tx == replies)
          and m.transfers == n
          and m.var('g_pca9685_blink_started') == 1)
    update(m, 23)
    check('original deadline and completion retained ' + label,
          m.tx[-1] == '1 DONE BOTH EYES\r\n'
          and eyes(m) == OPEN and m.var('g_pca9685_blink_completed') == 1)
    m.send('1\n')
    update(m, 233)
    check('another explicit command starts next blink ' + label,
          m.tx[-1] == '1 DONE BOTH EYES\r\n'
          and m.var('g_pca9685_blink_completed') == 2)

for command, expected in (('15', CLOSED), ('16', OPEN)):
    m = fresh()
    m.send('1\n')
    update(m, 210)
    m.send(command)
    update(m, 23)
    check('manual pose override retained ' + command, eyes(m) == expected)

for other in (1, 29):
    m = fresh()
    m.send('1\n')
    m.send(str(other) + '\n')
    m.fail_at = m.transfers + 1
    update(m, 200)
    check('late I2C error uses command 1 ' + str(other),
          m.tx[-1] == '1 I2C ERROR; OUTPUT NOT GUARANTEED\r\n'
          and m.var('g_pca9685_blink_completed') == 0)

for offset in range(1, 5):
    m = fresh()
    m.fail_at = m.transfers + offset
    m.send('1\n')
    n = m.transfers
    update(m, 1000)
    m.send('1\n')
    check('partial closure failure stays latched ' + str(offset),
          m.tx[-1] == '1 ERROR I2C; RESET AFTER CHECK\r\n'
          and m.var('g_pca9685_blink_completed') == 0 and m.transfers == n)

check('removed command 29 has no advertised command or replies',
      all(msg not in image.read_bytes() for msg in
          (b'29=BOTH_BLINK', b'29 START', b'29 BUSY', b'29 DONE', b'29 ERROR')))
for command in (19, 20):
    check('teeth command has no old nose reply ' + str(command),
          (str(command) + ' NOSE').encode() not in image.read_bytes())
check('old eye sweep command5 has no replies',
      re.search(rb'(?<![0-9])(?:5 START CH4|5 DONE CH4|5 BUSY|5=EYE_SWEEP)', image.read_bytes()) is None)
report = {'passed': len(checks), 'checks': checks,
          'binary_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
          'hardware_programmed': False,
          'method': 'Production ARM binary, emulated UART/I2C/time; command 1, face command remap to2/3/4/5, retained10-23; removed28, timing, replies, parser and fault handling.'}
(PROJECT / 'Objects/blink_command1_verification.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('PASS', len(checks), 'command1 blink checks; no hardware programmed')
