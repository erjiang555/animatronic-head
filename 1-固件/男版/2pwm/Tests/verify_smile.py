"""Exercise the production ARM smile, interrupts, bounds and board failures."""
from firmware_emulator import *

channels=(13,15,21,22,23,24)
def pulse(m,ch):return m.var(f'g_pca9685_ch{ch-1}_pulse_us' if ch<=16 else f'g_pca9685_pwm{ch}_pulse_us')
def us(a):return 500+(round(a*10)*2000+900)//1800
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def finish(m):
    for _ in range(50):tick(m,20)
def expected(value):
    x=round(value*10);cheek=(200*x+500)//1000;lift=(300*x+500)//1000;pull=(lift*4+5)//10
    return tuple(us(a/10) for a in (cheek,1800-cheek,lift,pull,1800-lift,1800-pull))
for start in (1000,0xffffff80):
    for value in (0,0.1,25,50,75.5,100):
        m=fresh();m.now=start;before=(len(m.events),len(m.extra_events));m.send(f'82,{value:g}\n')
        check(f'ACK {start} {value}',m.tx[-1]==f'82 ACK {value:g}\r\n')
        check('setter does not write',before==(len(m.events),len(m.extra_events)))
        tick(m,799)
        if value>=1:check('not early',not any('DONE' in s for s in m.tx))
        tick(m,1);check('exact synchronized target',tuple(pulse(m,ch) for ch in channels)==expected(value))
        check('matching DONE',m.tx[-1]==f'82 DONE {value:g}\r\n')
        check('only smile channels written',all(e[1] in (54,62) for e in m.events[before[0]:]) and all(e[1] in (22,26,30,34) for e in m.extra_events[before[1]:]))
        m.send('83\n');finish(m);check('home after hold',m.tx[-1]=='83 DONE\r\n' and tuple(pulse(m,ch) for ch in channels)==expected(0))
for bad in ('82,100.1','82,-1','82,1.23','83,50'):
    m=fresh();n=m.transfers;m.send(bad+'\n');finish(m);check('invalid inert '+bad,m.transfers==n and 'ERROR' in m.tx[-1])
m=fresh();m.send('82\n');tick(m,200);before=tuple(pulse(m,ch) for ch in channels);m.send('82,50\n')
check('retarget no jump',tuple(pulse(m,ch) for ch in channels)==before);finish(m)
check('default to parameter latest only',m.tx[-1]=='82 DONE 50\r\n' and '82 DONE\r\n' not in m.tx)
m=fresh();m.send('82,100\n');tick(m,400);m.send('82,100\n');tick(m,400)
check('same target retains finish time',m.tx[-1]=='82 DONE 100\r\n')
m=fresh();m.send('82\n');tick(m,300);m.send('83\n');finish(m)
check('home overrides smile',m.tx[-1]=='83 DONE\r\n' and '82 DONE\r\n' not in m.tx and tuple(pulse(m,ch) for ch in channels)==expected(0))
for cmd in ('30,20','31','70,20','71','72,20','99'):
    m=fresh();m.send('82\n');m.send(cmd+'\n');check('conflict '+cmd,m.tx[-1]==cmd[:2]+' BUSY\r\n')
for cmd in ('30,20','70,20','72,20'):
    m=fresh();m.send(cmd+'\n');m.send('82\n');check('reverse conflict '+cmd,m.tx[-1]=='82 BUSY\r\n')
m=fresh();m.send('82\n80\n');finish(m);check('speech and smile distinct', '82 DONE\r\n' in m.tx and '80 ACK\r\n' in m.tx)
# First tick at 400ms writes all six targets. Each failing write must stop both
# tracks immediately; shutdown writes are allowed, automatic servo writes are not.
for offset in range(1,7):
    for status in (1,2,3):
        m=fresh();m.send('82\n');main_before=len(m.events);m.fail_at=m.transfers+offset;m.fail_status=status
        tick(m,400);n=m.transfers;finish(m)
        check(f'fault cancels both {offset} {status}',m.transfers==n and any(s.startswith('82 ERROR') for s in m.tx) and '82 DONE\r\n' not in m.tx)
        if offset<=4:check('extension fault immediately cancels cheek writes',len(m.events)==main_before)
m=fresh();m.send('82\n');tick(m,200);check('reinit succeeds',m.init()==0);n=m.transfers;finish(m)
check('reinit cancels smile',m.transfers==n and tuple(pulse(m,ch) for ch in channels)==expected(0))
record={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/smile_verification.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print('PASS',len(checks),'production ARM smile checks')
