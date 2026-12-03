"""Production ARM binary for lower-lip24/25 and PWM25..27 startup."""
from firmware_emulator import *
from itertools import product

HOME=(556,2444,556)  # 5/175/5: all three home positions moved down5 degrees.
ACTIVE=(1167,2000,922)
REG_HOME=(bytes([0,0,114,0]),bytes([0,0,245,1]),bytes([0,0,114,0]))
REG_ACTIVE=(bytes([0,0,239,0]),bytes([0,0,154,1]),bytes([0,0,189,0]))
REPLIES={24:'24 LOWER LIP PWM25-27 60/135/38 DEG HOLD\r\n',
         25:'25 LOWER LIP PWM25-27 5/175/5 DEG HOLD\r\n'}
def pulses(m):return tuple(m.var('g_pca9685_pwm%d_pulse_us'%n) for n in (25,26,27))
def registers(m):return tuple(bytes(m.extra_regs[6+4*c:10+4*c]) for c in (8,9,10))
def others(m):return bytes(m.regs),bytes(m.extra_regs[:38])+bytes(m.extra_regs[50:])
def writes(m,n):return [(e[1],bytes(e[2])) for e in m.extra_events[n:] if e[0]=='write']
def settle(m):
 for _ in range(600):m.service(20)

m=fresh()
check('startup lower lip5/175/5 enabled',pulses(m)==HOME and registers(m)==REG_HOME)
n=m.transfers;m.send('25');m.service(60000)
check('home25 from boot no rewrites',m.transfers==n and pulses(m)==HOME and m.tx[-1]==REPLIES[25])
for command,ending,gap,start in product((24,25),('','\n','\r\n',' ','\t'),(0,49),(1000,0xfffffff0)):
 m=fresh();m.send('2\n413171922')
 if command==25:m.send('24')
 before=others(m);n=len(m.extra_events);count=m.var('g_serial_command_count')
 m.now=start;m.send('2');m.now+=gap;tick=m.now;m.send(str(command)[1]+ending)
 target=ACTIVE if command==24 else HOME;regs=REG_ACTIVE if command==24 else REG_HOME
 label=str((command,repr(ending),gap,start))
 check('exact lip targets and CH8/9/10 writes '+label,
       pulses(m)==target and registers(m)==regs and writes(m,n)==list(zip((38,42,46),regs)))
 check('pair parsed once with no prefix cheek/nose motion '+label,
       others(m)==before and m.now==tick and m.var('g_serial_command_count')==count+1
       and m.var('g_serial_last_command')==command and m.tx[-1]==REPLIES[command])
 n=m.transfers;m.send(str(command));m.poll_after(100);m.service(60000)
 check('lip holds repeated command without accumulation '+label,m.transfers==n and pulses(m)==target)

for sequence in product((24,25),repeat=3):
 m=fresh();m.send(''.join(map(str,sequence)))
 check('back-to-back lip commands '+str(sequence),pulses(m)==(ACTIVE if sequence[-1]==24 else HOME)
       and m.var('g_serial_command_count')==3)
for command,gap in product((24,25),(50,51)):
 m=fresh();m.send('2');m.now+=gap;m.send(str(command)[1]);m.poll_after(100)
 check('late suffix is not lip command '+str((command,gap)),pulses(m)==HOME
       and not any(r.startswith(str(command)+' ') for r in m.tx))
for command,kind in product((24,25),('hal','overrun','reset')):
 m=fresh();m.send('2')
 if kind=='hal':m.uart_status=1;m.poll_after(1);m.uart_status=0
 elif kind=='overrun':
  m.u.mem_write(0x40013800,(8).to_bytes(4,'little'));m.poll_after(1);m.u.mem_write(0x40013800,bytes(4))
 else:m.call('SerialCommand_Init')
 m.send(str(command)[1]);m.poll_after(100)
 check('UART prefix cancelled for lip '+str((command,kind)),pulses(m)==HOME
       and not any(r.startswith(str(command)+' ') for r in m.tx))
for data in (b'\x18',b'\x19',b'26',b'27',b'28',b'29',b'2x4',b'2x5'):
 m=fresh();m.send(data);m.poll_after(100)
 check('other inputs do not move lip '+repr(data),pulses(m)==HOME
       and not any(r.startswith(('24 ','25 ')) for r in m.tx))

for command,elapsed in product((24,25),(0,2000,4500,6500)):
 m=fresh()
 if command==25:m.send('24')
 m.send('21')
 for _ in range(elapsed//20):m.service(20)
 state=m.var('g_pca9685_extra_state');last=m.var('g_pca9685_pwm17_pulse_us')
 m.send(str(command))
 check('lip leaves active PWM17 sweep intact '+str((command,elapsed)),
       m.var('g_pca9685_extra_state')==state and m.var('g_pca9685_pwm17_pulse_us')==last)
 settle(m)
 check('sweep completes beside lip '+str((command,elapsed)),m.var('g_pca9685_extra_completed')==1
       and pulses(m)==(ACTIVE if command==24 else HOME))

for command in (24,25):
 m=fresh()
 if command==25:m.send('24')
 m.send('81\n');m.service(210);m.send(str(command));m.service(23)
 check('lip preserves blink timing '+str(command),m.var('g_pca9685_blink_completed')==1)
 settle(m);m.send('19202223171813142\n45')
 check('other facial commands preserve lip target '+str(command),
       pulses(m)==(ACTIVE if command==24 else HOME) and m.var('g_pca9685_mouth_completed')==1)

for command,index,error,persistent in product((24,25),range(3),(1,2,3),(False,True)):
 m=fresh();m.send('1922')
 if command==25:m.send('24')
 before=pulses(m);primary=bytes(m.regs);n=len(m.extra_events)
 target=ACTIVE if command==24 else HOME;regs=REG_ACTIVE if command==24 else REG_HOME
 m.fail_at=m.transfers+index+1;m.fail_status=error;m.fail_forever=persistent;m.send(str(command))
 expected=target[:index]+before[index:] if persistent else (0,0,0)
 label=str((command,index,error,persistent))
 check('lip write failure stops and latches '+label,
       pulses(m)==expected and m.var('g_pca9685_extra_state')==5
       and m.tx[-1]==str(command)+' ERROR ADDR=0x41; RESET AFTER CHECK\r\n'
       and writes(m,n)==list(zip((38,42,46)[:index+1],regs[:index+1]))+[(253,bytes([16]))])
 check('lip fault preserves primary and truthful shutdown '+label,
       bytes(m.regs)==primary and m.state==0 and m.var('g_pca9685_extra_shutdown_status')==(error if persistent else 0))
 n=m.transfers;m.send('24252223192021');settle(m)
 check('lip fault does not retry '+label,m.transfers==n and pulses(m)==expected)
 m.fail_at=None;m.fail_forever=False
 check('reset recovers lip startup '+label,m.init()==0 and pulses(m)==HOME and registers(m)==REG_HOME)

for command in (24,25):
 m=Machine();m.extra_present=False;m.init();primary=bytes(m.regs);n=m.transfers;m.send(str(command))
 check('missing board blocks lip '+str(command),m.transfers==n and bytes(m.regs)==primary
       and pulses(m)==(0,0,0) and m.tx[-1]==str(command)+' ERROR ADDR=0x41; RESET AFTER CHECK\r\n')
for persistent in (False,True):
 m=fresh();m.send('24');m.fail_at=m.transfers+1;m.fail_forever=persistent;m.send('2\n');n=m.transfers;m.send('2425')
 check('primary fault blocks lip and preserves cache truth '+str(persistent),
       m.state==4 and m.var('g_pca9685_extra_state')==5 and m.transfers==n
       and pulses(m)==(ACTIVE if persistent else (0,0,0)))
m=fresh();m.send('24')
check('explicit reinit restores lower lip',m.init()==0 and pulses(m)==HOME and registers(m)==REG_HOME)
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),
        'hardware_programmed':False,'method':'Production ARM binary with UART/I2C/time emulation:lower lip24/25 startup,framing,exact writes,hold,concurrent actions,faults and reset.'}
(PROJECT/'Objects/lower_lip_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'lower lip24/25 binary checks; no hardware programmed')
