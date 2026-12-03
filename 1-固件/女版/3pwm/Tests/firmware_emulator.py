"""Run the compiled production binary with modeled UART/I2C/time (no hardware).

Usage: python Tests/verify_firmware.py --deps <directory containing unicorn>
Requires Python unicorn. Uses the installed ARMCC fromelf for symbols.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--deps')
parser.add_argument('--keil-root', default='D:/Program Files/Keil_v5')
args = parser.parse_args()
if args.deps:
    sys.path.insert(0, args.deps)
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_XPSR)

PROJECT = Path(__file__).resolve().parents[1]
image = PROJECT / 'Objects/PCA9685_CH15_Test.bin'
dump = PROJECT / 'Objects/verification-symbols.txt'
subprocess.run([str(Path(args.keil_root)/'ARM/ARMCC/bin/fromelf.exe'), '--text', '-s',
                '--output', str(dump), str(PROJECT/'Objects/PCA9685_CH15_Test.axf')], check=True)
symbols = {m[1]: int(m[2], 16) for m in re.finditer(
    r'^\s*\d+\s+(\S+)\s+0x([0-9a-fA-F]+)\s+(?:Gb|Lc|Wk)\s',
    dump.read_text(encoding='latin-1'), re.M)}
checks = []

def check(name, condition):
    assert condition, name
    checks.append(name)

class Machine:
    def __init__(self):
        self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for address, size in [(0x08000000,0x40000),(0x20000000,0xC000),
                               (0x40000000,0x30000),(0xE000E000,0x2000)]:
            self.u.mem_map(address,size)
        data = image.read_bytes()
        self.u.mem_write(0x08000000,data)
        sp,reset = struct.unpack('<II',data[:8])
        assert 0x20000000 < sp <= 0x2000C000 and reset & 1
        self.u.reg_write(UC_ARM_REG_XPSR,0x01000000)
        self.u.reg_write(UC_ARM_REG_SP,sp)
        self.now = 0
        self.rx = []
        self.tx = []
        self.events = []
        self.extra_events = []
        self.extra_present = True
        self.transfers = 0
        self.fail_at = None
        self.fail_status = 1
        self.fail_forever = False
        self.transaction_ms = 0
        self.uart_status = 0
        self.mock_uart_reader = True
        self.i2c_init_fail = False
        self.regs = bytearray(256)
        self.regs[0] = 0x11
        self.regs[1] = 4
        self.extra_regs = bytearray(self.regs)
        self.booting = True
        self.u.hook_add(UC_HOOK_CODE,self.hook)
        self.u.emu_start(reset,symbols['main'] & ~1,count=500000)
        assert self.u.reg_read(UC_ARM_REG_PC)==(symbols['main'] & ~1)
        self.booting = False

    def word(self, address):
        return int.from_bytes(self.u.mem_read(address,4),'little')

    def var(self,name):
        return self.word(symbols[name])

    def ret(self,value=0):
        self.u.reg_write(UC_ARM_REG_R0,value)
        self.u.reg_write(UC_ARM_REG_PC,self.u.reg_read(UC_ARM_REG_LR))

    def hook(self,uc,address,size,user):
        def at(name):
            return name in symbols and address == (symbols[name]&~1)
        if at('HAL_RCC_GetPCLK1Freq') or at('HAL_RCC_GetPCLK2Freq'):
            self.ret(8000000)
        elif at('HAL_GetTick'):
            self.ret(self.now & 0xFFFFFFFF)
        elif at('HAL_Delay'):
            self.now += uc.reg_read(UC_ARM_REG_R0)
            self.ret()
        elif at('HAL_I2C_Init') and self.i2c_init_fail:
            self.ret(1)
        elif (at('HAL_UART_Receive') or at('SerialCommand_ReadByte')) and self.mock_uart_reader:
            if self.uart_status:
                self.ret(self.uart_status)
            elif self.rx:
                pointer = UC_ARM_REG_R0 if at('SerialCommand_ReadByte') else UC_ARM_REG_R1
                uc.mem_write(uc.reg_read(pointer),bytes([self.rx.pop(0)]))
                self.ret()
            else:
                self.ret(3)
        elif at('HAL_UART_Transmit'):
            ptr = uc.reg_read(UC_ARM_REG_R1)
            length = uc.reg_read(UC_ARM_REG_R2)
            self.tx.append(bytes(uc.mem_read(ptr,length)).decode('ascii'))
            self.ret()
        elif at('HAL_I2C_Mem_Write') or at('HAL_I2C_Mem_Read'):
            write = at('HAL_I2C_Mem_Write')
            dev,reg,regsize = [uc.reg_read(r) for r in (UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
            sp = uc.reg_read(UC_ARM_REG_SP)
            ptr,length,timeout = [self.word(sp+i) for i in (0,4,8)]
            assert dev in (0x80,0x82) and regsize==1 and timeout==10 and length in (1,4)
            self.transfers += 1
            device_regs = self.regs if dev==0x80 else self.extra_regs
            device_events = self.events if dev==0x80 else self.extra_events
            data = bytes(uc.mem_read(ptr,length)) if write else bytes(device_regs[reg:reg+length])
            device_events.append(('write' if write else 'read',reg,list(data),self.now))
            if dev==0x82 and not self.extra_present:
                self.ret(1)
                return
            self.now += self.transaction_ms
            if self.fail_at is not None and (self.transfers==self.fail_at or
                                            (self.fail_forever and self.transfers>=self.fail_at)):
                self.ret(self.fail_status)
                return
            if write:
                if length>1: assert device_regs[0]&0x20
                if reg==0xFE: assert device_regs[0]&0x10
                for i,value in enumerate(data):
                    r=reg+i
                    device_regs[r]=value
                    if 0xFA<=r<=0xFD:
                        for ch in range(16):device_regs[6+4*ch+r-0xFA]=value
            else:
                uc.mem_write(ptr,data)
            self.ret()

    def call(self,name,*args):
        self.u.reg_write(UC_ARM_REG_SP,0x2000BFC0)
        self.u.reg_write(UC_ARM_REG_LR,0x0803FFF1)
        for r,v in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args):
            self.u.reg_write(r,v)
        self.u.emu_start(symbols[name]|1,0x0803FFF0,count=500000)
        assert self.u.reg_read(UC_ARM_REG_PC)==0x0803FFF0, name+' did not return'
        return self.u.reg_read(UC_ARM_REG_R0)

    def init(self):
        assert self.call('SerialCommand_Init')==0
        result = self.call('PCA9685_BoardInit')
        self.startup_event_count = len(self.events)
        return result

    def channel(self,ch):
        return list(self.regs[6+4*ch:10+4*ch])

    def send(self,data):
        data=data.encode() if isinstance(data,str) else bytes(data)
        for b in data:
            self.rx.append(b)
            self.call('SerialCommand_Poll')

    def service(self,ms):
        self.now += ms
        self.call('PCA9685_BoardUpdate')

    def poll_after(self,ms):
        self.now += ms
        self.call('SerialCommand_Poll')
        self.call('PCA9685_BoardUpdate')

    @property
    def state(self):return self.var('g_pca9685_test_state')
    @property
    def pulse(self):return self.var('g_pca9685_ch15_pulse_us')

def idle_channel(ch):
    if ch in (12, 13): return [0,0,102,0]  # 500us at actual prescale121.
    if ch in (14, 15): return [0,0,0,2]    # 2500us at actual prescale121.
    return [0,0,0,16]

def fresh():
    m=Machine()
    assert m.init()==0
    return m
