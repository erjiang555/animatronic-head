"""Compiled ARM surprise endpoints, timing, interruption and shared-channel faults."""
from firmware_emulator import *
channels=(7,17,18,19,25,26,27,1,2,3,4,9,10,11,12,5,6,13,15,21,22,23,24)
home=(7.2,85,95,90,95,175,5,0,44,70,64,135,30,80,0,84,150,0,180,0,0,180,180)
peak=(75,85,95,90,95,175,5,0,44,70,64,120,45,60,20,84,150,0,180,0,0,180,180)
def us(a):return 500+(round(a*10)*2000+900)//1800
def pose(m):return tuple(m.var(f'g_pca9685_ch{ch-1}_pulse_us' if ch<=16 else f'g_pca9685_pwm{ch}_pulse_us') for ch in channels)
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def finish(m,ms=6200):
    for _ in range(ms//20):tick(m,20)
for start in (1000,0xffffff80):
    m=fresh();m.now=start;n=m.transfers;m.send('86\n');samples=[pose(m)]
    check('ACK without pose jump',m.tx==['86 ACK\r\n'] and n==m.transfers)
    for elapsed in range(20,6001,20):
        tick(m,20);p=pose(m);samples.append(p)
        check('inside calibrated targets',all(min(us(a),us(b))<=v<=max(us(a),us(b)) for v,a,b in zip(p,home,peak)))
        if elapsed<6000:check('no early completion',m.tx==['86 ACK\r\n'])
        if 2500<=elapsed<=4000:check('hold exact peak',p==tuple(map(us,peak)))
        check('nose remains unchanged',m.var('g_pca9685_ch13_pulse_us')==500 and m.var('g_pca9685_ch15_pulse_us')==2500)
    check('complete6s and home',m.tx[-1]=='86 DONE\r\n' and pose(m)==tuple(map(us,home)))
    check('smooth20ms changes',max(abs(a-b) for p,q in zip(samples,samples[1:]) for a,b in zip(p,q))<=14)
    n=m.transfers;tick(m,5000);check('no writes after done',m.transfers==n)
for elapsed in (0,100,1000,2500,3999,5000,5999):
    m=fresh();m.send('86\n');tick(m,elapsed);p=pose(m);m.send('87\n');check('stop no jump',p==pose(m))
    tick(m,2999);check('stop not early',m.var('g_pca9685_surprise_state')==2);tick(m,1)
    check('stop3s home latest only',m.tx[-1]=='87 DONE\r\n' and '86 DONE\r\n' not in m.tx and pose(m)==tuple(map(us,home)))
m=fresh();m.send('86\n');tick(m,1500);m.send('87\n');tick(m,700);m.send('87\n');tick(m,2300);check('repeated stop keeps deadline',m.tx[-1]=='87 DONE\r\n')
for cmd in ('10','11','12','13,85','14','15,149','16','20','21','22,5','23','24','25','30','31','32','33','40,30','41','42','50','51','60','61','70','71','72','80','81','82','83','84','85','86','88','89','17','18','99'):
    m=fresh();m.send('86\n');n=m.transfers;m.send(cmd+'\n');check('exclusive '+cmd,m.tx[-1]==cmd[:2]+' BUSY\r\n' and n==m.transfers)
for cmd in ('10','13,60','15,80','20','30','40,30','70','80','82','84','85','88','89','17','18','99'):
    m=fresh();m.send(cmd+'\n');m.send('86\n');check('reverse busy '+cmd,m.tx[-1]=='86 BUSY\r\n')
for cmd in ('90','91','98'):
    m=fresh();m.send('86\n');m.send(cmd+'\n');finish(m);check('queries and98 '+cmd,m.tx[-1]=='86 DONE\r\n')
for cmd in ('86,1','87,1'):
    m=fresh();n=m.transfers;m.send(cmd+'\n');finish(m);check('invalid parameter inert',n==m.transfers and 'ERROR' in m.tx[-1])
setup='12\n20\n13,60\n15,80\n30\n70\n40,50\n50\n60\n'
for offset in range(1,24):
    m=fresh();m.send(setup);finish(m,1400);m.send('87\n');m.fail_at=m.transfers+offset;tick(m,750)
    check('fault fails whole expression '+str(offset),m.var('g_pca9685_surprise_state')==3 and any(s.startswith('87 ERROR') for s in m.tx))
    n=m.transfers;finish(m);check('fault no more writes/DONE',m.transfers==n and '87 DONE\r\n' not in m.tx)
m=fresh();m.send(setup);finish(m,1400);p=pose(m);m.send('86\n');check('arbitrary start no jump',pose(m)==p);finish(m);check('arbitrary pose returns home',pose(m)==tuple(map(us,home)))
m=fresh();m.send('86\n');tick(m,2000);m.init();n=m.transfers;finish(m);check('reset cancels surprise',m.transfers==n and pose(m)==tuple(map(us,home)))
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/surprise_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS',len(checks),'compiled ARM surprise checks')
