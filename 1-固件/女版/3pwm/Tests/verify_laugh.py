"""Exercise laugh timing, three beats, channel ownership, cancellation and faults."""
from firmware_emulator import *
channels=(7,17,18,19,25,26,27,1,2,3,4,9,10,11,12,5,6,13,15,21,22,23,24)
home=(7.2,85,95,90,95,175,5,0,44,70,64,135,30,80,0,84,150,0,180,0,0,180,180)
valley=(45,91,89,86,99,171,9,18.6,50.9,57.4,55.3,125,40,68,12,84,150,40,140,30,12,150,168)
peak=(75,93,87,84.7,101,169,11,18.6,50.9,57.4,55.3,125,40,68,12,84,150,40,140,30,12,150,168)
def us(a):return 500+(round(a*10)*2000+900)//1800
def pose(m):return tuple(m.var(f'g_pca9685_ch{ch-1}_pulse_us' if ch<=16 else f'g_pca9685_pwm{ch}_pulse_us') for ch in channels)
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def finish(m,ms=8200):
    for _ in range(ms//20):tick(m,20)
for start in (1000,0xffffff80):
    m=fresh();m.now=start;n=m.transfers;m.send('88\n');samples=[pose(m)];peaks=[]
    check('ACK before any motion',m.tx==['88 ACK\r\n'] and n==m.transfers)
    m.send('91\n');check('status exposes active88',m.tx[-1]=='91 STATUS STATE=BUSY ACTIVE=88\r\n')
    for elapsed in range(20,8001,20):
        tick(m,20);p=pose(m);samples.append(p)
        check('bounded calibrated travel',all(min(us(a),us(b))<=v<=max(us(a),us(b)) for v,a,b in zip(p,home,peak)))
        check('nose preserved',m.var('g_pca9685_ch13_pulse_us')==500 and m.var('g_pca9685_ch15_pulse_us')==2500)
        if elapsed<8000:check('no early DONE','88 DONE\r\n' not in m.tx)
        if elapsed in (2800,4400,6000):
            check('exact beat peak',p==tuple(map(us,peak)));peaks.append(elapsed)
        if elapsed in (2000,3600,5200,6800):check('exact beat valley',p==tuple(map(us,valley)))
        if 2000<=elapsed<=6800:check('smile held while jaw laughs',p[7:]==tuple(map(us,peak))[7:])
    check('three peaks',len(peaks)==3)
    check('8s home DONE',m.tx[-1]=='88 DONE\r\n' and pose(m)==tuple(map(us,home)))
    check('20ms steps stay within prior14us bound',max(abs(a-b) for p,q in zip(samples,samples[1:]) for a,b in zip(p,q))<=14)
    n=m.transfers;tick(m,5000);check('idle stops writes',m.transfers==n)
for elapsed in (0,100,2000,2800,3600,6000,6799,7500,7999):
    m=fresh();m.send('88\n');tick(m,elapsed);p=pose(m);m.send('89\n');check('stop starts without jump',p==pose(m))
    m.send('91\n');check('return exposes active89',m.tx[-1]=='91 STATUS STATE=BUSY ACTIVE=89\r\n')
    tick(m,2999);check('return not early',m.var('g_pca9685_laugh_state')==2);tick(m,1)
    check('stop returns all23 channels',m.tx[-1]=='89 DONE\r\n' and '88 DONE\r\n' not in m.tx and pose(m)==tuple(map(us,home)))
m=fresh();m.send('88\n');tick(m,2800);m.send('89\n');tick(m,700);m.send('89\n');tick(m,2300);check('repeated stop preserves deadline',m.tx[-1]=='89 DONE\r\n')
for cmd in ('10','11','12','13,85','14','15,149','16','20','21','22,5','23','24','25','30','31','32','33','40,30','41','42','50','51','60','61','70','71','72','80','81','82','83','84','85','86','87','88','17','18','99'):
    m=fresh();m.send('88\n');n=m.transfers;m.send(cmd+'\n');check('exclusive '+cmd,m.tx[-1]==cmd[:2]+' BUSY\r\n' and n==m.transfers)
for cmd in ('10','13,60','15,80','20','30','40,30','70','80','82','84','85','86','87','17','18','99'):
    for laugh in ('88','89'):
        m=fresh();m.send(cmd+'\n');m.send(laugh+'\n');check('reverse busy '+cmd+'/'+laugh,m.tx[-1]==laugh+' BUSY\r\n')
for cmd in ('90','91','98'):
    m=fresh();m.send('88\n');m.send(cmd+'\n');finish(m);check('query does not cancel '+cmd,m.tx[-1]=='88 DONE\r\n')
for cmd in ('88,1','89,1'):
    m=fresh();n=m.transfers;m.send(cmd+'\n');finish(m);check('parameters rejected without motion',n==m.transfers and 'ERROR' in m.tx[-1])
setup='12\n20\n13,60\n15,80\n30\n70\n40,50\n50\n60\n'
for offset in range(1,24):
    m=fresh();m.send(setup);finish(m,1400);m.send('89\n');m.fail_at=m.transfers+offset;tick(m,750)
    check('write fault latches expression '+str(offset),m.var('g_pca9685_laugh_state')==3 and any(s.startswith('89 ERROR') for s in m.tx))
    n=m.transfers;finish(m);check('fault blocks further writes/DONE',m.transfers==n and '89 DONE\r\n' not in m.tx)
m=fresh();m.send(setup);finish(m,1400);p=pose(m);m.send('88\n');check('arbitrary pose no initial jump',pose(m)==p);finish(m);check('arbitrary pose final home',pose(m)==tuple(map(us,home)))
m=fresh();m.send('88\n');tick(m,2800);m.init();n=m.transfers;finish(m);check('reset cancels laugh',m.transfers==n and pose(m)==tuple(map(us,home)))
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/laugh_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'compiled ARM laugh checks')
