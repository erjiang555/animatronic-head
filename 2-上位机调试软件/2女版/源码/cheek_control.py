"""Unified live commands: one ACK in flight and latest target coalescing."""
import re,time
from PySide6.QtCore import QObject,QTimer,Signal
from protocol import targets_for,number,PROTOCOL_INFO,INNER_BROW_MAX_X10
CAPABILITY=PROTOCOL_INFO
class CheekControl(QObject):
    code=30;limit=60;minimum=0;scale=1;label='颧骨';unit='°'
    confirmed=Signal(int);note=Signal(str)
    MIN_SEND_SECONDS=0.100;ACK_SECONDS=0.750;DONE_SECONDS=2.0
    def __init__(self,host):
        super().__init__(host);self.host=host;self.sequence=0
        self.timer=QTimer(self);self.timer.setInterval(25);self.timer.timeout.connect(self.pump);self.cancel()
    def cancel(self):
        self.timer.stop();self.active=False;self.latest=None;self.request=None;self.stopping=False
        self.last_sent=float('-inf');self.deadline=0;self.previous_values=set()
    def targets(self,value):return targets_for(self.code,value/self.scale)
    def description(self,value):return ' / '.join(f'{ch}路{v:g}°' for ch,v in self.targets(value).items())
    def set_angle(self,value):
        if type(value) is not int or not self.minimum<=value<=self.limit:raise ValueError(f'{self.label}范围为{self.minimum/self.scale:g}～{self.limit/self.scale:g}{self.unit}。')
        h=self.host;h.require_ready()
        if h.faulted:raise ValueError('通信异常，请处理后断开重连。')
        if h.busy and not self.active:raise ValueError('请等待当前动作完成。')
        if self.stopping:raise ValueError('正在等待当前动作完成。')
        if not h.simulation and not h.serial.isOpen():raise ValueError('请先连接机器人。')
        if not self.active:self.active=h.busy=True;h.generation+=1;h.busy_changed.emit(True);self.timer.start()
        self.latest=value;self.note.emit(f'目标：{self.description(value)} · 等待确认');self.pump()
    def write(self,data):
        if self.host.serial.write(data)!=len(data):self.host._fail('指令发送失败，未自动重发。');return False
        return True
    def pump(self):
        if not self.active:return
        now=time.monotonic()
        if self.request and not self.request['done'] and now>=self.deadline:self.host._fail(f'{self.label}回执超时，未自动重发。');return
        if self.request and not self.request['ack']:return
        if self.latest is None:
            if self.request is None or self.request['done']:self.finish()
            return
        if self.request and self.latest==self.request['angle']:
            self.latest=None
            if self.request['done']:self.finish()
            return
        if now-self.last_sent<self.MIN_SEND_SECONDS:return
        angle=self.latest;self.latest=None;retarget=self.request is not None and not self.request['done']
        if self.request:self.previous_values.add(self.request['text'])
        self.sequence+=1;seq=self.sequence;text=number(angle/self.scale)
        self.request={'seq':seq,'angle':angle,'text':text,'ack':False,'done':False,'retarget':retarget}
        self.last_sent=now;self.deadline=now+self.ACK_SECONDS;packet=f'{self.code:02d},{text}\r\n'
        self.host.log.emit('模拟发送' if self.host.simulation else '发送',packet.strip())
        if self.host.simulation:
            generation=self.host.generation
            QTimer.singleShot(15,lambda:self.simulate(f'{self.code} ACK {text}',generation,seq))
            QTimer.singleShot(165,lambda:self.simulate(f'{self.code} DONE {text}',generation,seq))
        else:self.write(packet.encode('ascii'))
    def simulate(self,line,generation,seq):
        if self.active and self.host.simulation and self.host.generation==generation and self.request and self.request['seq']==seq:self.host.receive_line(line)
    def receive(self,line):
        if not self.active or not line.startswith(f'{self.code} '):return
        if line==f'{self.code} BUSY':self.host._fail(f'控制板{self.label}被其他动作占用。');return
        match=re.fullmatch(rf'{self.code} (ACK|DONE) (\d+(?:\.\d)?)',line)
        if not match or not self.request:self.host._fail('滑块回执格式不匹配。');return
        kind,text=match.groups();request=self.request
        if text!=request['text']:
            if kind=='DONE' and text in self.previous_values:return
            self.host._fail('滑块回执参数不匹配。');return
        if kind=='ACK':
            if not request['ack']:request['ack']=True;self.deadline=time.monotonic()+self.DONE_SECONDS
            self.pump();return
        if not request['ack']:
            if request['retarget']:return
            self.host._fail('滑块完成回执缺少接受确认。');return
        request['done']=True
        if self.latest in (None,request['angle']):
            angle=request['angle'];self.host.targets.emit(self.targets(angle));self.confirmed.emit(angle)
            self.note.emit(('演示确认' if self.host.simulation else '控制板已回执')+'：'+self.description(angle))
        self.pump()
    def stop(self):
        self.latest=None;self.stopping=True;self.host.busy_changed.emit(True)
        if not self.host.simulation:self.write(b'98\r\n')
        self.note.emit('已取消待发送目标；等待当前动作完成')
        if self.request is None or self.request['done']:self.finish()
    def finish(self):
        self.host._clear();self.host.status.emit('演示调节完成' if self.host.simulation else f'{self.label}调节完成 · 控制板已回执')
class MouthPullControl(CheekControl):
    code=70;limit=50;label='嘴角后拉'
    def description(self,value):return f'后拉{value}°，联动上提{value*0.4:g}°'
class MouthLiftControl(MouthPullControl):
    code=72;label='嘴角上拉'
    def description(self,value):return f'上拉{value}°，联动后撤{value*0.4:g}°'
class BrowControl(CheekControl):
    code=20;limit=100;label='眉毛整体';unit='%';channels=(9,10,11,12)
    def wire_angles(self,value):return tuple(round(a*10) for a in self.targets(value).values())
class InnerBrowControl(BrowControl):
    code=22;limit=INNER_BROW_MAX_X10;scale=10;label='眉心';unit='°';channels=(9,10)
class OuterBrowControl(BrowControl):
    code=24;limit=300;scale=10;label='眉尾';unit='°';channels=(11,12)
class JawControl(CheekControl):
    DONE_SECONDS=4.0
    code=40;minimum=72;limit=1030;scale=10;label='嘴部开合'
    def description(self,value):return f'嘴部目标{value/10:g}°'

class EyeHorizontalControl(CheekControl):
    code=13;minimum=600;limit=1100;scale=10;label='眼球左右'
    def description(self,value):return f'左右目标{value/10:g}°'
class EyeVerticalControl(CheekControl):
    code=15;minimum=800;limit=1500;scale=10;label='眼球上下'
    def description(self,value):return f'上下目标{value/10:g}°'

class SmileControl(CheekControl):
    code=82;minimum=0;limit=100;scale=1;label='微笑';unit='%'
    def description(self,value):
        targets=self.targets(value)
        return f'强度{value}% · 颧骨{targets[13]:g}° / 嘴角上提{targets[21]:g}° / 后撤{targets[22]:g}°'
