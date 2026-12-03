"""Actual interrupt handler/ring/parser, no mocked UART receive function."""
from firmware_emulator import *


def inject(m,text,flags=0x20):
    for byte in text:
        m.u.mem_write(0x40013800,struct.pack('<I',flags))
        m.u.mem_write(0x40013804,struct.pack('<I',byte))
        m.call('USART1_IRQHandler')
        # Hardware clears RXNE/error flags on the SR/DR read sequence.
        m.u.mem_write(0x40013800,bytes(4))


def drain(m,count=100):
    for _ in range(count):m.call('SerialCommand_Poll')


m=fresh();m.mock_uart_reader=False
check('RX interrupt enabled',bool(m.word(0x4001380C)&0x20))
inject(m,b'@C1,15\n');before=m.transfers;drain(m)
check('burst buffered without partial legacy actions',m.tx==['30 ACK 1 15/165\r\n'] and m.transfers==before and m.var('g_serial_command_count')==1)
previous=m.var('g_pca9685_cheek_state');m.service(150);m.call('SerialCommand_ReportCheekCompletion',previous)
check('buffered frame completes correct target',m.tx[-1]=='30 DONE 1 15/165\r\n')
for seq in range(2,42):
    inject(m,f'@C{seq},{seq%61}\n'.encode());drain(m)
check('ring wrap handles successive complete frames',m.var('g_serial_command_count')==41 and m.tx[-1]=='30 ACK 41 41/139\r\n')

for faulty in (0x28,0x24,0x22,0x21):
    m=fresh();m.mock_uart_reader=False;inject(m,b'@C1,');drain(m)
    inject(m,b'1',faulty);inject(m,b'5\n');drain(m);m.service(1000)
    check('interrupt error discards incomplete command '+str(faulty),m.var('g_serial_command_count')==0 and m.var('g_pca9685_ch12_pulse_us')==500)
    inject(m,b'?\n');drain(m);inject(m,b'@C2,0\n');drain(m)
    check('query reestablishes protocol after RX error',m.tx[-1]=='30 ACK 2 0/180\r\n')

m=fresh();m.mock_uart_reader=False;n=m.transfers
inject(m,b'@C1,'+b'2'*100+b'\n');drain(m);m.service(1000)
check('ring overflow drops entire burst without suffix actuation',m.transfers==n and m.var('g_serial_command_count')==0 and m.var('g_serial_rx_error_count')==1)
inject(m,b'@C2,15\n');drain(m)
check('clean frame recovers after overflow delimiter',m.tx[-1]=='30 ACK 2 15/165\r\n')
m=fresh();m.mock_uart_reader=False;inject(m,b'15\r\n');drain(m)
check('legacy command remains one action in buffered burst',m.var('g_serial_command_count')==1 and m.tx==['15 BOTH EYES CLOSED CH0-3 62/67/28/35 DEG HOLD\r\n'])
report={'passed':len(checks),'checks':checks,'binary_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'hardware_programmed':False,'method':'Actual ARM USART1 IRQ handler, ring buffer, parser and motion. Memory model supplies RX flags/data; interrupts are invoked explicitly.'}
(PROJECT/'Objects/uart_buffer_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS',len(checks),'UART ring and IRQ checks')
