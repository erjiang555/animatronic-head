"""Check both upper lids open5deg farther and all eye actions restore that pose."""
from firmware_emulator import *
def us(a):return 500+(round(a*10)*2000+900)//1800
def pose(m):return tuple(m.var(f'g_pca9685_ch{i}_pulse_us') for i in range(4))
def tick(m,ms):m.service(ms);m.call('SerialCommand_ReportCompletions')
opened=tuple(map(us,(5,44,65,64)));closed=tuple(map(us,(62,67,28,35)))
for start in (1000,0xffffff80):
 m=fresh();m.now=start;check('startup new open pose '+str(start),pose(m)==opened)
 m.send('12\n');check('closed endpoints retained '+str(start),pose(m)==closed)
 m.send('11\n');check('explicit open new pose '+str(start),pose(m)==opened)
 m.send('10\n');check('blink closes four lids '+str(start),pose(m)==closed)
 tick(m,199);check('blink hold199ms '+str(start),pose(m)==closed)
 tick(m,1);check('left restores new open at200ms '+str(start),pose(m)==opened[:2]+closed[2:])
 tick(m,33);check('right restores new open after33ms '+str(start),pose(m)==opened and m.tx[-1]=='10 DONE\r\n')
for code,duration in ((17,3000),(18,1500),(84,10000),(85,3000),(86,6000),(87,3000),(88,8000),(89,3000),(99,6000)):
 m=fresh();m.send('12\n');m.send(str(code)+'\n')
 for _ in range(duration//20):tick(m,20)
 check('action restores new open '+str(code),pose(m)==opened and m.tx[-1]==f'{code} DONE\r\n')
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False}
(PROJECT/'Objects/eyelid_open_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'upper-eyelid open and blink restoration checks')
