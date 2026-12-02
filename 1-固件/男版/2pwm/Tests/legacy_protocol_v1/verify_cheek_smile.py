"""Production ARM checks for gentle cheek trajectories, framing and faults."""
from firmware_emulator import *

HOME = (500, 2500)
SMILE = (667, 2333)


def cheeks(m):
    return m.var('g_pca9685_ch12_pulse_us'), m.var('g_pca9685_ch14_pulse_us')


def tick(m, milliseconds):
    previous = m.var('g_pca9685_cheek_state')
    m.service(milliseconds)
    m.call('SerialCommand_ReportCheekCompletion', previous)


for command, target, text in ((26, SMILE, 'SMILE PWM13/15 15/165'), (27, HOME, 'REST PWM13/15 0/180')):
    for initial in ('', '2\n', '3'):
        m = fresh()
        if initial: m.send(initial)
        before = [m.channel(c) for c in range(16)]
        extra = bytes(m.extra_regs)
        start = cheeks(m)
        transfers = m.transfers
        now = m.now
        m.send(str(command) + '\r\n')
        check('START schedules without output or blocking ' + str((command, initial)),
              m.now == now and m.transfers == transfers and cheeks(m) == start
              and m.tx[-1] == f'{command} START CHEEK ' + ('SMILE\r\n' if command == 26 else 'REST\r\n'))
        samples = [start]
        for elapsed in range(20, 601, 20):
            tick(m, 20)
            current = cheeks(m)
            for i in range(2):
                check('bounded monotonic trajectory ' + str((command, initial, elapsed, i)),
                      min(start[i], target[i]) <= current[i] <= max(start[i], target[i])
                      and (current[i] - samples[-1][i]) * (target[i] - start[i]) >= 0)
            if elapsed < 600:
                check('no early completion ' + str((command, initial, elapsed)),
                      m.var('g_pca9685_cheek_state') == 1 and not any(' DONE ' in t for t in m.tx))
            samples.append(current)
        check('exact endpoint and completed reply ' + str((command, initial)),
              cheeks(m) == target and m.var('g_pca9685_cheek_state') == 0
              and m.tx[-1] == f'{command} DONE CHEEK {text} DEG HOLD\r\n')
        check('other channels unchanged ' + str((command, initial)),
              all(m.channel(c) == before[c] for c in range(16) if c not in (12, 14))
              and bytes(m.extra_regs) == extra)
        transfers = m.transfers
        replies = list(m.tx)
        tick(m, 10000)
        check('hold has no writes or duplicate DONE ' + str((command, initial)),
              m.transfers == transfers and m.tx == replies)
        # From home, the largest 20-ms step stays below one nominal servo degree.
        if command == 26 and initial in ('', '3'):
            check('small 20ms increments', max(abs(b[0] - a[0]) for a, b in zip(samples, samples[1:])) <= 9)

for command in (26, 27):
    for gap in (0, 1, 49):
        for ending in ('', '\n', '\r\n', ' ', '\t'):
            m = fresh(); m.send('2'); m.now += gap; m.send(str(command)[1] + ending)
            check('two-digit framing consumes prefix ' + str((command, gap, repr(ending))),
                  m.var('g_serial_command_count') == 1 and m.var('g_serial_last_command') == command
                  and cheeks(m) == HOME and m.var('g_pca9685_ch6_pulse_us') == 580)

for start in (0, 0xffffff80):
    m = fresh(); m.now = start; m.send('26\n'); tick(m, 19)
    check('20ms update gate ' + str(start), cheeks(m) == HOME)
    tick(m, 580)
    check('599ms is still active ' + str(start), m.var('g_pca9685_cheek_state') == 1)
    tick(m, 1)
    check('600ms completes across wrap ' + str(start), cheeks(m) == SMILE and m.var('g_pca9685_cheek_completed') == 1)
    m.send('27'); tick(m, 5000)
    check('late service lands directly on final home', cheeks(m) == HOME and m.var('g_pca9685_cheek_state') == 0)

for repeated in (26, 27):
    m = fresh(); m.send('26'); tick(m, 200); before = cheeks(m); n = m.transfers
    m.send(str(repeated))
    check('BUSY preserves active trajectory ' + str(repeated),
          m.tx[-1] == f'{repeated} BUSY\r\n' and m.transfers == n and cheeks(m) == before)
    tick(m, 400)
    check('BUSY does not restart deadline ' + str(repeated), cheeks(m) == SMILE and m.var('g_pca9685_cheek_state') == 0)

for manual, target in (('2\n', (1167, 1833)), ('3', HOME)):
    m = fresh(); m.send('26'); tick(m, 200); m.send(manual); n = m.transfers; tx = list(m.tx)
    tick(m, 2000)
    check('manual cheek command cancels ramp ' + manual, cheeks(m) == target and m.transfers == n and m.tx == tx
          and m.var('g_pca9685_cheek_completed') == 0)

m = fresh(); m.send('26'); tick(m, 200); m.init(); n = m.transfers; tick(m, 2000)
check('reinit cancels motion without delayed writes', cheeks(m) == HOME and m.transfers == n and m.var('g_pca9685_cheek_state') == 0)
m = fresh(); m.send('26'); m.send('1\n4'); tick(m, 300); tick(m, 300)
check('blink and nose run beside smile', cheeks(m) == SMILE and m.var('g_pca9685_blink_completed') == 1
      and (m.var('g_pca9685_ch13_pulse_us'), m.var('g_pca9685_ch15_pulse_us')) == (833, 2222))

for command in (26, 27):
    for index in (1, 2):
        for status in (1, 2, 3):
            for persistent in (False, True):
                m = fresh()
                if command == 27: m.send('26'); tick(m, 600)
                m.send(str(command)); m.fail_at = m.transfers + index; m.fail_status = status; m.fail_forever = persistent
                tick(m, 300)
                check('partial write fault stops ramp ' + str((command,index,status,persistent)),
                      m.state == 4 and m.var('g_pca9685_cheek_state') == 2
                      and m.tx[-1] == f'{command} I2C ERROR; OUTPUT NOT GUARANTEED\r\n')
                n = m.transfers; tick(m, 10000); m.send('26 27')
                check('fault does not retry motion', m.transfers == n and m.var('g_pca9685_cheek_state') == 2)
                m.fail_at = None; m.fail_forever = False
                check('explicit recovery restores baseline', m.init() == 0 and cheeks(m) == HOME)

report = {'passed': len(checks), 'checks': checks, 'binary_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
          'hardware_programmed': False, 'method': 'Actual ARM image in Unicorn; checks gentle-cheek timing, independent channels, cancellation, BUSY, framing, partial I2C faults and recovery.'}
(PROJECT / 'Objects/cheek_smile_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS', len(checks), 'gentle cheek checks; no hardware programmed')
