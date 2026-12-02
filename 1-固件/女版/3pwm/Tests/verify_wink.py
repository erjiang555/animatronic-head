"""One calibrated left-eye wink, isolation, interruption and shared bus faults."""
from firmware_emulator import *
channels=(1,2,3,4,9,10,11,12)
others=(5,6,7,13,14,15,16,17,18,19,21,22,23,24,25,26,27)
home=(0,44,70,64,135,30,80,0)
prepared=(0,44,70,64,131,30,80,8)
closed=(62,67,70,64,131,30,80,8)
def us(a):return 500+(round(a*10)*2000+900)//1800
def pose(m,chs=channels):return tuple(m.var(f'g_pca9685_ch{ch-1}_pulse_us' if ch<=16 else f'g_pca9685_pwm{ch}_pulse_us') for ch in chs)
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def finish(m,ms=3200):
    for _ in range(ms//20):tick(m,20)
for start in (1000,0xffffff80):
    m=fresh();m.now=start;n=m.transfers;untouched=pose(m,others);m.send('17\n');samples=[pose(m)]
    check('ACK without immediate movement',m.tx==['17 ACK\r\n'] and n==m.transfers)
    m.send('91\n');check('active17 query',m.tx[-1]=='91 STATUS STATE=BUSY ACTIVE=17\r\n')
    for elapsed in range(20,3001,20):
        tick(m,20);p=pose(m);samples.append(p)
        check('inside calibrated eyelid/brow endpoints',all(min(us(a),us(b))<=v<=max(us(a),us(b)) for v,a,b in zip(p,home,closed)))
        check('jaw gaze cheeks nose and lips preserved',pose(m,others)==untouched)
        check('right eye remains open',p[2:4]==tuple(map(us,home))[2:4])
        if elapsed<3000:check('no early DONE','17 DONE\r\n' not in m.tx)
        if elapsed in (800,1800):check('light left brow pose',p==tuple(map(us,prepared)))
        if 1200<=elapsed<=1400:check('closed eye hold200ms',p==tuple(map(us,closed)))
    check('3s home and DONE',m.tx[-1]=='17 DONE\r\n' and pose(m)==tuple(map(us,home)))
    check('bounded400ms eyelid easing',max(abs(a-b) for p,q in zip(samples,samples[1:]) for a,b in zip(p,q))<=52)
    n=m.transfers;tick(m,5000);check('no writes after completion',m.transfers==n)
for elapsed in (0,100,800,1200,1399,1500,1800,2999):
    m=fresh();m.send('17\n');tick(m,elapsed);p=pose(m);m.send('18\n');check('stop no jump',pose(m)==p)
    tick(m,1499);check('return not early',m.var('g_pca9685_wink_state')==2);tick(m,1)
    check('1.5s home latest DONE only',m.tx[-1]=='18 DONE\r\n' and '17 DONE\r\n' not in m.tx and pose(m)==tuple(map(us,home)))
m=fresh();m.send('17\n');tick(m,1200);m.send('18\n');tick(m,500);m.send('18\n');tick(m,1000);check('repeat stop preserves deadline',m.tx[-1]=='18 DONE\r\n')
for cmd in ('10','11','12','13,85','14','15,149','16','17','20','21','22,5','23','24','25','30','31','32','33','40,30','41','42','50','51','60','61','70','71','72','80','81','82','83','84','85','86','87','88','89','99'):
    m=fresh();m.send('17\n');n=m.transfers;m.send(cmd+'\n');check('exclusive '+cmd,m.tx[-1]==cmd[:2]+' BUSY\r\n' and n==m.transfers)
for cmd in ('10','13,60','15,80','20','30','40,30','70','80','82','84','85','86','87','88','89','99'):
    for wink in ('17','18'):
        m=fresh();m.send(cmd+'\n');m.send(wink+'\n');check('reverse busy '+cmd+'/'+wink,m.tx[-1]==wink+' BUSY\r\n')
for cmd in ('90','91','98'):
    m=fresh();m.send('17\n');m.send(cmd+'\n');finish(m);check('queries preserve accepted wink '+cmd,m.tx[-1]=='17 DONE\r\n')
for cmd in ('17,1','18,1'):
    m=fresh();n=m.transfers;m.send(cmd+'\n');finish(m);check('parameters rejected',n==m.transfers and 'ERROR' in m.tx[-1])
setup='12\n20\n13,60\n15,80\n30\n70\n40,50\n50\n60\n'
for offset in range(1,9):
    m=fresh();m.send(setup);finish(m,1800);m.send('18\n');m.fail_at=m.transfers+offset;tick(m,750)
    check('any written channel fault latches '+str(offset),m.var('g_pca9685_wink_state')==3 and any(s.startswith('18 ERROR') for s in m.tx))
    n=m.transfers;finish(m);check('fault blocks later writes/DONE',m.transfers==n and '18 DONE\r\n' not in m.tx)
m=fresh();m.send(setup);finish(m,1800);p=pose(m);untouched=pose(m,others);m.send('17\n');check('arbitrary pose no jump',pose(m)==p)
for _ in range(160):tick(m,20);check('non-wink channels stay at arbitrary pose',pose(m,others)==untouched)
check('arbitrary brows/eyes home',pose(m)==tuple(map(us,home)))
m=fresh();m.send('17\n');tick(m,1200);m.init();n=m.transfers;finish(m);check('reset cancels wink',m.transfers==n and pose(m)==tuple(map(us,home)))
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/wink_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'compiled ARM wink checks')
