from firmware_emulator import *
for start in (1000,0xffffff80):
 m=fresh();m.now=start;m.send('84\n');last=(m.var('g_pca9685_ch12_pulse_us'),m.var('g_pca9685_ch14_pulse_us'));steps=[]
 for ms in range(20,10001,20):
  m.service(20);m.call('SerialCommand_ReportCompletions');p=(m.var('g_pca9685_ch12_pulse_us'),m.var('g_pca9685_ch14_pulse_us'));d=max(abs(a-b) for a,b in zip(last,p));steps.append((d,ms,last,p));last=p
 print(start,sorted(steps,reverse=True)[:8])
