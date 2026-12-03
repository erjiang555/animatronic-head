"""Check compiled full-brow APIs and all facial timelines against the35deg cap."""
from firmware_emulator import *

def us(a):return 500+(round(a*10)*2000+900)//1800
def pose(m):return m.var('g_pca9685_ch8_pulse_us'),m.var('g_pca9685_ch9_pulse_us')
def bounded(m,label):
    left,right=pose(m)
    check(label,left>=us(100) and right<=us(65))

for mode,maxvalue in ((0,1000),(1,350)):
    m=fresh();n=m.transfers
    check('direct slider overrange rejected',m.call('PCA9685_SetBrowTargetX10',mode,maxvalue+1)!=0 and m.transfers==n)
    check('direct full raise accepted',m.call('PCA9685_SetBrowTargetX10',mode,maxvalue)==0)
    for _ in range(50):m.service(20)
    check('direct full raise exact35deg peak',pose(m)==(us(100),us(65)))

cases=((17,3000),(18,1500),(20,1000),(21,1000),(22,1000),(23,1000),
       (24,1000),(25,1000),(80,20000),(82,1500),(84,14000),(85,3000),
       (86,6000),(87,3000),(88,8000),(89,3000),(99,1500))
for start_at_max in (False,True):
    for command,duration in cases:
        m=fresh()
        if start_at_max:
            m.send('22,35\n')
            for _ in range(50):m.service(20)
        m.send(str(command)+'\n')
        for elapsed in range(0,duration+1,20):
            if elapsed:m.service(20)
            bounded(m,f'cap cmd{command} from_max{start_at_max} at{elapsed}')
for frame in ('22,35.1','22,40','22,180'):
    m=fresh();n=m.transfers;m.send(frame+'\n');m.service(1000)
    check('wire overrange never moves '+frame,m.transfers==n and '22 ERROR' in m.tx[-1])
report={'passed':len(checks),'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),
        'inner_brow_max_degrees':35,'full_targets_degrees':[100,65],
        'tested_commands':[c for c,_ in cases],'tested_from_home_and_full_raise':True}
(PROJECT/'Objects/brow_limit_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'global35deg brow limit checks')
