"""Production-binary parser checks for face commands 2/3/4/5."""
from firmware_emulator import *

def face(m):
    return tuple(m.var('g_pca9685_ch%d_pulse_us' % ch) for ch in (12, 13, 14, 15))

HOME = (500, 500, 2500, 2500)
RAISED = (1167, 500, 1833, 2500)

for ending in ('', '\n', '\r\n', ' ', '\t'):
    for start in (1000, 0xfffffff0):
        m = fresh()
        m.now = start
        before = bytes(m.regs)
        n = m.transfers
        tick = m.now
        m.send('2' + ending)
        label = str((repr(ending), start))
        if not ending:
            check('bare 2 awaits possible suffix ' + label,
                  m.transfers == n and m.var('g_serial_command_count') == 0)
            m.poll_after(49)
            check('bare 2 waits through 49ms ' + label, face(m) == HOME)
            m.poll_after(1)
        else:
            check('delimited 2 does not block ' + label, m.now == tick)
        check('command 2 raises only cheeks ' + label,
              face(m) == RAISED and m.var('g_serial_command_count') == 1
              and m.var('g_serial_last_command') == 2
              and m.tx[-1] == '2 CHEEK PWM13/15 60/120 DEG HOLD\r\n'
              and all(m.channel(ch) == list(before[6+4*ch:10+4*ch])
                      for ch in range(16) if ch not in (12, 14)))
        n = m.transfers
        m.poll_after(1000)
        check('command 2 holds without retry ' + label,
              m.transfers == n and m.var('g_serial_command_count') == 1)
        m.send('3')
        check('command 3 immediately restores cheeks ' + label,
              face(m) == HOME and m.var('g_serial_last_command') == 3
              and m.tx[-1] == '3 CHEEK PWM13/15 0/180 DEG HOLD\r\n')

for kind in ('hal', 'overrun', 'reinit'):
    m = fresh()
    m.send('2')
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
    check('UART error/reset cancels pending cheek motion ' + kind,
          face(m) == HOME and m.var('g_serial_command_count') == 0 and not m.tx)

for command in (21, 22, 23, 24, 25):
    for gap in (0, 49):
        for start in (1000, 0xfffffff0):
            m = fresh()
            m.now = start
            m.send('2')
            m.now += gap
            m.send(str(command)[1] + '\n')
            m.poll_after(100)
            check('two-digit 2-prefix never raises cheeks ' + str((command, gap, start)),
                  face(m) == HOME and m.var('g_serial_command_count') == 1
                  and m.var('g_serial_last_command') == command
                  and not any(reply.startswith('2 ') for reply in m.tx))

# At/after 50ms the prefix is a standalone 2, as documented. A late suffix
# is then handled as a new input, never as the original two-digit command.
for gap in (49, 50, 51):
    for start in (1000, 0xfffffff0):
        m = fresh()
        m.now = start
        m.send('2')
        m.now += gap
        m.send('1\n')
        check('2/21 framing deadline and wrap ' + str((gap, start)),
              (face(m) == HOME and m.var('g_serial_last_command') == 21
               and m.var('g_pca9685_blink_started') == 0) if gap < 50 else
              (face(m) == RAISED and m.var('g_serial_last_command') == 1
               and m.var('g_pca9685_blink_started') == 1
               and m.var('g_pca9685_extra_started') == 0))

for command in (28, 29):
    for ending in ('', '\n', '\r\n', ' ', '\t'):
        for gap in (0, 49):
            m = fresh()
            m.send('2\n4')
            n = m.transfers
            before = bytes(m.regs)
            count = m.var('g_serial_command_count')
            replies = list(m.tx)
            m.send(str(command)[0])
            m.now += gap
            m.send(str(command)[1] + ending)
            m.poll_after(100)
            check('retired/unsupported pair consumes suffix ' + str((command, repr(ending), gap)),
                  m.transfers == n and bytes(m.regs) == before and m.tx == replies
                  and m.var('g_serial_command_count') == count)

for ending in ('', '\n', '\r\n', ' ', '\t'):
    for pose in ('15', '16'):
        m = fresh()
        m.send(pose)
        n = m.transfers
        before = bytes(m.regs)
        replies = list(m.tx)
        count = m.var('g_serial_command_count')
        m.send('9' + ending)
        label = str((repr(ending), pose))
        check('removed 9 has no immediate output ' + label,
              m.transfers == n and bytes(m.regs) == before and m.tx == replies
              and m.var('g_serial_command_count') == count
              and m.var('g_serial_last_command') == int(pose))
        m.poll_after(1000)
        check('removed 9 has no delayed output ' + label,
              m.transfers == n and bytes(m.regs) == before and m.tx == replies
              and m.var('g_serial_command_count') == count)

for byte in (b'\x02', b'\x03', b'\x04', b'\x05'):
    m = fresh()
    n = m.transfers
    m.send(byte)
    m.poll_after(100)
    check('binary control bytes are not ASCII commands ' + repr(byte),
          face(m) == HOME and m.transfers == n and not m.tx)

for command in (2, 3, 4, 5):
    m = fresh()
    m.send('2\n4' if command in (3, 5) else '35')
    m.send('1\n')
    m.service(210)
    m.send(str(command) + '\n')
    m.service(23)
    m.call('SerialCommand_ReportBlinkCompletion', 1)
    check('face command preserves in-flight blink ' + str(command),
          m.var('g_pca9685_blink_completed') == 1
          and m.tx[-1] == '1 DONE BOTH EYES\r\n')

m = fresh()
m.send('4')
before_eye = m.channel(4)
m.send('5')
for _ in range(500):
    m.service(20)
check('command 5 restores nose and does not start old eye sweep',
      face(m) == HOME and m.channel(4) == before_eye
      and m.var('g_pca9685_eye_sweep_started') == 0
      and m.var('g_pca9685_eye_sweep_completed') == 0
      and m.tx[-1] == '5 NOSE PWM14/16 0/180 DEG HOLD\r\n')

check('27 has no old eyelid command and now restores cheeks',
      b'27=LOWER40' not in image.read_bytes()
      and b'27 DONE CHEEK REST PWM13/15 0/180 DEG HOLD\r\n' in image.read_bytes())
check('removed 9 not advertised and has no command reply',
      b'9=CLOSE62' not in image.read_bytes()
      and not any(text.startswith(b'9 ') for text in image.read_bytes().split(b'\0')))
for initial in ('15','16'):
 for start in (1000,0xfffffff0):
  for gap in (0,1,49):
   for ending in ('','\n','\r\n',' ','\t'):
    m=fresh();m.send(initial);m.send('19 22 2 4')
    before=bytes(m.regs),bytes(m.extra_regs)
    n=m.transfers;count=m.var('g_serial_command_count');replies=list(m.tx)
    m.now=start;m.send('2');m.now+=gap;m.send('8'+ending);m.poll_after(10000)
    check('removed28 preserves both boards and consumes prefix '+str((initial,start,gap,repr(ending))),
          (bytes(m.regs),bytes(m.extra_regs))==before and m.transfers==n
          and m.tx==replies and m.var('g_serial_command_count')==count
          and m.var('g_pca9685_mouth_started')==0)

m=fresh();n=m.transfers;m.send(b'\x1c2828');m.poll_after(100)
check('binary28 and repeated28 do not execute',m.transfers==n and not m.tx
      and m.var('g_serial_command_count')==0)
check('removed28 function and serial banners absent from binary',
      'PCA9685_CloseLeftLowerEyelid' not in symbols
      and b'28=LOWER67' not in image.read_bytes()
      and not any(s.startswith(b'28 ') for s in image.read_bytes().split(b'\0')))

report = {'passed': len(checks), 'checks': checks,
          'binary_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
          'hardware_programmed': False,
          'method': 'Production ARM firmware with modeled UART/I2C/time; 2-5 face map, removed 9/27/29, prefix boundaries, BUSY and output isolation. Teeth19/20 covered separately.'}
(PROJECT/'Objects/command_map_verification.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('PASS',len(checks),'face command-map checks; no hardware programmed')
