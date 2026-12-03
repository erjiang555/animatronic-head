"""Qt serial transport and a response-driven action queue."""
from collections import deque
import time,re
from PySide6.QtCore import QObject, Signal, QTimer, QIODevice
from PySide6.QtSerialPort import QSerialPort,QSerialPortInfo
from protocol import ACTIONS, LineBuffer, validate_steps, get_action, PROTOCOL_INFO
from cheek_control import CheekControl, MouthPullControl, MouthLiftControl, BrowControl, InnerBrowControl, OuterBrowControl, JawControl, EyeHorizontalControl, EyeVerticalControl, SmileControl
from speech_control import SpeechControl,YawnControl,SurpriseControl,LaughControl,WinkControl


class RobotController(QObject):
    log = Signal(str, str)
    status = Signal(str)
    busy_changed = Signal(bool)
    targets = Signal(object)
    invalidated = Signal()
    progress = Signal(int, int)
    connection_changed = Signal()
    fault_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.serial = QSerialPort(self)
        self.serial.readyRead.connect(self._read)
        self.serial.errorOccurred.connect(self._serial_error)
        self.simulation = True
        self.queue = deque()
        self.current = None
        self.to_start = deque()
        self.pending = {}
        self.awaiting_accept = None
        self.busy = False
        self.faulted = False
        self.fault_reason = ''
        self.stop_requested = False
        self.total = self.completed = 0
        self.generation = 0
        self.buffer = LineBuffer()
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self._on_timeout)
        self.hold = QTimer(self)
        self.hold.setSingleShot(True)
        self.hold.timeout.connect(self._next)
        self.cheek = CheekControl(self)
        self.mouth_pull = MouthPullControl(self)
        self.mouth_lift = MouthLiftControl(self)
        self.brow = BrowControl(self)
        self.inner_brow = InnerBrowControl(self)
        self.outer_brow = OuterBrowControl(self)
        self.jaw = JawControl(self)
        self.eye_horizontal = EyeHorizontalControl(self)
        self.eye_vertical = EyeVerticalControl(self)
        self.smile = SmileControl(self)
        self.sliders = (self.cheek,self.mouth_pull,self.mouth_lift,self.brow,self.inner_brow,self.outer_brow,self.jaw,self.eye_horizontal,self.eye_vertical,self.smile)
        self.speech = SpeechControl(self)
        self.yawn = YawnControl(self)
        self.surprise = SurpriseControl(self)
        self.laugh = LaughControl(self)
        self.wink = WinkControl(self)
        self.protocol_verified = False
        self.last_query_reply = None
        self.protocol_timer = QTimer(self);self.protocol_timer.setSingleShot(True)
        self.protocol_timer.timeout.connect(lambda:self._fail('控制板未确认统一协议V2，请同步固件。未发送动作。'))

    def connect_port(self, name):
        info=QSerialPortInfo(name)
        identity=f'{info.description()} {info.manufacturer()}'.upper()
        if 'FY6900' in identity or '信号发生器' in identity:
            raise ValueError('所选设备为信号发生器，请选择机器人控制板。')
        self.disconnect_port()
        self.simulation = False
        self.serial.setPortName(name)
        self.serial.setBaudRate(115200)
        self.serial.setDataBits(QSerialPort.DataBits.Data8)
        self.serial.setParity(QSerialPort.Parity.NoParity)
        self.serial.setStopBits(QSerialPort.StopBits.OneStop)
        self.serial.setFlowControl(QSerialPort.FlowControl.NoFlowControl)
        if not self.serial.open(QIODevice.OpenModeFlag.ReadWrite):
            raise ValueError(f'{name} 无法打开：{self.serial.errorString()}。请检查连接，并关闭占用此端口的串口助手或其他调试台。')
        self.serial.setDataTerminalReady(False)
        self.serial.setRequestToSend(False)
        self.status.emit(f'{name} 已打开 · 115200 / 8N1 · 尚未验证控制板回执')
        self.log.emit('连接', f'{name} 已打开，未发送任何动作。')
        self.connection_changed.emit()
        generation=self.generation
        QTimer.singleShot(200,lambda:self.probe_protocol() if self.generation==generation and self.serial.isOpen() else None)

    def disconnect_port(self):
        self.protocol_timer.stop();self.protocol_verified=False
        self._clear()
        self.faulted = False
        self.fault_reason = ''
        if self.serial.isOpen():
            self.serial.close()
        self.buffer = LineBuffer()
        self.invalidated.emit()
        self.status.emit('串口未连接')
        self.connection_changed.emit()
        self.fault_changed.emit(False)

    def set_simulation(self, enabled):
        self.disconnect_port()
        self.simulation = enabled
        self.status.emit('演示模式 · 不发送串口' if enabled else '请选择机器人串口并连接')
        self.connection_changed.emit()

    def probe_protocol(self):
        self.protocol_timer.start(1200)
        self.log.emit('发送','90 查询协议版本')
        if self.serial.write(b'90\r\n')!=4:self._fail('协议查询发送失败。')

    def require_ready(self):
        if not self.simulation and not self.protocol_verified:
            raise ValueError('尚未确认统一协议V2，请连接控制板并等待版本回执。')

    def run(self, steps, loops=1):
        checked = validate_steps(steps)
        self.last_query_reply = None
        if checked != [{'commands':[90],'hold_ms':0}]:self.require_ready()
        if type(loops) is not int or not 1<=loops<=20 or sum(len(s['commands']) for s in checked)*loops>200:
            raise ValueError('最多循环20次，且累计动作数量不能超过200。')
        if self.busy:
            raise ValueError('当前动作还在执行，请等待完成或停止后续动作。')
        if self.faulted:
            raise ValueError(f'后续动作已暂停：{self.fault_reason}\n处理原因后断开重连；软件不会自动重发动作。')
        if not self.simulation and not self.serial.isOpen():
            raise ValueError('请先连接机器人串口，或使用演示模式。')
        self.generation += 1
        self.stop_requested = False
        self.queue = deque(checked * loops)
        self.total, self.completed = len(self.queue), 0
        self.busy = True
        self.busy_changed.emit(True)
        self.progress.emit(0,self.total)
        if not self.simulation:
            self.serial.clear(QSerialPort.Direction.Input)
            self.buffer=LineBuffer()
        self._next()

    def _next(self):
        if not self.busy:
            return
        if not self.queue:
            self._clear()
            if self.stop_requested:
                self.status.emit('后续动作已停止 · 当前动作已完成')
            else:
                self.status.emit(self.last_query_reply or ('演示完成 · 未控制硬件' if self.simulation else '序列完成 · 控制板已回执'))
            return
        self.current = self.queue.popleft()
        self.to_start=deque(self.current['commands'])
        self.pending={};self.awaiting_accept=None
        names='＋'.join(get_action(c).name for c in self.current['commands'])
        self.status.emit(f'{"演示" if self.simulation else "执行"}组 {self.completed+1}/{self.total} · {names}')
        self.log.emit('动作组',f'同组连续启动：{names}')
        self._start_next_action()

    def _start_next_action(self):
        if not self.current or self.awaiting_accept is not None:return
        if not self.to_start:
            self._maybe_finish_group();return
        code=self.to_start.popleft();a=get_action(code)
        if a.wire_code==98:
            self.stop_requested=True;self.queue.clear();self.to_start.clear()
        self.pending[code]={'accepted':False,'deadline':time.monotonic()+a.timeout_ms/1000}
        self.awaiting_accept=code
        self.log.emit('模拟发送' if self.simulation else '发送',f'{a.code}  {a.name}')
        self._arm_timeout()
        if self.simulation:
            generation = self.generation
            if a.start:
                QTimer.singleShot(15,lambda: self._simulate(a.start,generation))
            delay = 233 if a.wire_code == 10 else (1300 if a.wire_code == 42 else (20000 if a.wire_code == 80 else 180))
            QTimer.singleShot(delay,lambda: self._simulate(a.reply,generation))
        else:
            # Wait only for START/target-written acknowledgement between commands.
            # The polling firmware transmits replies synchronously; flooding an
            # entire group could overrun its UART. Never discard other pending DONEs.
            if self.serial.write(a.packet) != len(a.packet):
                self._fail('串口发送失败；未自动重发。')

    def _arm_timeout(self):
        self.timeout.stop()
        if self.pending:
            remaining=min(p['deadline'] for p in self.pending.values())-time.monotonic()
            self.timeout.start(max(1,int(remaining*1000)))

    def _on_timeout(self):
        expired=[str(c) for c,p in self.pending.items() if p['deadline']<=time.monotonic()]
        if expired:
            self._fail('等待动作 '+','.join(expired)+' 回执超时；已停止后续动作，请核对端口和固件。')
        else:self._arm_timeout()

    def _simulate(self, line, generation):
        if self.simulation and self.busy and generation == self.generation:
            self.receive_line(line)

    def _read(self):
        try:
            for line in self.buffer.feed(bytes(self.serial.readAll())):
                self.receive_line(line)
        except ValueError as exc:
            self._fail(str(exc))

    def receive_line(self, line):
        self.log.emit('模拟回执' if self.simulation else '接收',line)
        if re.match(r'^\d{2} ERROR(?: |$)',line):
            self._fail('控制板报告错误，已停止后续动作；请检查硬件。回执：'+line)
            return
        version=re.fullmatch(r'90 INFO PROTOCOL=2 FW=(\d{8})\.(\d+)',line)
        if version and tuple(map(int,version.groups())) >= (20261203,2):
            self.protocol_verified=True;self.protocol_timer.stop()
            self.connection_changed.emit()
            if not self.busy:self.status.emit('已连接 · 统一协议V2已确认')
        elif line.startswith('90 INFO '):
            self._fail('控制板需要2026.12.03.2或更新女版固件（下中嘴唇初始化及归位95°），未发送动作。');return
        if line.startswith('READY '):
            if self.busy:
                self._fail('动作执行期间控制板重新启动，已停止后续动作；请检查供电并断开重连。')
            else:
                self.invalidated.emit();self.protocol_verified=False
                if self.serial.isOpen():self.probe_protocol()
                if not self.faulted:
                    self.status.emit('收到控制板启动信息 · 目标位置未确认 · 待动作回执验证')
            return
        if self.wink.active:
            self.wink.receive(line)
            return
        if self.laugh.active:
            self.laugh.receive(line)
            return
        if self.surprise.active:
            self.surprise.receive(line)
            return
        if self.yawn.active:
            self.yawn.receive(line)
            return
        if self.speech.active:
            self.speech.receive(line)
            return
        for slider in self.sliders:
            if slider.active:
                slider.receive(line)
                return
        if not self.current:
            return
        try:code=int(line.split(' ',1)[0])
        except ValueError:return
        matches=[key for key in self.pending if get_action(key).wire_code==code]
        if len(matches)!=1:return
        code=matches[0];a=get_action(code)
        if a.wire_code in (90,91):self.last_query_reply=line
        if line == f'{a.wire_code:02d} BUSY':
            self._fail(f'控制板忙：{code} {a.name} 未被接受。已停止后续动作；等待设备空闲后断开重连，未自动重试。')
            return
        if line == a.start:
            if not self.pending[code]['accepted']:
                self.pending[code]['accepted']=True
                if self.awaiting_accept==code:self.awaiting_accept=None
                self._start_next_action()
            return
        if a.wire_code==91 and re.fullmatch(r'91 STATUS STATE=(IDLE|BUSY|ERROR) ACTIVE=(?:-|\d{2}(?:,\d{2})*)',line):
            self.status.emit(line)
        elif line != a.reply:
            self.log.emit('回执不匹配',f'指令 {code} {a.name}\n预期：{a.reply}\n实际：{line}')
            self._fail(f'动作 {code} {a.name} 的回执与软件版本不匹配。已停止后续动作；请查看串口日志中的预期/实际值并同步软件与固件，重连不能修复版本差异。')
            return
        # Timed actions require START first. DONE alone may be an old reply.
        if a.start and not self.pending[code]['accepted']:
            self._fail('收到缺少启动回执的完成消息；请核对控制板状态。');return
        self.pending.pop(code)
        if self.awaiting_accept==code:self.awaiting_accept=None
        if a.targets:
            self.targets.emit(dict(a.targets))
        self._arm_timeout()
        self._start_next_action()

    def _maybe_finish_group(self):
        if not self.current or self.pending or self.to_start or self.awaiting_accept is not None:return
        self.timeout.stop()
        if self.stop_requested:
            self._clear();self.status.emit('后续动作已停止 · 已发动作已回执');return
        self.completed += 1
        self.progress.emit(self.completed,self.total)
        hold_ms = self.current['hold_ms']
        self.current = None
        self.hold.start(hold_ms)

    def stop_after_current(self):
        if self.wink.active:
            self.wink.stop()
            return
        if self.laugh.active:
            self.laugh.stop()
            return
        if self.surprise.active:
            self.surprise.stop()
            return
        if self.yawn.active:
            self.yawn.stop()
            return
        if self.speech.active:
            self.speech.stop()
            return
        for slider in self.sliders:
            if slider.active:
                slider.stop()
                return
        if not self.simulation and self.protocol_verified and self.serial.isOpen():
            self.log.emit('发送','98 停止后续动作')
            if self.serial.write(b'98\r\n')!=4:self._fail('停止指令发送失败。');return
        self.stop_requested = True
        self.queue.clear()
        self.to_start.clear()
        if self.pending:
            self.log.emit('停止','已清空所有尚未发送的动作；已发动作继续等待固件完成，不代表舵机断电。')
            self.status.emit('停止后续动作 · 等待已发动作回执')
        else:
            self._clear()
            self.status.emit('后续动作已停止')

    def _fail(self, message):
        self.protocol_timer.stop()
        self.faulted = True
        self.fault_reason = message
        self._clear()
        self.invalidated.emit()
        self.fault_changed.emit(True)
        self.status.emit(message)
        self.log.emit('提示',message)

    def _clear(self):
        self.generation += 1
        for slider in self.sliders:slider.cancel()
        self.speech.cancel()
        self.yawn.cancel()
        self.surprise.cancel()
        self.laugh.cancel()
        self.wink.cancel()
        self.timeout.stop()
        self.hold.stop()
        self.current = None
        self.to_start.clear()
        self.pending.clear()
        self.awaiting_accept=None
        self.queue.clear()
        self.busy = False
        self.busy_changed.emit(False)

    def _serial_error(self, error):
        if error in (QSerialPort.SerialPortError.ResourceError,
                     QSerialPort.SerialPortError.DeviceNotFoundError,
                     QSerialPort.SerialPortError.ReadError,
                     QSerialPort.SerialPortError.WriteError):
            self._fail('串口异常：' + self.serial.errorString())
            self.serial.close()
            self.connection_changed.emit()
