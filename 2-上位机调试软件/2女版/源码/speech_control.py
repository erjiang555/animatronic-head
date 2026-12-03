"""Protocol2 autonomous speech80 and controlled home81."""
import time
from PySide6.QtCore import QObject,QTimer,Signal
from protocol import SPEECH_HOME,YAWN_HOME,WINK_HOME,PROTOCOL_INFO
CAPABILITY=PROTOCOL_INFO
class SpeechControl(QObject):
    note=Signal(str);progress=Signal(int,int);DURATION_MS=20000
    START_CODE=80;STOP_CODE=81;HOME=SPEECH_HOME;LABEL='模拟说话';RETURN_MS=1200
    RUN_NOTE='模拟说话中 · 嘴巴18°～42°，上下嘴唇加大起伏 · 加快节奏'
    HOME_NOTE='正在平滑闭嘴并恢复上下嘴唇'
    DONE_NOTE='20秒模拟说话完成 · 已闭嘴归位'
    def __init__(self,host):
        super().__init__(host);self.host=host;self.sequence=0
        self.timer=QTimer(self);self.timer.setInterval(50);self.timer.timeout.connect(self.pump);self.cancel()
    def cancel(self):
        self.timer.stop();self.active=False;self.phase='idle';self.stopping=False;self.started=None;self.deadline=0;self.code=self.START_CODE
    def start(self):
        h=self.host;h.require_ready()
        if h.faulted:raise ValueError('通信异常，处理原因后断开重连。')
        if h.busy:raise ValueError('请等待当前动作完成。')
        if not h.simulation and not h.serial.isOpen():raise ValueError('请先连接机器人。')
        h.generation+=1;self.active=h.busy=True;self.stopping=False;self.started=None
        h.invalidated.emit();self.progress.emit(0,self.DURATION_MS);h.busy_changed.emit(True);self.timer.start();self.send_action(True)
    def send_action(self,start):
        self.sequence+=1;self.code=self.START_CODE if start else self.STOP_CODE;self.phase='start_ack' if start else 'stop_ack';self.deadline=time.monotonic()+0.75
        self.note.emit(f'等待{self.LABEL}启动回执' if start else '等待停止归位回执')
        self.host.log.emit('模拟发送' if self.host.simulation else '发送',str(self.code))
        if self.host.simulation:
            seq=self.sequence;generation=self.host.generation;code=self.code
            QTimer.singleShot(15,lambda:self.simulate(f'{code} ACK',generation,seq))
            QTimer.singleShot(self.DURATION_MS+15 if start else self.RETURN_MS+15,lambda:self.simulate(f'{code} DONE',generation,seq))
        elif self.host.serial.write(f'{self.code}\r\n'.encode('ascii'))!=4:self.host._fail(self.LABEL+'指令发送失败。')
    def simulate(self,line,generation,seq):
        if self.active and self.host.simulation and generation==self.host.generation and seq==self.sequence:self.host.receive_line(line)
    def receive(self,line):
        if not self.active or not line.startswith(f'{self.code} '):return
        if line==f'{self.code} BUSY':self.host._fail('控制板正在执行其他动作。');return
        if line==f'{self.code} ACK' and self.phase in ('start_ack','stop_ack'):
            if self.code==self.START_CODE:
                self.phase='running';self.started=time.monotonic();self.deadline=self.started+self.DURATION_MS/1000+2
                self.note.emit(self.RUN_NOTE);self.host.status.emit(f'{self.LABEL}中 · {self.DURATION_MS/1000:g}秒后归位')
                if self.stopping:self.send_action(False)
            else:self.phase='returning';self.deadline=time.monotonic()+self.RETURN_MS/1000+1;self.note.emit(self.HOME_NOTE)
        elif line==f'{self.code} DONE' and self.phase in ('running','returning'):
            stopped=self.stopping;elapsed=0 if self.started is None else min(self.DURATION_MS,int((time.monotonic()-self.started)*1000))
            self.host.targets.emit(self.HOME.copy());self.progress.emit(elapsed if stopped else self.DURATION_MS,self.DURATION_MS)
            text='已停止并归位' if stopped else self.DONE_NOTE
            if self.host.simulation:text='演示：'+text
            self.host._clear();self.note.emit(text);self.host.status.emit(text)
        else:self.host._fail(self.LABEL+'回执顺序或格式不匹配。')
    def stop(self):
        if not self.active or self.stopping:return
        self.stopping=True;self.host.busy_changed.emit(True)
        if self.phase=='running':self.send_action(False)
    def pump(self):
        if not self.active:return
        now=time.monotonic()
        if now>=self.deadline:self.host._fail(self.LABEL+'回执超时，归位尚未确认。');return
        if self.started is not None and not self.stopping:self.progress.emit(min(self.DURATION_MS,int((now-self.started)*1000)),self.DURATION_MS)

class YawnControl(SpeechControl):
    DURATION_MS=14000;START_CODE=84;STOP_CODE=85;HOME=YAWN_HOME;LABEL='打哈欠';RETURN_MS=3000
    RUN_NOTE='打哈欠中 · 眉心上挑35°，张嘴时嘴角上下两次，闭嘴后颤唇、眨眼一次'
    HOME_NOTE='正在平滑闭嘴、睁眼并归位'
    DONE_NOTE='14秒打哈欠完成 · 已闭嘴睁眼归位'

class SurpriseControl(SpeechControl):
    DURATION_MS=6000;START_CODE=86;STOP_CODE=87;HOME=YAWN_HOME;LABEL='惊讶';RETURN_MS=3000
    RUN_NOTE='惊讶中 · 睁眼、挑眉，嘴巴张到75°'
    HOME_NOTE='正在平滑闭嘴并恢复眉眼'
    DONE_NOTE='6秒惊讶完成 · 已归位'

class LaughControl(SpeechControl):
    DURATION_MS=8000;START_CODE=88;STOP_CODE=89;HOME=YAWN_HOME;LABEL='大笑';RETURN_MS=3000
    RUN_NOTE='大笑中 · 提颧骨和嘴角，嘴巴45°～75°开合三次'
    HOME_NOTE='正在平滑闭嘴、睁眼并恢复笑容'
    DONE_NOTE='8秒大笑完成 · 已归位'

class WinkControl(SpeechControl):
    DURATION_MS=3000;START_CODE=17;STOP_CODE=18;HOME=WINK_HOME;LABEL='眨眼示意';RETURN_MS=1500
    RUN_NOTE='眨眼示意中 · 轻提左眉，左眼单眨一次'
    HOME_NOTE='正在睁眼并放松眉毛'
    DONE_NOTE='3秒眨眼示意完成 · 眉眼已归位'
