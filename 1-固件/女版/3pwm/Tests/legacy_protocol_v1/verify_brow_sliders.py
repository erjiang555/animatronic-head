"""Actual ARM brow selectors: bounds, selected-channel isolation and trajectories."""
from firmware_emulator import *
from itertools import product

HOME=(2000,833,1389,500)
CONFIG={'B':(33,100,(0,1,2,3)),'I':(34,15,(0,1)),'O':(35,30,(2,3))}
def pose(m):return tuple(m.var('g_pca9685_ch%d_pulse_us'%c) for c in (8,9,10,11))
def degrees(selector,value):
    if selector=='B':
        inner=(150*value+50)//100
        return (1350-inner,300+inner,800-3*value,3*value)
    return (1350-10*value,300+10*value) if selector=='I' else (800-10*value,10*value)
def pulses(selector,value):return tuple(500+(2000*x+900)//1800 for x in degrees(selector,value))
def reply(kind,selector,seq,value):return f'{CONFIG[selector][0]} {kind} {seq} '+ '/'.join(map(str,degrees(selector,value)))+'\r\n'
def tick(m,ms):
    prev=m.var('g_pca9685_brow_slider_state');m.service(ms);m.call('SerialCommand_ReportBrowCompletion',prev)

m=fresh();n=m.transfers;m.send('#\n')
check('query never moves outputs',n==m.transfers and m.tx==['CAP BROW_SLIDERS V1 ALL=0-100 INNER=0-15 OUTER=0-30\r\n'])
for selector,(code,limit,selected) in CONFIG.items():
    for value in range(limit+1):
        m=fresh();m.send('12')  # Non-default inner position; all others must hold.
        before=pose(m);primary=bytes(m.regs);extra=bytes(m.extra_regs);n=m.transfers
        ending='\r\n' if value%2 else '\n';m.send(f'@{selector}123,{value}'+ending)
        check('ACK schedules only '+str((selector,value)),m.tx[-1]==reply('ACK',selector,123,value) and m.transfers==n and pose(m)==before)
        target=list(before)
        for index,pulse in zip(selected,pulses(selector,value)):target[index]=pulse
        previous=before
        for step in range(30):
            tick(m,20);current=pose(m)
            assert all(min(before[i],target[i])<=current[i]<=max(before[i],target[i]) for i in range(4))
            assert all((current[i]-previous[i])*(target[i]-before[i])>=0 for i in range(4))
            assert all(current[i]==before[i] for i in range(4) if i not in selected)
            previous=current
        check('endpoint and one complete '+str((selector,value)),pose(m)==tuple(target) and m.tx[-1]==reply('DONE',selector,123,value)
              and sum(r.startswith(f'{code} DONE') for r in m.tx)==1)
        selected_channels=[8+i for i in selected]
        check('selected channel isolation '+str((selector,value)),bytes(m.extra_regs)==extra and all(m.channel(c)==list(primary[6+4*c:10+4*c]) for c in range(16) if c not in selected_channels))
        n=m.transfers;tick(m,5000);check('hold without repeated writes '+str((selector,value)),m.transfers==n)

for selector,(code,limit,selected) in CONFIG.items():
    for frame in (f'@{selector}1,{limit+1}',f'@{selector}1,-1',f'@{selector}1,1.5',f'@{selector}1,',f'@{selector}65536,1',f'@{selector}1,1111',f'@{selector}1,1x2',f'@{selector}'+('1'*40)):
        m=fresh();n=m.transfers;m.send(frame+'\n');tick(m,2000)
        check('bad frame inert '+frame,m.transfers==n and m.var('g_serial_command_count')==0 and 'ERROR' in m.tx[-1])
        m.send(f'@{selector}2,1\n');tick(m,600);check('clean frame after error '+frame,m.tx[-1]==reply('DONE',selector,2,1))
    m=fresh();m.send(f'@{selector}1,');m.now+=250;m.send('1\n');tick(m,2000)
    check('expired frame does not parse suffix '+selector,pose(m)==HOME and m.var('g_serial_command_count')==0)

for first,second in product(CONFIG,repeat=2):
    m=fresh();m.send(f'@{first}1,{CONFIG[first][1]}\n');tick(m,100);before=pose(m)
    m.send(f'@{second}2,0\n');check('switch no jump '+first+second,pose(m)==before)
    tick(m,600);target=list(before)
    for i,p in zip(CONFIG[second][2],pulses(second,0)):target[i]=p
    check('switch cancels old movement and holds unrelated '+first+second,pose(m)==tuple(target) and m.tx[-1]==reply('DONE',second,2,0) and not any(' DONE 1 ' in r for r in m.tx))

for cmd in ('10','11','12','13','14','17','18'):
    m=fresh();m.send('@B1,100\n');tick(m,100);m.send(cmd);n=m.transfers;before=pose(m);tx=list(m.tx);tick(m,2000)
    check('manual brow overrides slider '+cmd,m.transfers==n and pose(m)==before and m.tx==tx and m.var('g_pca9685_brow_slider_state')==0)
for start in (1000,0xffffff80):
    m=fresh();m.now=start;m.send('@B1,100\n');tick(m,599)
    check('no early overall completion '+str(start),m.var('g_pca9685_brow_slider_state')==1)
    tick(m,1);check('wrap-safe completion '+str(start),pose(m)==(1833,1000,1056,833) and m.tx[-1]==reply('DONE','B',1,100))
m=fresh();m.send('@B1,10\n');tick(m,100);m.send('@B2,10\n');tick(m,50)
check('same target keeps deadline with latest sequence',m.tx[-1]==reply('DONE','B',2,10))
m=fresh();m.send('@B1,100\n');tick(m,100);m.init();n=m.transfers;tick(m,2000)
check('reinit cancels pending targets',m.transfers==n and pose(m)==HOME)
m=fresh();m.send('@B1,100\n');m.send('1\n');m.send('@C2,15\n');m.send('@M3,5\n');m.send('24');tick(m,600)
check('brows coexist with separate facial functions',pose(m)==(1833,1000,1056,833) and m.var('g_pca9685_blink_completed')==1 and m.var('g_pca9685_ch12_pulse_us')==667 and m.var('g_pca9685_pwm22_pulse_us')==556 and m.var('g_pca9685_pwm25_pulse_us')==1167)

for selector,(code,limit,selected) in CONFIG.items():
    for index,status,persistent in product(range(1,len(selected)+1),(1,2,3),(False,True)):
        m=fresh();m.send(f'@{selector}1,{limit}\n');m.fail_at=m.transfers+index;m.fail_status=status;m.fail_forever=persistent;tick(m,100)
        check('partial write fails without DONE '+str((selector,index,status,persistent)),m.state==4 and m.var('g_pca9685_brow_slider_state')==2 and m.tx[-1]==f'{code} ERROR I2C; OUTPUT NOT GUARANTEED\r\n')
        n=m.transfers;m.send(f'@{selector}2,0\n');tick(m,1000);check('fault blocks retry',m.transfers==n)
        m.fail_at=None;m.fail_forever=False;check('reset recovers',m.init()==0 and pose(m)==HOME)

for selector,value in (('B',50),('I',7),('O',15)):
    m=fresh();m.mock_uart_reader=False
    for byte in f'@{selector}9,{value}\n'.encode():
        m.u.mem_write(0x40013800,struct.pack('<I',0x20));m.u.mem_write(0x40013804,struct.pack('<I',byte));m.call('USART1_IRQHandler');m.u.mem_write(0x40013800,bytes(4))
    for _ in range(30):m.call('SerialCommand_Poll')
    tick(m,600);check('actual IRQ buffered brow frame '+selector,m.tx==[reply('ACK',selector,9,value),reply('DONE',selector,9,value)])
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False,'method':'Actual ARM brow slider bounds, interpolation, selected-channel isolation, three-way handoff, legacy overrides, IRQ, partial-write failures and reset.'}
(PROJECT/'Objects/brow_sliders_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'brow-slider firmware checks')
