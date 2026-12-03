"""Compiled14s yawn: ordered lip/jaw/eye cycles, endpoints and cancellation."""
from firmware_emulator import *
channels=(7,17,18,19,25,26,27,1,2,3,4,9,10,11,12,5,6,13,15,21,22,23,24)
home=(7.2,85,95,90,90,175,5,0,44,70,64,135,30,80,0,84,150,0,180,0,0,180,180)
startup=(7.2,85,95,90,95,175,5,0,44,70,64,135,30,80,0,84,150,0,180,0,0,180,180)
lo=(7.2,85,61.7,70,90,135,5,0,44,28,35,100,30,50,0,84,150,0,120,0,0,130,150)
hi=(103,115,95,90,145,175,38,62,67,70,64,135,65,80,30,84,150,60,180,50,30,180,180)
def us(a):return 500+(round(a*10)*2000+900)//1800
def pose(m):return tuple(m.var(f'g_pca9685_ch{ch-1}_pulse_us' if ch<=16 else f'g_pca9685_pwm{ch}_pulse_us') for ch in channels)
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
def finish(m,ms=14200):
    for _ in range(ms//20):tick(m,20)
def extrema(values,kind):
    signs=[]
    for a,b in zip(values,values[1:]):
        s=(b>a)-(b<a)
        if s and (not signs or signs[-1]!=s):signs.append(s)
    return sum((a,b)==((1,-1) if kind=='max' else (-1,1)) for a,b in zip(signs,signs[1:]))
for start in (1000,0xffffff80):
    m=fresh();m.now=start;n=m.transfers;m.send('84\n');samples=[pose(m)]
    check('start ACK without jump',m.tx==['84 ACK\r\n'] and m.transfers==n)
    for ms in range(20,14001,20):
        tick(m,20);p=pose(m);samples.append(p)
        check('all targets inside explicitly allowed travel',all(us(a)<=v<=us(b) for v,a,b in zip(p,lo,hi)))
        check('nose and unused outputs preserved',m.var('g_pca9685_ch13_pulse_us')==500 and m.var('g_pca9685_ch15_pulse_us')==2500)
        if ms<14000:check('no early completion',m.tx==['84 ACK\r\n'])
        if ms<=1000:check('only brows move during first second',p[:11]+p[15:]==tuple(map(us,startup))[:11]+tuple(map(us,startup))[15:])
        if ms==1000:check('brows reach maximum before jaw starts',p[11:15]==tuple(map(us,(100,65,50,30))))
        if ms==1200:check('jaw starts after brow preparation',p[0]>us(7.2))
        if ms<=1300:check('cheeks wait300ms after jaw starts',p[17:19]==tuple(map(us,(0,180))))
        if ms==3300:check('cheek8deg waypoint',p[17:19]==tuple(map(us,(8,172))))
        if 6000<=ms<=7200:check('jaw holds103 throughout brow cheek motion',p[0]==us(103))
        if 6000<=ms<=6300 or 7100<=ms<=7200:check('brows peak before and after single dip',p[11:15]==tuple(map(us,(100,65,50,30))))
        if ms==6300 or ms==7100:check('brow cheek peak endpoints',p[11:15]+p[17:19]==tuple(map(us,(100,65,50,30,60,120))))
        if ms==6700:check('brows zero and cheek20 trough',p[11:15]+p[17:19]==tuple(map(us,(135,30,80,0,20,160))))
        if 1000<=ms<=6000:
            travel=(p[0]-us(7.2))/(us(103)-us(7.2))
            ends=tuple(map(us,(115,61.7,70,145,135,38)))
            if ms>=3000:check('all lips follow opening jaw progressively',all(abs(v-(us(h)+travel*(end-us(h))))<=2 for v,h,end in zip(p[1:7],home[1:7],ends)))
            else:check('lip opening starts from startup95 and approaches the first waypoint',us(95)<=p[4]<=us(145))
        if (1000<=ms<=6000 and not 1600<ms<6000) or 7200<=ms<=10200:
            travel=(p[0]-us(7.2))/(us(103)-us(7.2))
            check('four mouth corners follow jaw travel',all(abs(v-(us(h)+travel*(us(end)-us(h))))<=2 for v,h,end in zip(p[19:23],home[19:23],(12,30,168,150))))
            check('bilateral corners remain mirrored',abs(p[19]+p[21]-3000)<=1 and abs(p[20]+p[22]-3000)<=1)
        if ms in (2600,4600):check('opening corner lift matches72 maximum',p[19:23]==tuple(map(us,(50,20,130,160))))
        if ms in (3600,5600):check('opening corners fully lowered',p[19:23]==tuple(map(us,home[19:23])))
        if 1600<=ms<=6000:check('full corner pulls mirror both sides',abs(p[19]+p[21]-3000)<=1 and abs(p[20]+p[22]-3000)<=1)
        if ms in (6000,7200):check('corners back at both ends of open-mouth pulse',p[19:23]==tuple(map(us,(12,30,168,150))))
        if ms==6600:check('corners release forward while jaw stays open',p[19:23]==tuple(map(us,home[19:23])) and p[0]==us(103))
        if 6000<=ms<=7200:check('open-mouth corner pulse stays mirrored',abs(p[19]+p[21]-3000)<=1 and abs(p[20]+p[22]-3000)<=1)
        if ms>=10200:check('corners home throughout ending pulses and blinks',p[19:23]==tuple(map(us,home[19:23])))
        if ms in (2000,4500):check('lips partially stretched during opening',us(85)<p[1]<us(115) and us(95)<p[4]<us(145))
        if 6000<=ms<=6600:check('lips reach maximum with jaw and hold',p[1:7]==tuple(map(us,(115,61.7,70,145,135,38))))
        if 6600<=ms<=6600:check('both lips exact calibrated max',p[1:7]==tuple(map(us,(115,61.7,70,145,135,38))))
        if 6600<=ms<=7200:check('lower lips held fully down before jaw closes',p[4:7]==tuple(map(us,(145,135,38))))
        if ms==7200:check('upper lips restored but lower lips held at jaw peak',p[1:4]==tuple(map(us,home))[1:4] and p[0]==us(103))
        if ms==10200:check('jaw and lips home but brows still at peak',p[:11]==tuple(map(us,home))[:11] and p[11:15]==tuple(map(us,(100,65,50,30))) and p[15:]==tuple(map(us,home))[15:])
        if 7200<=ms<=10200:check('brows do not return until jaw is closed',p[11:15]==tuple(map(us,(100,65,50,30))))
        if 10200<=ms<=11400:check('jaw/lip pulses preserve eyes and cheeks',p[7:11]+p[15:]==(tuple(map(us,home))[7:11]+tuple(map(us,home))[15:]))
        if ms==11400:check('brows home before final blinks',p[11:15]==tuple(map(us,home))[11:15])
        if ms in (10500,11100):check('jaw held closed during lip flutter',p[:7]==tuple(map(us,(7.2,106,74,76.2,105,160,20))))
        if ms in (10800,11400):check('jaw and lips return together',p[:7]==tuple(map(us,home))[:7])
        if ms>=11400:check('mouth closed through final blinks',p[:7]==tuple(map(us,home))[:7])
        if ms in (11800,12000):check('single blink closed endpoints',p[7:11]==tuple(map(us,(62,67,28,35))))
        if ms>=12500:check('eyes stay open after the only blink',p[7:11]==tuple(map(us,home[7:11])))
    for i,direction in ((1,1),(2,-1),(3,-1),(4,1),(5,-1),(6,1)):
        lip=[p[i] for p in samples[50:331]]
        check('no open-mouth flutter on lip '+str(i),all(direction*(b-a)>=0 for a,b in zip(lip,lip[1:])))
    check('one full stretch, no extra open-mouth oscillations',extrema([p[1] for p in samples[:361]],'max')==1)
    for i,direction in ((4,-1),(5,1),(6,-1)):
        lower=[p[i] for p in samples[360:511]]
        check('lower lip releases monotonically with jaw '+str(i),all(direction*(b-a)>=0 for a,b in zip(lower,lower[1:])))
    check('lower lip still displaced midway through jaw closure',samples[435][4]>us(90) and samples[435][4]<us(145))
    for i,direction in ((19,1),(20,1),(21,-1),(22,-1)):
        opening=[p[i] for p in samples[50:81]]
        closing=[p[i] for p in samples[360:511]]
        check('corner opens monotonically before micro tremor '+str(i),all(direction*(b-a)>=0 for a,b in zip(opening,opening[1:])))
        check('corner releases monotonically '+str(i),all(direction*(b-a)<=0 for a,b in zip(closing,closing[1:])))
    for i,kind in ((11,'max'),(12,'min'),(13,'max'),(14,'min'),(17,'min'),(18,'max')):
        check('exactly one brow cheek oscillation '+str(i),extrema([p[i] for p in samples[315:356]],kind)==1)
    check('exactly two full opening corner lifts',extrema([p[19] for p in samples[80:281]],'max')==2)
    check('two closing lip flutters',extrema([p[1] for p in samples[510:571]],'max')==2)
    check('no jaw motion after closure',all(p[0]==us(7.2) for p in samples[510:]))
    check('exactly one forward-back corner motion while jaw open',extrema([p[20] for p in samples[300:361]],'min')==1)
    check('one final eye blink',extrema([p[7] for p in samples[570:]],'max')==1)
    check('bounded20ms steps',max(abs(a-b) for p,q in zip(samples,samples[1:]) for a,b in zip(p,q))<=52)
    check('14s home and DONE',m.tx[-1]=='84 DONE\r\n' and pose(m)==tuple(map(us,home)))
    n=m.transfers;tick(m,5000);check('idle no extra writes',m.transfers==n)
for elapsed in (0,500,999,1000,1001,1300,2999,3000,3300,1600,1700,1900,2000,2100,2300,2400,2599,2600,3000,3599,3600,4599,4600,5599,5600,5999,6000,6299,6300,6500,6600,6700,6900,7100,7200,10200,10500,10800,11100,11400,11800,13100,13800,13999):
    m=fresh();m.send('84\n');tick(m,elapsed);p=pose(m);m.send('85\n')
    check('stop no initial jump',pose(m)==p and m.tx[-1]=='85 ACK\r\n')
    tick(m,2999);check('stop deadline3s',m.var('g_pca9685_yawn_state')==2);tick(m,1)
    check('stop home only stop DONE',pose(m)==tuple(map(us,home)) and m.tx[-1]=='85 DONE\r\n' and '84 DONE\r\n' not in m.tx)
m=fresh();m.send('84\n');tick(m,6600);m.send('85\n');tick(m,700);m.send('85\n');tick(m,2300);check('repeat stop deadline',m.tx[-1]=='85 DONE\r\n')
for cmd in ('10','11','12','13,85','14','15,149','16','17','18','20','21','22,5','23','24','25','30','31','32','33','40,30','41','42','50','51','60','61','70','71','72','80','81','82','83','84','86','87','88','89','99'):
    m=fresh();m.send('84\n');n=m.transfers;m.send(cmd+'\n');check('exclusive '+cmd,m.tx[-1]==cmd[:2]+' BUSY\r\n' and m.transfers==n)
for cmd in ('10','13,60','15,80','20','30','40,30','70','80','82','86','87','88','89','17','18','99'):
    m=fresh();m.send(cmd+'\n');m.send('84\n');check('reverse busy '+cmd,m.tx[-1]=='84 BUSY\r\n')
for cmd in ('90','91','98'):
    m=fresh();m.send('84\n');m.send(cmd+'\n');finish(m);check('query keeps action '+cmd,m.tx[-1]=='84 DONE\r\n')
for cmd in ('84,1','85,1','40,0','40,7.1','40,103.1'):
    m=fresh();n=m.transfers;m.send(cmd+'\n');finish(m);check('normal limits/invalid params '+cmd,m.transfers==n and 'ERROR' in m.tx[-1])
setup='12\n20\n13,60\n15,80\n30\n70\n40,50\n50\n60\n'
for offset in range(1,24):
    m=fresh();m.send(setup);finish(m,1800);m.send('85\n');m.fail_at=m.transfers+offset;tick(m,750)
    check('fault latched '+str(offset),m.var('g_pca9685_yawn_state')==3 and any(s.startswith('85 ERROR') for s in m.tx))
    n=m.transfers;finish(m);check('fault blocks writes/DONE',m.transfers==n and '85 DONE\r\n' not in m.tx)
for elapsed in (1700,2100,2600,3600,4600,5600,5100,6300,6700,10500,11700):
    m=fresh();m.send('84\n');tick(m,elapsed);m.fail_at=m.transfers+1;tick(m,40)
    check('new stage faults stop action '+str(elapsed),m.var('g_pca9685_yawn_state')==3 and any(s.startswith('84 ERROR') for s in m.tx))
m=fresh();m.send('84\n');tick(m,12500);n=m.transfers;tick(m,1480)
check('final open-eye hold makes no new output writes',m.transfers==n)
m=fresh();m.send(setup);finish(m,1800);p=pose(m);m.send('84\n');check('arbitrary start no jump',pose(m)==p)
for _ in range(50):
    tick(m,20);q=pose(m);check('preserve arbitrary non-brow pose during preparation',q[:11]+q[15:]==p[:11]+p[15:])
prepared=pose(m);tick(m,20)
check('no jump when jaw motion begins after arbitrary pose',max(abs(a-b) for a,b in zip(prepared,pose(m)))<=2)
finish(m);check('arbitrary start home',pose(m)==tuple(map(us,home)))
m=fresh();m.send('84\n');tick(m,6600);m.init();n=m.transfers;finish(m);check('reset cancels timeline',m.transfers==n and pose(m)==tuple(map(us,startup)))
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/yawn_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS',len(checks),'compiled ARM14s yawn checks')
