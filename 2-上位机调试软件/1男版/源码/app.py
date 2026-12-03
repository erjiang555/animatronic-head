"""Windows Qt face-expression workbench; starts in hardware-free demo mode."""
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
from PySide6.QtCore import Qt, QSaveFile, QIODevice, QTimer
from PySide6.QtGui import QFont,QIcon
from PySide6.QtWidgets import (
    QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,
    QPushButton,QComboBox,QCheckBox,QGroupBox,QSpinBox,QTableWidget,QTableWidgetItem,
    QHeaderView,QAbstractItemView,QPlainTextEdit,QFileDialog,QMessageBox,QSplitter,
    QProgressBar,QTabWidget,QSlider,QLineEdit,QButtonGroup,
)
from PySide6.QtSerialPort import QSerialPortInfo
from protocol import ACTIONS,CHANNELS,HOME_CODES,APP_VERSION,PROTOCOL_LABEL,validate_group,validate_steps,encode_sequence,decode_sequence,get_action,command_text,COMMAND_CODES
from controller import RobotController
from camera_panel import CameraPanel
from ui_widgets import StableText

ROOT = Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
APP_NAME = '维聚科技机器人面部表情调试台'
APP_ICON = Path(__file__).resolve().parent / 'assets' / 'app-icon.ico'
STYLE = '''
QMainWindow, QWidget#page { background: #f2f5fa; color: #1c2b3d; }
QGroupBox { background: white; border: 1px solid #dce4ef; border-radius: 10px;
 margin-top: 15px; padding: 17px 12px 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 13px; padding: 0 5px; }
QLabel#title { font-size: 25px; font-weight: 700; color: #152a48; }
QLabel#sub { color: #61718a; }
QLabel#status { background: #e4edf9; color: #204c80; padding: 10px; border-radius: 7px; }
QPushButton { background: white; border: 1px solid #cdd8e6; border-radius: 6px; padding: 8px 10px; }
QPushButton:hover { background: #edf4ff; border-color: #5d8ac9; }
QPushButton:pressed { background: #d9e8ff; }
QPushButton:disabled { color: #9aa9ba; background: #f4f6f8; border-color: #e2e8ef; }
QPushButton#action:disabled { color: #1c2b3d; background: white; border-color: #cdd8e6; }
QPushButton#primary { background: #2563b9; color: white; border-color: #2563b9; font-weight: 600; }
QPushButton#primary:hover { background: #1c50a0; }
QPushButton#primary:disabled { color: white; background: #2563b9; border-color: #2563b9; }
QPushButton#stop { color: #ad4234; border-color: #e7b6ae; background: #fff5f3; }
QComboBox,QSpinBox { background: white; border: 1px solid #ccd8e7; border-radius: 5px; padding: 6px; }
QTableWidget,QPlainTextEdit { background: white; border: 1px solid #dce4ef; border-radius: 5px;
 selection-background-color: #d9e9ff; selection-color: #122c4f; gridline-color: #edf0f5; }
QHeaderView::section { background: #edf2f8; color: #465b74; padding: 7px; border: none; }
QProgressBar { border: none; background: #e2e9f2; border-radius: 5px; text-align: center; height: 17px; }
QProgressBar::chunk { background: #76a2df; border-radius: 5px; }
QTabWidget::pane { border: none; }
QTabBar::tab { padding: 9px 16px; background: #e8eef6; border-radius: 4px; margin-right: 4px; }
QTabBar::tab:selected { color: #1c57a0; background: white; font-weight: 600; }
QPushButton#moduleTab { background:#e8eef6; border:1px solid transparent; padding:8px 3px; }
QPushButton#moduleTab:checked { color:#1c57a0; background:white; border-color:#b8cce7; font-weight:600; }
'''


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(APP_ICON)))
        self.resize(1230,840)
        self.controller = RobotController(self)
        self.action_buttons = []
        self.rows = {}
        self.log_lines = []
        self._pending_log=[]
        self.setup_ui()
        self.log_timer=QTimer(self);self.log_timer.setSingleShot(True)
        self.log_timer.setInterval(75);self.log_timer.timeout.connect(self.flush_log)
        self.controller.log.connect(self.append_log)
        self.controller.status.connect(self.status.setText)
        self.controller.busy_changed.connect(self.update_busy)
        self.controller.targets.connect(self.update_targets)
        self.controller.invalidated.connect(self.clear_targets)
        self.controller.progress.connect(self.update_progress)
        self.controller.connection_changed.connect(self.update_connection)
        self.controller.fault_changed.connect(lambda _:self.update_busy(self.controller.busy))
        self.controller.cheek.note.connect(self.cheek_note.setText)
        self.controller.mouth_pull.note.connect(self.mouth_pull_note.setText)
        self.controller.mouth_lift.note.connect(self.mouth_lift_note.setText)
        self.controller.jaw.note.connect(self.jaw_note.setText)
        self.controller.smile.note.connect(self.smile_note.setText)
        for name,widgets in self.eye_widgets.items():
            getattr(self.controller,name).note.connect(widgets['note'].setText)
        self.controller.wink.note.connect(self.wink_note.setText)
        self.controller.wink.progress.connect(self.update_wink_progress)
        self.controller.laugh.note.connect(self.laugh_note.setText)
        self.controller.laugh.progress.connect(self.update_laugh_progress)
        self.controller.surprise.note.connect(self.surprise_note.setText)
        self.controller.surprise.progress.connect(self.update_surprise_progress)
        self.controller.yawn.note.connect(self.yawn_note.setText)
        self.controller.yawn.progress.connect(self.update_yawn_progress)
        self.controller.speech.note.connect(self.speech_note.setText)
        self.controller.speech.progress.connect(self.update_speech_progress)
        for name,widgets in self.brow_widgets.items():
            getattr(self.controller,name).note.connect(widgets['note'].setText)
        self.camera.log.connect(self.append_log)
        self.camera.shutdown_ready.connect(self.close)
        self.refresh_ports()
        self.add_log_intro()
        self.update_connection()
        self.update_busy(False)
        self.load_steps([{'commands':[10,24,70],'hold_ms':150},
                         {'commands':[25,71],'hold_ms':300}])

    def setup_ui(self):
        page=QWidget();page.setObjectName('page');self.setCentralWidget(page)
        layout=QVBoxLayout(page);layout.setContentsMargins(20,16,20,16);layout.setSpacing(12)
        header=QHBoxLayout();titles=QVBoxLayout()
        title=QLabel(APP_NAME);title.setObjectName('title')
        sub=QLabel('动作测试  /  组合编排  /  控制板回执');sub.setObjectName('sub')
        titles.addWidget(title);titles.addWidget(sub);header.addLayout(titles);header.addStretch()
        self.demo=QCheckBox('演示模式（不连接硬件）');self.demo.setChecked(True)
        self.demo.toggled.connect(self.change_mode);header.addWidget(self.demo);layout.addLayout(header)
        connection=QHBoxLayout()
        connection.addWidget(QLabel('机器人串口'))
        self.ports=QComboBox();self.ports.setMinimumWidth(330);connection.addWidget(self.ports,1)
        self.refresh=QPushButton('刷新');self.refresh.clicked.connect(self.refresh_ports);connection.addWidget(self.refresh)
        self.connect_button=QPushButton('连接控制板');self.connect_button.clicked.connect(self.connect_robot)
        connection.addWidget(self.connect_button)
        self.home=QPushButton('面部整体归位');self.home.setObjectName('action');self.home.clicked.connect(self.run_home);connection.addWidget(self.home)
        self.stop=QPushButton('停止后续动作');self.stop.setObjectName('stop')
        self.stop.clicked.connect(self.controller.stop_after_current);connection.addWidget(self.stop)
        layout.addLayout(connection)
        self.status=StableText('演示模式 · 不发送串口',vertical_padding=24);self.status.setObjectName('status')
        layout.addWidget(self.status)
        split=QSplitter(Qt.Orientation.Horizontal);layout.addWidget(split,1)
        left=QWidget();leftlayout=QVBoxLayout(left);leftlayout.setContentsMargins(0,0,8,0)
        self.left_tabs=QTabWidget();leftlayout.addWidget(self.left_tabs,1)
        quick=QGroupBox('单个动作 · 点击即执行');quicklayout=QGridLayout(quick)
        groups=('眼睛','眉毛','颧骨与鼻子','嘴部','嘴角')
        row=0
        for group in groups:
            label=QLabel('嘴角与下嘴唇' if group=='嘴角' else group);label.setObjectName('sub');quicklayout.addWidget(label,row,0,1,3);row+=1
            actions=[a for a in ACTIONS.values() if a.group==group and a.wire_code not in (13,14,15,16)]
            for i,a in enumerate(actions):
                b=QPushButton(f'{a.code:02d}  {a.name}')
                b.setObjectName('action')
                b.setToolTip(self.description(a.code))
                b.clicked.connect(lambda checked=False,code=a.code:self.run_steps([{'command':code,'hold_ms':0}]))
                self.action_buttons.append(b);quicklayout.addWidget(b,row+i//3,i%3)
            row+=(len(actions)+2)//3
        self.left_tabs.addTab(quick,'动作按钮')
        self.setup_cheek_tab()
        self.setup_mouth_pull_tab()
        self.setup_mouth_pull_tab(lift=True)
        self.setup_brow_tab()
        self.setup_jaw_tab()
        self.setup_speech_tab()
        self.setup_eye_tab()
        self.left_tabs.setCurrentWidget(self.micro_tabs)
        note=QLabel('各部位可用滑块实时调节；角度是目标值，非舵机实测位置。\n微表情可停止并归位；其他动作仅停止后续发送。')
        note.setObjectName('sub');note.setWordWrap(True);leftlayout.addWidget(note)
        targetbox=QGroupBox('目标角度对照 · 非舵机实测位置');targetlayout=QVBoxLayout(targetbox)
        self.target_table=QTableWidget(0,4);self.target_table.setHorizontalHeaderLabels(['PWM / 接口','部位','上电定义','已回执目标'])
        self.target_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.target_table.setAlternatingRowColors(True);self.target_table.verticalHeader().hide()
        self.target_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.target_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        for ch,(name,home) in CHANNELS.items():
            i=self.target_table.rowCount();self.target_table.insertRow(i);self.rows[ch]=i
            board='0x40' if ch<=16 else '0x41';local=(ch-1)%16
            for col,text in enumerate((f'{ch} / {board} CH{local}',name,f'{home}°','未确认')):
                self.target_table.setItem(i,col,QTableWidgetItem(text))
        targetlayout.addWidget(self.target_table);self.left_tabs.addTab(targetbox,'目标角度');split.addWidget(left)
        self.setup_protocol_tab()
        self.setup_module_navigation(leftlayout)
        right=QWidget();rightlayout=QVBoxLayout(right);rightlayout.setContentsMargins(8,0,0,0)
        right_split=QSplitter(Qt.Orientation.Vertical);rightlayout.addWidget(right_split,1)
        self.camera=CameraPanel(ROOT);right_split.addWidget(self.camera)
        self.tabs=QTabWidget();right_split.addWidget(self.tabs)
        right_split.setSizes([250,420]);right_split.setChildrenCollapsible(False)
        seq=QWidget();sl=QVBoxLayout(seq);sl.setContentsMargins(0,12,0,0)
        addrow=QHBoxLayout();self.action_combo=QComboBox()
        for a in ACTIONS.values():self.action_combo.addItem(f'{a.code:02d}  {a.name}',a.code)
        addrow.addWidget(self.action_combo,1);self.hold_ms=QSpinBox();self.hold_ms.setRange(0,60000)
        self.hold_ms.setValue(500);self.hold_ms.setSingleStep(100);self.hold_ms.setSuffix(' ms')
        self.hold_ms.setToolTip('本组所有动作回执完成后，再保持多久才启动下一组')
        addrow.addWidget(self.hold_ms);add=QPushButton('新建组');add.clicked.connect(self.add_selected)
        addrow.addWidget(add)
        self.join_group=QPushButton('加入本组');self.join_group.clicked.connect(self.add_to_group);addrow.addWidget(self.join_group)
        sl.addLayout(addrow)
        group_hint=QLabel('每一行是一组：同组连续启动，不等前一动作完成。');group_hint.setObjectName('sub');sl.addWidget(group_hint)
        self.sequence=QTableWidget(0,3);self.sequence.setHorizontalHeaderLabels(['同组指令','组合动作','组后保持(ms)'])
        self.sequence.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sequence.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.sequence.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents)
        self.sequence.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        self.sequence.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.ResizeToContents)
        sl.addWidget(self.sequence,1)
        edit=QHBoxLayout()
        for text,func in [('上移',lambda:self.move_row(-1)),('下移',lambda:self.move_row(1)),
                          ('移除',self.remove_row),('清空',lambda:self.sequence.setRowCount(0)),
                          ('载入',self.import_sequence),('保存',self.export_sequence)]:
            b=QPushButton(text);b.clicked.connect(func);edit.addWidget(b)
        sl.addLayout(edit)
        presets=QHBoxLayout();presets.addWidget(QLabel('组合模板'))
        for text,groups in [('颧骨轻笑',(('30,15',),(31,))),('挑眉＋眨眼',((10,20),(21,))),('嘴角＋颧骨',((70,30),(71,31))),('全部归位',(HOME_CODES,))]:
            b=QPushButton(text);b.clicked.connect(lambda checked=False,gs=groups:self.load_steps([{'commands':list(cs),'hold_ms':700} for cs in gs]))
            presets.addWidget(b)
        sl.addLayout(presets)
        runrow=QHBoxLayout();runrow.addWidget(QLabel('循环'))
        self.loops=QSpinBox();self.loops.setRange(1,20);self.loops.setValue(1);runrow.addWidget(self.loops)
        runrow.addStretch();self.run_button=QPushButton('运行序列');self.run_button.setObjectName('primary')
        self.run_button.clicked.connect(self.run_sequence);runrow.addWidget(self.run_button);sl.addLayout(runrow)
        self.progress=QProgressBar();self.progress.setRange(0,1);self.progress.setValue(0);sl.addWidget(self.progress)
        self.tabs.addTab(seq,'动作编排')
        logpage=QWidget();ll=QVBoxLayout(logpage);ll.setContentsMargins(0,12,0,0)
        self.log_view=QPlainTextEdit();self.log_view.setReadOnly(True);self.log_view.setMaximumBlockCount(2500)
        self.log_view.setFont(QFont('Consolas',10));ll.addWidget(self.log_view)
        export=QPushButton('导出日志');export.clicked.connect(self.export_log);ll.addWidget(export)
        self.tabs.addTab(logpage,'串口日志')
        self.last_log=StableText('等待操作');self.last_log.setObjectName('sub')
        rightlayout.addWidget(self.last_log)
        split.addWidget(right);split.setSizes([650,540])
        teeth=' / '.join(f'{value:g}°' for value in ACTIONS[50].targets.values())
        footer=QLabel(f'软件 {APP_VERSION} · {PROTOCOL_LABEL} · 龇牙 {teeth} · 波特率 115200')
        footer.setObjectName('sub');layout.addWidget(footer)

    def setup_module_navigation(self,layout):
        navigation=QWidget();grid=QGridLayout(navigation);grid.setContentsMargins(0,0,0,0);grid.setSpacing(5)
        self.module_buttons=[];self.module_group=QButtonGroup(self);self.module_group.setExclusive(True)
        columns=(self.left_tabs.count()+1)//2
        for index in range(self.left_tabs.count()):
            button=QPushButton(self.left_tabs.tabText(index));button.setObjectName('moduleTab');button.setCheckable(True)
            button.setAccessibleName('切换到'+self.left_tabs.tabText(index));button.setMinimumWidth(0)
            self.module_group.addButton(button,index);self.module_buttons.append(button)
            grid.addWidget(button,index//columns,index%columns)
        for column in range(columns):grid.setColumnStretch(column,1)
        self.module_group.idClicked.connect(self.left_tabs.setCurrentIndex)
        self.left_tabs.currentChanged.connect(lambda index:self.module_buttons[index].setChecked(True))
        self.module_buttons[self.left_tabs.currentIndex()].setChecked(True)
        self.left_tabs.tabBar().hide();layout.insertWidget(0,navigation)

    def setup_cheek_tab(self):
        box=QGroupBox('左右颧骨联动 · 拖动实时跟随')
        layout=QVBoxLayout(box);layout.setSpacing(18)
        hint=QLabel('从小幅度开始，观察相机中的颧部变化。\n左侧角度随幅度增加，右侧角度镜像减小。')
        hint.setWordWrap(True);layout.addWidget(hint)
        self.cheek_slider=QSlider(Qt.Orientation.Horizontal)
        self.cheek_slider.setObjectName('cheekAmplitudeSlider')
        self.cheek_slider.setAccessibleName('颧骨联动幅度')
        self.cheek_slider.setRange(0,60);self.cheek_slider.setSingleStep(1);self.cheek_slider.setPageStep(5)
        self.cheek_slider.setTickPosition(QSlider.TickPosition.TicksBelow);self.cheek_slider.setTickInterval(10)
        self.cheek_slider.setValue(15);layout.addWidget(self.cheek_slider)
        scale=QHBoxLayout();scale.addWidget(QLabel('0° · 归位'));scale.addStretch();scale.addWidget(QLabel('60° · 最大幅度'));layout.addLayout(scale)
        fields=QGridLayout()
        fields.addWidget(QLabel('左颧骨目标角度（PWM13）'),0,0)
        fields.addWidget(QLabel('右颧骨目标角度（PWM15）'),0,1)
        self.cheek_left=QLineEdit('15°');self.cheek_right=QLineEdit('165°')
        for field,name in ((self.cheek_left,'左颧骨目标角度'),(self.cheek_right,'右颧骨目标角度')):
            field.setReadOnly(True);field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            field.setAccessibleName(name);field.setMinimumHeight(44)
            field.setStyleSheet('font-size:24px; font-weight:600; background:white; border:1px solid #cdd8e6; border-radius:6px;')
        fields.addWidget(self.cheek_left,1,0);fields.addWidget(self.cheek_right,1,1);layout.addLayout(fields)
        self.cheek_note=StableText('尚未发送 · 显示的是目标角度',vertical_padding=16)
        layout.addWidget(self.cheek_note)
        controls=QHBoxLayout()
        self.cheek_send=QPushButton('发送当前角度');self.cheek_send.clicked.connect(lambda:self.request_cheek(self.cheek_slider.value()))
        self.cheek_home=QPushButton('颧骨归位');self.cheek_home.clicked.connect(self.restore_cheek_slider)
        controls.addWidget(self.cheek_send);controls.addWidget(self.cheek_home);layout.addLayout(controls)
        helptext=QLabel('拖动时最多每秒发送10次，只保留最新目标。\n收到控制板完成回执后，目标角度页才更新确认值。')
        helptext.setObjectName('sub');helptext.setWordWrap(True);layout.addWidget(helptext);layout.addStretch()
        self.cheek_slider.valueChanged.connect(self.request_cheek)
        self.left_tabs.addTab(box,'颧骨滑块');self.left_tabs.setCurrentWidget(box)

    def request_cheek(self,angle):
        self.cheek_left.setText(f'{angle}°');self.cheek_right.setText(f'{180-angle}°')
        try:self.controller.cheek.set_angle(angle)
        except ValueError as exc:self.cheek_note.setText(str(exc))

    def restore_cheek_slider(self):
        self.cheek_slider.blockSignals(True);self.cheek_slider.setValue(0);self.cheek_slider.blockSignals(False)
        self.request_cheek(0)

    def update_cheek_controls(self):
        ready=(not self.controller.faulted and (not self.controller.busy or self.controller.cheek.active)
               and (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)) and not self.controller.cheek.stopping)
        self.cheek_slider.setEnabled(ready);self.cheek_send.setEnabled(ready);self.cheek_home.setEnabled(ready)
        for prefix in ('mouth_pull','mouth_lift'):
            control=getattr(self.controller,prefix)
            ready=(not self.controller.faulted and (not self.controller.busy or control.active)
                   and (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)) and not control.stopping)
            for suffix in ('slider','send','home'):getattr(self,f'{prefix}_{suffix}').setEnabled(ready)
        for name,widgets in self.brow_widgets.items():
            control=getattr(self.controller,name)
            ready=(not self.controller.faulted and (not self.controller.busy or control.active)
                   and (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)) and not control.stopping)
            for key in ('slider','send','home'):widgets[key].setEnabled(ready)
        ready=(not self.controller.faulted and (not self.controller.busy or self.controller.jaw.active)
               and (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)) and not self.controller.jaw.stopping)
        self.jaw_slider.setEnabled(ready);self.jaw_send.setEnabled(ready);self.jaw_home.setEnabled(ready)
        speech=self.controller.speech
        self.speech_start.setEnabled(not self.controller.busy and not self.controller.faulted and
                                     (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)))
        self.speech_stop.setEnabled(speech.active and not speech.stopping)
        self.wink_start.setEnabled(self.speech_start.isEnabled())
        self.wink_stop.setEnabled(self.controller.wink.active and not self.controller.wink.stopping)
        self.laugh_start.setEnabled(self.speech_start.isEnabled())
        self.laugh_stop.setEnabled(self.controller.laugh.active and not self.controller.laugh.stopping)
        self.surprise_start.setEnabled(self.speech_start.isEnabled())
        self.surprise_stop.setEnabled(self.controller.surprise.active and not self.controller.surprise.stopping)
        self.yawn_start.setEnabled(self.speech_start.isEnabled())
        self.yawn_stop.setEnabled(self.controller.yawn.active and not self.controller.yawn.stopping)
        smile=self.controller.smile
        smile_ready=(not self.controller.faulted and (not self.controller.busy or smile.active)
                     and (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)) and not smile.stopping)
        for button in (self.smile_slider,self.smile_send,self.smile_home):button.setEnabled(smile_ready)
        for name,widgets in self.eye_widgets.items():
            control=getattr(self.controller,name)
            ready=(not self.controller.faulted and (not self.controller.busy or control.active)
                   and (self.controller.simulation or (self.controller.serial.isOpen() and self.controller.protocol_verified)) and not control.stopping)
            for key in ('slider','send','home'):widgets[key].setEnabled(ready)

    def setup_eye_tab(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,8,0,0);layout.setSpacing(12)
        self.eye_widgets={}
        for name,title,channel,home_code in (('eye_horizontal','眼球左右',5,14),('eye_vertical','眼球上下',6,16)):
            control=getattr(self.controller,name);home_angle=CHANNELS[channel][1];box=QGroupBox(f'{title} · 拖动实时跟随');body=QVBoxLayout(box);body.setSpacing(10)
            hint=QLabel(f'{control.minimum/10:g}°～{control.limit/10:g}°，归位{home_angle}°，每步0.1°。');body.addWidget(hint)
            slider=QSlider(Qt.Orientation.Horizontal);slider.setRange(control.minimum,control.limit);slider.setSingleStep(1);slider.setPageStep(10);slider.setValue(home_angle*10)
            slider.setObjectName(name+'Slider');slider.setAccessibleName(title+'目标角度滑块');body.addWidget(slider)
            scale=QHBoxLayout();scale.addWidget(QLabel(f'{control.minimum/10:g}°'));scale.addStretch();scale.addWidget(QLabel(f'{home_angle}° · 归位'));scale.addStretch();scale.addWidget(QLabel(f'{control.limit/10:g}°'));body.addLayout(scale)
            field=QLineEdit(f'{home_angle}°');field.setReadOnly(True);field.setAlignment(Qt.AlignmentFlag.AlignCenter);field.setAccessibleName(title+'目标角度')
            field.setMinimumHeight(42);field.setStyleSheet('font-size:26px;font-weight:600;background:white;border:1px solid #cdd8e6;border-radius:6px;');body.addWidget(field)
            note=StableText('尚未发送 · 显示目标角度');body.addWidget(note)
            send=QPushButton('发送当前角度');home=QPushButton(f'回中{home_angle}°');send.setAccessibleName('发送'+title+'当前角度');home.setAccessibleName(title+'回中')
            send.clicked.connect(lambda checked=False,n=name:self.request_eye(n,self.eye_widgets[n]['slider'].value()))
            home.clicked.connect(lambda checked=False,n=name:self.restore_eye(n))
            buttons=QHBoxLayout();buttons.addWidget(send);buttons.addWidget(home);body.addLayout(buttons)
            self.eye_widgets[name]={'home_angle':home_angle,'slider':slider,'field':field,'note':note,'send':send,'home':home}
            slider.valueChanged.connect(lambda value,n=name:self.request_eye(n,value));layout.addWidget(box)
        hint=QLabel('左右使用PWM5，上下使用PWM6。拖动每秒最多发送10次，动作平滑跟随。\n上电及归位：左右84°、上下150°；方向以实际装配为准。')
        hint.setWordWrap(True);hint.setObjectName('sub');layout.addWidget(hint);layout.addStretch()
        self.left_tabs.addTab(page,'眼球滑块');self.left_tabs.setCurrentWidget(page)

    def request_eye(self,name,value):
        widgets=self.eye_widgets[name];widgets['field'].setText(f'{value/10:g}°')
        try:getattr(self.controller,name).set_angle(value)
        except ValueError as exc:widgets['note'].setText(str(exc))

    def restore_eye(self,name):
        widgets=self.eye_widgets[name];value=widgets['home_angle']*10
        slider=widgets['slider'];slider.blockSignals(True);slider.setValue(value);slider.blockSignals(False)
        self.request_eye(name,value)

    def setup_speech_tab(self):
        box=QGroupBox('微表情 · 模拟说话');layout=QVBoxLayout(box);layout.setSpacing(18)
        title=QLabel('嘴巴上下开合，上下嘴唇轻微配合');title.setWordWrap(True);layout.addWidget(title)
        details=QLabel('嘴巴：18°～42°\n上嘴唇：约0～10°起伏\n下嘴唇：约0～8°起伏\n节奏：约2.5秒一轮，快慢交替\n持续时间：20秒，包含起止过渡')
        details.setWordWrap(True);layout.addWidget(details)
        self.speech_time=QLabel('待开始 · 20秒');self.speech_time.setStyleSheet('font-size:26px;font-weight:600;')
        layout.addWidget(self.speech_time)
        self.speech_progress=QProgressBar();self.speech_progress.setRange(0,20000);self.speech_progress.setValue(0)
        self.speech_progress.setFormat('0 / 20秒');layout.addWidget(self.speech_progress)
        self.speech_note=StableText('点击开始，模拟说话20秒后自动闭嘴归位',vertical_padding=16);layout.addWidget(self.speech_note)
        row=QHBoxLayout();self.speech_start=QPushButton('开始模拟说话 · 20秒');self.speech_start.setObjectName('primary')
        self.speech_start.clicked.connect(self.start_speech);row.addWidget(self.speech_start)
        self.speech_stop=QPushButton('停止并归位');self.speech_stop.setObjectName('stop')
        self.speech_stop.clicked.connect(self.controller.speech.stop);row.addWidget(self.speech_stop);layout.addLayout(row)
        note=QLabel('开合幅度与节奏交替变化，穿插短暂停顿。\n结束或停止时，嘴巴回到7.2°，上下嘴唇回到原归位角度。')
        note.setObjectName('sub');note.setWordWrap(True);layout.addWidget(note);layout.addStretch()
        self.micro_tabs=QTabWidget();self.micro_tabs.addTab(box,'模拟说话')
        self.setup_smile_tab()
        self.setup_yawn_tab()
        self.setup_surprise_tab()
        self.setup_laugh_tab()
        self.setup_wink_tab()
        self.left_tabs.addTab(self.micro_tabs,'微表情');self.left_tabs.setCurrentWidget(self.micro_tabs)

    def setup_wink_tab(self):
        box=QGroupBox('微表情 · 眨眼示意');layout=QVBoxLayout(box);layout.setSpacing(16)
        title=QLabel('轻提左眉，左眼眨一下，自然放松');title.setWordWrap(True);layout.addWidget(title)
        details=QLabel('0～0.8秒：轻提左眉，准备示意\n0.8～1.8秒：左眼闭合、短暂停留后睁开\n1.8～3秒：眉毛放松，恢复自然表情')
        details.setWordWrap(True);layout.addWidget(details)
        self.wink_time=QLabel('待开始 · 3秒');self.wink_time.setStyleSheet('font-size:26px;font-weight:600;');layout.addWidget(self.wink_time)
        self.wink_progress=QProgressBar();self.wink_progress.setRange(0,3000);self.wink_progress.setValue(0);self.wink_progress.setFormat('0 / 3秒');layout.addWidget(self.wink_progress)
        self.wink_note=StableText('点击开始，3秒后自动归位',vertical_padding=16);layout.addWidget(self.wink_note)
        row=QHBoxLayout();self.wink_start=QPushButton('开始眨眼示意 · 3秒');self.wink_start.setObjectName('primary');self.wink_start.clicked.connect(self.start_wink)
        self.wink_stop=QPushButton('停止眨眼示意并归位');self.wink_stop.setObjectName('stop');self.wink_stop.clicked.connect(self.controller.wink.stop)
        row.addWidget(self.wink_start);row.addWidget(self.wink_stop);layout.addLayout(row)
        hint=QLabel('左眉心轻提4°、左眉尾8°，左眼单眨一次。\n右眼保持睁开，嘴部和眼球保留当前姿态。\n提前停止时约1.5秒恢复眉眼。')
        hint.setWordWrap(True);hint.setObjectName('sub');layout.addWidget(hint);layout.addStretch()
        self.micro_tabs.addTab(box,'眨眼示意');self.micro_tabs.setCurrentWidget(box)

    def start_wink(self):
        try:self.controller.wink.start()
        except ValueError as exc:self.wink_note.setText(str(exc))

    def update_wink_progress(self,elapsed,total):
        self.wink_progress.setRange(0,total);self.wink_progress.setValue(elapsed)
        self.wink_progress.setFormat(f'{elapsed/1000:.1f} / {total/1000:g}秒')
        self.wink_time.setText(f'剩余 {max(0,total-elapsed)/1000:.1f} 秒')

    def setup_laugh_tab(self):
        box=QGroupBox('微表情 · 大笑');layout=QVBoxLayout(box);layout.setSpacing(16)
        title=QLabel('提颧骨、扬嘴角，嘴巴有节奏地开合三次');title.setWordWrap(True);layout.addWidget(title)
        details=QLabel('0～2秒：提颧骨、扬嘴角、轻眯眼（幅度减半），嘴张到45°\n2～6.8秒：嘴巴在45°～75°间开合三次\n6.8～8秒：缓慢闭嘴、睁眼，恢复归位')
        details.setWordWrap(True);layout.addWidget(details)
        self.laugh_time=QLabel('待开始 · 8秒');self.laugh_time.setStyleSheet('font-size:26px;font-weight:600;');layout.addWidget(self.laugh_time)
        self.laugh_progress=QProgressBar();self.laugh_progress.setRange(0,8000);self.laugh_progress.setValue(0);self.laugh_progress.setFormat('0 / 8秒');layout.addWidget(self.laugh_progress)
        self.laugh_note=StableText('点击开始，8秒后自动归位',vertical_padding=16);layout.addWidget(self.laugh_note)
        row=QHBoxLayout();self.laugh_start=QPushButton('开始大笑 · 8秒');self.laugh_start.setObjectName('primary');self.laugh_start.clicked.connect(self.start_laugh)
        self.laugh_stop=QPushButton('停止大笑并归位');self.laugh_stop.setObjectName('stop');self.laugh_stop.clicked.connect(self.controller.laugh.stop)
        row.addWidget(self.laugh_start);row.addWidget(self.laugh_stop);layout.addLayout(row)
        hint=QLabel('颧骨40°，嘴角上提30°并后拉12°；眉心10°、眉尾12°。\n眼球保持左右84°／上下150°，上下嘴唇轻微配合。\n提前停止时约3秒平滑归位。')
        hint.setWordWrap(True);hint.setObjectName('sub');layout.addWidget(hint);layout.addStretch()
        self.micro_tabs.addTab(box,'大笑');self.micro_tabs.setCurrentWidget(box)

    def start_laugh(self):
        try:self.controller.laugh.start()
        except ValueError as exc:self.laugh_note.setText(str(exc))

    def update_laugh_progress(self,elapsed,total):
        self.laugh_progress.setRange(0,total);self.laugh_progress.setValue(elapsed)
        self.laugh_progress.setFormat(f'{elapsed/1000:.1f} / {total/1000:g}秒')
        self.laugh_time.setText(f'剩余 {max(0,total-elapsed)/1000:.1f} 秒')

    def setup_surprise_tab(self):
        box=QGroupBox('微表情 · 惊讶');layout=QVBoxLayout(box);layout.setSpacing(16)
        title=QLabel('睁眼、挑眉，嘴巴张开后短暂停留');title.setWordWrap(True);layout.addWidget(title)
        details=QLabel('0～1秒：眼皮轻微睁大，眉毛上挑，嘴张到20°\n1～2.5秒：嘴继续张到75°\n2.5～4秒：保持惊讶表情\n4～6秒：缓慢闭嘴，眉眼恢复归位')
        details.setWordWrap(True);layout.addWidget(details)
        self.surprise_time=QLabel('待开始 · 6秒');self.surprise_time.setStyleSheet('font-size:26px;font-weight:600;');layout.addWidget(self.surprise_time)
        self.surprise_progress=QProgressBar();self.surprise_progress.setRange(0,6000);self.surprise_progress.setValue(0);self.surprise_progress.setFormat('0 / 6秒');layout.addWidget(self.surprise_progress)
        self.surprise_note=StableText('点击开始，6秒后自动归位',vertical_padding=16);layout.addWidget(self.surprise_note)
        row=QHBoxLayout();self.surprise_start=QPushButton('开始惊讶 · 6秒');self.surprise_start.setObjectName('primary');self.surprise_start.clicked.connect(self.start_surprise)
        self.surprise_stop=QPushButton('停止惊讶并归位');self.surprise_stop.setObjectName('stop');self.surprise_stop.clicked.connect(self.controller.surprise.stop)
        row.addWidget(self.surprise_start);row.addWidget(self.surprise_stop);layout.addLayout(row)
        hint=QLabel('眉心上提15°、眉尾20°；上眼皮保持新睁眼位5°／65°。\n眼球保持左右84°／上下150°，嘴角和颧骨归位。\n提前停止时约3秒平滑归位。')
        hint.setWordWrap(True);hint.setObjectName('sub');layout.addWidget(hint);layout.addStretch()
        self.micro_tabs.addTab(box,'惊讶');self.micro_tabs.setCurrentWidget(box)

    def start_surprise(self):
        try:self.controller.surprise.start()
        except ValueError as exc:self.surprise_note.setText(str(exc))

    def update_surprise_progress(self,elapsed,total):
        self.surprise_progress.setRange(0,total);self.surprise_progress.setValue(elapsed)
        self.surprise_progress.setFormat(f'{elapsed/1000:.1f} / {total/1000:g}秒')
        self.surprise_time.setText(f'剩余 {max(0,total-elapsed)/1000:.1f} 秒')

    def setup_yawn_tab(self):
        box=QGroupBox('微表情 · 打哈欠');layout=QVBoxLayout(box);layout.setSpacing(16)
        title=QLabel('先抬眉，再张嘴拉唇、嘴角后拉，闭嘴后轻动眨眼');title.setWordWrap(True);layout.addWidget(title)
        details=QLabel('0～1秒：先提眉心35°、眉尾30°\n1～6秒：张嘴拉唇，嘴角大幅上下抽动两次\n6～7.2秒：嘴角前后一次，眉毛颧骨上下一次\n7.2～10.2秒：闭嘴，嘴角和下唇慢放\n10.2～11.4秒：眉毛归位，保持闭嘴、嘴唇轻颤两次\n11.4～14秒：眨眼一次，睁眼保持至结束')
        details.setWordWrap(True);layout.addWidget(details)
        self.yawn_time=QLabel('待开始 · 14秒');self.yawn_time.setStyleSheet('font-size:26px;font-weight:600;');layout.addWidget(self.yawn_time)
        self.yawn_progress=QProgressBar();self.yawn_progress.setRange(0,14000);self.yawn_progress.setValue(0);self.yawn_progress.setFormat('0 / 14秒');layout.addWidget(self.yawn_progress)
        self.yawn_note=StableText('点击开始，14秒后自动闭嘴睁眼归位',vertical_padding=16);layout.addWidget(self.yawn_note)
        row=QHBoxLayout();self.yawn_start=QPushButton('开始打哈欠 · 14秒');self.yawn_start.setObjectName('primary');self.yawn_start.clicked.connect(self.start_yawn)
        self.yawn_stop=QPushButton('停止哈欠并归位');self.yawn_stop.setObjectName('stop');self.yawn_stop.clicked.connect(self.controller.yawn.stop)
        row.addWidget(self.yawn_start);row.addWidget(self.yawn_stop);layout.addLayout(row)
        hint=QLabel('张嘴最大时：眉心35°→0°→35°、眉尾30°→0°→30°。\n颧骨60°→20°→60°。\n张嘴途中嘴角上提50°、联动后撤20°，上下两次。\n仅闭嘴后颤唇：上唇21°、下唇15°。\n结束嘴回7.2°，眼球保持84°／150°。\n提前停止时约3秒平滑归位。')
        hint.setWordWrap(True);hint.setObjectName('sub');layout.addWidget(hint);layout.addStretch()
        self.micro_tabs.addTab(box,'打哈欠');self.micro_tabs.setCurrentWidget(box)

    def start_yawn(self):
        try:self.controller.yawn.start()
        except ValueError as exc:self.yawn_note.setText(str(exc))

    def update_yawn_progress(self,elapsed,total):
        self.yawn_progress.setRange(0,total);self.yawn_progress.setValue(elapsed)
        self.yawn_progress.setFormat(f'{elapsed/1000:.1f} / {total/1000:g}秒')
        self.yawn_time.setText(f'剩余 {max(0,total-elapsed)/1000:.1f} 秒')

    def setup_smile_tab(self):
        box=QGroupBox('微表情 · 微笑');layout=QVBoxLayout(box);layout.setSpacing(16)
        hint=QLabel('颧骨与嘴角同步上提，约0.8秒平滑到位后保持。\n拖动强度可实时调整，点击归位恢复这两个部位。')
        hint.setWordWrap(True);layout.addWidget(hint)
        self.smile_amount=QLabel('微笑强度 100%');self.smile_amount.setStyleSheet('font-size:26px;font-weight:600;');layout.addWidget(self.smile_amount)
        self.smile_slider=QSlider(Qt.Orientation.Horizontal);self.smile_slider.setObjectName('smileIntensitySlider')
        self.smile_slider.setAccessibleName('微笑强度');self.smile_slider.setRange(0,100);self.smile_slider.setValue(100)
        self.smile_slider.setTickPosition(QSlider.TickPosition.TicksBelow);self.smile_slider.setTickInterval(20);layout.addWidget(self.smile_slider)
        scale=QHBoxLayout();scale.addWidget(QLabel('0% · 归位'));scale.addStretch();scale.addWidget(QLabel('100% · 当前标定幅度'));layout.addLayout(scale)
        grid=QGridLayout();self.smile_fields={}
        for col,(name,channel) in enumerate((('颧骨上提',13),('嘴角上提',21),('嘴角后撤',22))):
            grid.addWidget(QLabel(name),0,col)
            field=QLineEdit();field.setReadOnly(True);field.setAccessibleName('微笑'+name+'目标幅度')
            field.setAlignment(Qt.AlignmentFlag.AlignCenter);field.setMinimumHeight(44)
            field.setStyleSheet('font-size:24px;font-weight:600;');grid.addWidget(field,1,col);self.smile_fields[channel]=field
        layout.addLayout(grid);self.update_smile_fields(100)
        self.smile_note=StableText('尚未发送 · 点击微笑或调整强度',vertical_padding=16);layout.addWidget(self.smile_note)
        row=QHBoxLayout();self.smile_send=QPushButton('微笑（保持）');self.smile_send.setObjectName('primary')
        self.smile_send.clicked.connect(lambda:self.request_smile(self.smile_slider.value()))
        self.smile_home=QPushButton('微笑归位');self.smile_home.clicked.connect(self.restore_smile)
        row.addWidget(self.smile_send);row.addWidget(self.smile_home);layout.addLayout(row)
        text=QLabel('两侧镜像联动；显示的是目标幅度。\n当前100%：颧骨20°、嘴角上提30°、后撤12°。\n面皮变化请结合右侧相机预览观察。')
        text.setWordWrap(True);text.setObjectName('sub');layout.addWidget(text);layout.addStretch()
        self.smile_slider.valueChanged.connect(self.request_smile)
        self.micro_tabs.addTab(box,'微笑');self.micro_tabs.setCurrentWidget(box)

    def update_smile_fields(self,value):
        self.smile_amount.setText(f'微笑强度 {value}%')
        targets=self.controller.smile.targets(value)
        for channel,field in self.smile_fields.items():field.setText(f'{targets[channel]:g}°')

    def request_smile(self,value):
        self.update_smile_fields(value)
        try:self.controller.smile.set_angle(value)
        except ValueError as exc:self.smile_note.setText(str(exc))

    def restore_smile(self):
        self.smile_slider.blockSignals(True);self.smile_slider.setValue(0);self.smile_slider.blockSignals(False)
        self.request_smile(0)

    def start_speech(self):
        try:self.controller.speech.start()
        except ValueError as exc:self.speech_note.setText(str(exc))

    def update_speech_progress(self,elapsed,total):
        self.speech_progress.setRange(0,total);self.speech_progress.setValue(elapsed)
        self.speech_progress.setFormat(f'{elapsed/1000:.1f} / {total/1000:g}秒')
        self.speech_time.setText(f'剩余 {max(0,total-elapsed)/1000:.1f} 秒')

    def setup_jaw_tab(self):
        box=QGroupBox('嘴部开合 · 拖动实时跟随');layout=QVBoxLayout(box);layout.setSpacing(18)
        hint=QLabel('拖动调节嘴部开合，闭嘴7.2°，最大张嘴103°。\n每次可微调0.1°，动作平滑跟随。')
        hint.setWordWrap(True);layout.addWidget(hint)
        self.jaw_slider=QSlider(Qt.Orientation.Horizontal);self.jaw_slider.setObjectName('jawOpeningSlider')
        self.jaw_slider.setAccessibleName('嘴部开合角度');self.jaw_slider.setRange(72,1030)
        self.jaw_slider.setSingleStep(1);self.jaw_slider.setPageStep(10);self.jaw_slider.setValue(72)
        self.jaw_slider.setTickPosition(QSlider.TickPosition.TicksBelow);self.jaw_slider.setTickInterval(30);layout.addWidget(self.jaw_slider)
        scale=QHBoxLayout();scale.addWidget(QLabel('7.2° · 闭嘴'));scale.addStretch();scale.addWidget(QLabel('103° · 最大张嘴'));layout.addLayout(scale)
        layout.addWidget(QLabel('嘴部目标角度 · PWM7'))
        self.jaw_angle=QLineEdit('7.2°');self.jaw_angle.setReadOnly(True);self.jaw_angle.setAccessibleName('嘴部目标角度')
        self.jaw_angle.setAlignment(Qt.AlignmentFlag.AlignCenter);self.jaw_angle.setMinimumHeight(52)
        self.jaw_angle.setStyleSheet('font-size:28px; font-weight:600; background:white; border:1px solid #cdd8e6; border-radius:6px;');layout.addWidget(self.jaw_angle)
        self.jaw_note=StableText('尚未发送 · 显示的是目标角度',vertical_padding=16);layout.addWidget(self.jaw_note)
        row=QHBoxLayout();self.jaw_send=QPushButton('发送当前角度');self.jaw_send.clicked.connect(lambda:self.request_jaw(self.jaw_slider.value()))
        self.jaw_home=QPushButton('闭嘴归位');self.jaw_home.clicked.connect(self.restore_jaw);row.addWidget(self.jaw_send);row.addWidget(self.jaw_home);layout.addLayout(row)
        text=QLabel('拖动时最多每秒发送10次，只保留最新角度。\n收到完成回执后更新确认状态；动作期间可继续拖动调整目标。')
        text.setWordWrap(True);text.setObjectName('sub');layout.addWidget(text);layout.addStretch()
        self.jaw_slider.valueChanged.connect(self.request_jaw)
        self.left_tabs.addTab(box,'嘴部开合');self.left_tabs.setCurrentWidget(box)

    def request_jaw(self,value):
        self.jaw_angle.setText(f'{value/10:g}°')
        try:self.controller.jaw.set_angle(value)
        except ValueError as exc:self.jaw_note.setText(str(exc))

    def restore_jaw(self):
        self.jaw_slider.blockSignals(True);self.jaw_slider.setValue(72);self.jaw_slider.blockSignals(False)
        self.request_jaw(72)

    def setup_brow_tab(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,8,0,0);layout.setSpacing(8)
        self.brow_widgets={}
        names={9:'左眉心',10:'右眉心',11:'右眉尾',12:'左眉尾'}
        for name,title in (('brow','眉毛整体'),('inner_brow','眉心'),('outer_brow','眉尾')):
            control=getattr(self.controller,name)
            box=QGroupBox(f'{title} · 0～{control.limit/control.scale:g}{control.unit}');body=QVBoxLayout(box);body.setSpacing(6);body.setContentsMargins(10,18,10,8)
            slider=QSlider(Qt.Orientation.Horizontal);slider.setObjectName(f'{name}Slider');slider.setAccessibleName(f'{title}幅度')
            slider.setRange(0,control.limit);slider.setSingleStep(1);slider.setPageStep(5)
            value=QLabel(f'0{control.unit}');value.setMinimumWidth(42)
            row=QHBoxLayout();row.addWidget(slider,1);row.addWidget(value);body.addLayout(row)
            fields={};row=QHBoxLayout()
            for channel,angle in control.targets(0).items():
                column=QVBoxLayout();column.setSpacing(2)
                label=QLabel(f'{names[channel]} · {channel}路');column.addWidget(label)
                field=QLineEdit(f'{angle:g}°');field.setReadOnly(True);field.setAlignment(Qt.AlignmentFlag.AlignCenter)
                field.setAccessibleName(f'{title}{names[channel]}目标角度');field.setMinimumHeight(30)
                field.setStyleSheet('font-size:18px; font-weight:600; background:white; border:1px solid #cdd8e6; border-radius:5px;')
                fields[channel]=field;column.addWidget(field);row.addLayout(column,1)
            body.addLayout(row)
            note=StableText('尚未发送 · 目标角度');note.setObjectName('sub')
            send=QPushButton('发送');send.setAccessibleName(f'发送{title}当前幅度');home=QPushButton(f'{title}归位')
            send.setStyleSheet('padding:4px 8px;');home.setStyleSheet('padding:4px 8px;')
            buttons=QHBoxLayout();buttons.addWidget(note,1);buttons.addWidget(send);buttons.addWidget(home);body.addLayout(buttons)
            self.brow_widgets[name]={'slider':slider,'fields':fields,'value':value,'note':note,'send':send,'home':home}
            slider.valueChanged.connect(lambda amount,n=name:self.request_brow(n,amount))
            send.clicked.connect(lambda checked=False,n=name:self.request_brow(n,self.brow_widgets[n]['slider'].value()))
            home.clicked.connect(lambda checked=False,n=name:self.restore_brow(n))
            layout.addWidget(box)
        hint=QLabel('整体100%对应眉心35°、眉尾30°。单独调眉心或眉尾时，另一部分保持。')
        hint.setObjectName('sub');hint.setWordWrap(True);layout.addWidget(hint)
        self.left_tabs.addTab(page,'眉毛调节');self.left_tabs.setCurrentWidget(page)

    def request_brow(self,name,value):
        control=getattr(self.controller,name);widgets=self.brow_widgets[name]
        widgets['value'].setText(f'{value/control.scale:g}{control.unit}')
        for channel,angle in control.targets(value).items():widgets['fields'][channel].setText(f'{angle:g}°')
        try:control.set_angle(value)
        except ValueError as exc:widgets['note'].setText(str(exc))

    def restore_brow(self,name):
        slider=self.brow_widgets[name]['slider'];slider.blockSignals(True);slider.setValue(0);slider.blockSignals(False)
        self.request_brow(name,0)

    def setup_mouth_pull_tab(self,lift=False):
        prefix='mouth_lift' if lift else 'mouth_pull'
        primary,secondary=('上拉','后撤') if lift else ('后拉','上提')
        label=f'嘴角{primary}'
        box=QGroupBox(f'{label} · 一个动作，四路联动')
        layout=QVBoxLayout(box);layout.setSpacing(16)
        hint=QLabel(f'拖动一个滑块，同时{primary}并{secondary}。\n{primary}0～50°，{secondary}按比例从0～20°变化，两侧镜像执行。')
        hint.setWordWrap(True);layout.addWidget(hint)
        slider=QSlider(Qt.Orientation.Horizontal)
        slider.setObjectName('mouthLiftSlider' if lift else 'mouthPullSlider');slider.setAccessibleName(f'{label}幅度')
        slider.setRange(0,50);slider.setSingleStep(1);slider.setPageStep(5)
        slider.setTickPosition(QSlider.TickPosition.TicksBelow);slider.setTickInterval(10)
        layout.addWidget(slider)
        scale=QHBoxLayout();scale.addWidget(QLabel('0° · 归位'));scale.addStretch();scale.addWidget(QLabel(f'50° · {primary}最大幅度'));layout.addLayout(scale)
        amount=QLabel(f'{primary} 0°  ·  联动{secondary} 0°');amount.setStyleSheet('font-size:18px; font-weight:600;');layout.addWidget(amount)
        grid=QGridLayout();fields={}
        for i,(channel,name,angle) in enumerate(((21,'上提① · PWM21',0),(22,'后拉① · PWM22',0),(23,'上提② · PWM23',180),(24,'后拉② · PWM24',180))):
            row,col=divmod(i,2);grid.addWidget(QLabel(name),row*2,col)
            field=QLineEdit(f'{angle}°');field.setReadOnly(True);field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            field.setAccessibleName(f'{label}PWM{channel}目标角度');field.setMinimumHeight(42)
            field.setStyleSheet('font-size:22px; font-weight:600; background:white; border:1px solid #cdd8e6; border-radius:6px;')
            fields[channel]=field;grid.addWidget(field,row*2+1,col)
        layout.addLayout(grid)
        note=StableText('尚未发送 · 四个角度是同一动作的目标值',vertical_padding=16);layout.addWidget(note)
        buttons=QHBoxLayout();send=QPushButton(f'发送当前{primary}幅度');send.clicked.connect(lambda:self.request_mouth_pull(slider.value(),lift))
        home=QPushButton('嘴角归位');home.clicked.connect(lambda:self.restore_mouth_pull(lift))
        buttons.addWidget(send);buttons.addWidget(home);layout.addLayout(buttons)
        helptext=QLabel(f'示例：{primary}25°时，{secondary}10°。拖动实时跟随，每秒最多10次。\n四路共享运动进度；收到最新完成回执后更新确认状态。')
        helptext.setWordWrap(True);helptext.setObjectName('sub');layout.addWidget(helptext);layout.addStretch()
        for suffix,value in (('slider',slider),('amount',amount),('fields',fields),('note',note),('send',send),('home',home)):
            setattr(self,f'{prefix}_{suffix}',value)
        slider.valueChanged.connect(lambda angle:self.request_mouth_pull(angle,lift))
        self.left_tabs.addTab(box,label);self.left_tabs.setCurrentWidget(box)

    def request_mouth_pull(self,angle,lift=False):
        prefix='mouth_lift' if lift else 'mouth_pull'
        control=getattr(self.controller,prefix)
        primary,secondary=('上拉','后撤') if lift else ('后拉','上提')
        getattr(self,f'{prefix}_amount').setText(f'{primary} {angle}°  ·  联动{secondary} {angle*4/10:g}°')
        for ch,value in control.targets(angle).items():getattr(self,f'{prefix}_fields')[ch].setText(f'{value:g}°')
        try:control.set_angle(angle)
        except ValueError as exc:getattr(self,f'{prefix}_note').setText(str(exc))

    def restore_mouth_pull(self,lift=False):
        slider=self.mouth_lift_slider if lift else self.mouth_pull_slider
        slider.blockSignals(True);slider.setValue(0);slider.blockSignals(False)
        self.request_mouth_pull(0,lift)

    @staticmethod
    def description(code):
        a=get_action(code)
        if a.targets:return ' · '.join(f'{ch}路 {angle}°' for ch,angle in a.targets.items())
        return '双眼眨一次，完成后恢复原目标'

    def add_log_intro(self):
        self.append_log('就绪',f'软件 {APP_VERSION}，动作表 {PROTOCOL_LABEL}，共{len(ACTIONS)}个表情动作。默认演示模式，不打开串口。')
        self.append_log('说明','角度列仅在收到匹配回执后更新；演示回执会单独标记。')

    def append_log(self, kind, text):
        stamp=datetime.now(timezone(timedelta(hours=8))).strftime('%H:%M:%S.%f')[:-3]
        line=f'{stamp} [{kind}] {text}'
        self.log_lines.append(line);self.log_lines=self.log_lines[-5000:]
        self._pending_log.append(line);self._pending_log=self._pending_log[-5000:]
        if not self.log_timer.isActive():self.log_timer.start()

    def flush_log(self):
        self.log_timer.stop()
        if not self._pending_log:return
        lines,self._pending_log=self._pending_log,[]
        scroll=self.log_view.verticalScrollBar()
        at_end=scroll.value()>=scroll.maximum();position=scroll.value()
        self.log_view.appendPlainText('\n'.join(lines))
        scroll.setValue(scroll.maximum() if at_end else position)
        self.last_log.setText(lines[-1])

    def refresh_ports(self):
        selected=self.ports.currentData();self.ports.clear()
        self.ports.addItem('请选择机器人控制板端口',None)
        for info in QSerialPortInfo.availablePorts():
            name=info.portName();label=f'{name} · {info.description() or "串口设备"}'
            if 'FY6900' in f'{info.description()} {info.manufacturer()}'.upper() or '信号发生器' in info.description():label+='（信号发生器，请勿选）'
            self.ports.addItem(label,name)
        if selected:
            i=self.ports.findData(selected)
            if i>=0:self.ports.setCurrentIndex(i)

    def change_mode(self, enabled):
        self.controller.set_simulation(enabled)

    def update_connection(self):
        connected=self.controller.serial.isOpen()
        self.connect_button.setText('断开连接' if connected else '连接控制板')
        self.connect_button.setEnabled(not self.demo.isChecked())
        self.ports.setEnabled(not self.demo.isChecked() and not connected)
        self.refresh.setEnabled(not connected)
        self.update_cheek_controls()
        self.update_busy(self.controller.busy)

    def connect_robot(self):
        if self.controller.serial.isOpen():
            self.controller.disconnect_port();return
        name=self.ports.currentData()
        if not name:self.notify('请先选择机器人控制板的串口。');return
        try:self.controller.connect_port(name)
        except ValueError as exc:self.notify(str(exc))

    def update_busy(self,busy):
        ready=not busy and not self.controller.faulted and (self.controller.simulation or self.controller.protocol_verified)
        for b in self.action_buttons:b.setEnabled(ready)
        self.home.setEnabled(ready);self.run_button.setEnabled(ready);self.demo.setEnabled(not busy)
        self.stop.setEnabled(busy)
        self.stop.setText('停止并归位' if (self.controller.speech.active or self.controller.yawn.active or self.controller.surprise.active or self.controller.laugh.active or self.controller.wink.active) else '停止后续动作')
        self.update_cheek_controls()

    def update_targets(self,targets):
        prefix='演示 ' if self.controller.simulation else ''
        for ch,angle in targets.items():
            item=self.target_table.item(self.rows[ch],3);text=f'{prefix}{angle}°'
            if item.text()!=text:item.setText(text)

    def clear_targets(self):
        for widgets in self.eye_widgets.values():widgets['note'].setText('尚未确认 · 拖动或发送当前角度后等待回执')
        self.speech_note.setText('尚未确认 · 点击开始模拟说话')
        self.smile_note.setText('尚未确认 · 点击微笑或调整强度')
        self.yawn_note.setText('尚未确认 · 点击开始打哈欠')
        self.surprise_note.setText('尚未确认 · 点击开始惊讶')
        self.laugh_note.setText('尚未确认 · 点击开始大笑')
        self.wink_note.setText('尚未确认 · 点击开始眨眼示意')
        self.jaw_note.setText('尚未确认 · 拖动或发送当前角度后等待回执')
        self.cheek_note.setText('尚未确认 · 拖动或发送当前角度后等待回执')
        self.mouth_pull_note.setText('尚未确认 · 拖动后拉幅度后等待回执')
        self.mouth_lift_note.setText('尚未确认 · 拖动上拉幅度后等待回执')
        for widgets in self.brow_widgets.values():widgets['note'].setText('尚未确认 · 目标角度，非实测位置')
        for row in self.rows.values():
            item=self.target_table.item(row,3)
            if item.text()!='未确认':item.setText('未确认')

    def update_progress(self,done,total):
        if self.progress.maximum()!=total:self.progress.setRange(0,total)
        if self.progress.value()!=done:self.progress.setValue(done)
        text=f'{done} / {total} 组已回执'
        if self.progress.format()!=text:self.progress.setFormat(text)

    def run_steps(self,steps,loops=1):
        try:self.controller.run(steps,loops)
        except ValueError as exc:self.notify(str(exc))

    def run_home(self):
        self.run_steps([{'commands':list(HOME_CODES),'hold_ms':0}])

    def setup_protocol_tab(self):
        page=QWidget();layout=QVBoxLayout(page)
        note=QLabel('统一协议V2：两位编号，参数用逗号分隔，每条以回车换行结束。\n例如10眨眼；22,7.5眉心上挑7.5°；40,30嘴巴到30°。')
        note.setWordWrap(True);layout.addWidget(note)
        table=QTableWidget(len(COMMAND_CODES),3);table.setHorizontalHeaderLabels(['指令','动作','可选参数'])
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        ranges={82:'0～100%，默认100%',13:'60～110°，默认84°',15:'80～150°，默认150°',20:'0～100%',22:'0～35°',24:'0～30°',30:'0～60°',40:'7.2～103°',70:'0～50°',72:'0～50°'}
        for row,code in enumerate(COMMAND_CODES):
            for col,text in enumerate((f'{code:02d}',ACTIONS[code].name,ranges.get(code,'无'))):table.setItem(row,col,QTableWidgetItem(text))
        layout.addWidget(table);buttons=QHBoxLayout()
        for code in (90,91):
            button=QPushButton(f'{code} {ACTIONS[code].name}')
            button.clicked.connect(lambda checked=False,c=code:self.run_steps([{'command':c,'hold_ms':0}]))
            buttons.addWidget(button)
        layout.addLayout(buttons);self.protocol_table=table;self.left_tabs.addTab(page,'指令协议')

    def get_steps(self):
        steps=[]
        for row in range(self.sequence.rowCount()):
            commands=self.sequence.item(row,0).data(Qt.ItemDataRole.UserRole)
            try:hold=int(self.sequence.item(row,2).text())
            except ValueError:raise ValueError(f'第 {row+1} 步保持时间需要填写整数毫秒。')
            steps.append({'commands':commands,'hold_ms':hold})
        return validate_steps(steps)

    def load_steps(self,steps):
        checked=validate_steps(steps);self.sequence.setRowCount(0)
        for step in checked:self.append_step(step)

    def append_step(self,step):
        step=validate_steps([step])[0]
        i=self.sequence.rowCount();self.sequence.insertRow(i);self.set_group_row(i,step)

    def set_group_row(self,i,step):
        commands=step['commands']
        names='＋'.join(get_action(c).name for c in commands)
        details='\n'.join(f'{command_text(c)} {get_action(c).name}：{self.description(c)}' for c in commands)
        for col,text in enumerate((' + '.join(f'{command_text(c)}' for c in commands),names,str(step['hold_ms']))):
            item=QTableWidgetItem(text)
            item.setToolTip(details if col in (0,1) else text)
            if col!=2:item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if col==0:item.setData(Qt.ItemDataRole.UserRole,list(commands))
            self.sequence.setItem(i,col,item)
        self.sequence.resizeRowsToContents()

    def add_selected(self):
        if self.sequence.rowCount()>=100:self.notify('最多添加100组。');return
        self.append_step({'command':self.action_combo.currentData(),'hold_ms':self.hold_ms.value()})
        self.sequence.selectRow(self.sequence.rowCount()-1)

    def add_to_group(self):
        if self.sequence.rowCount()==0:self.add_selected();return
        row=self.sequence.currentRow()
        if row<0:row=self.sequence.rowCount()-1
        try:
            steps=self.get_steps();step=steps[row]
            step['commands']=validate_group(step['commands']+[self.action_combo.currentData()])
            self.set_group_row(row,step);self.sequence.selectRow(row)
        except ValueError as exc:self.notify(str(exc))

    def remove_row(self):
        row=self.sequence.currentRow()
        if row>=0:self.sequence.removeRow(row)

    def move_row(self,offset):
        row=self.sequence.currentRow();other=row+offset
        if row<0 or not 0<=other<self.sequence.rowCount():return
        for col in range(3):
            a=self.sequence.takeItem(row,col);b=self.sequence.takeItem(other,col)
            self.sequence.setItem(other,col,a);self.sequence.setItem(row,col,b)
        self.sequence.selectRow(other)

    def run_sequence(self):
        try:self.run_steps(self.get_steps(),self.loops.value())
        except ValueError as exc:self.notify(str(exc))

    def import_sequence(self):
        path,_=QFileDialog.getOpenFileName(self,'载入动作序列',str(ROOT),'动作序列 (*.json)')
        if not path:return
        try:
            if Path(path).stat().st_size>65536:raise ValueError('序列文件不能超过64 KB。')
            self.load_steps(decode_sequence(Path(path).read_text(encoding='utf-8-sig')))
            self.append_log('载入','动作序列已载入，尚未执行。')
        except (OSError,ValueError) as exc:self.notify(str(exc))

    def save_text(self,path,text):
        f=QSaveFile(path)
        if not f.open(QIODevice.OpenModeFlag.WriteOnly):raise OSError(f.errorString())
        data=text.encode('utf-8')
        if f.write(data)!=len(data) or not f.commit():raise OSError(f.errorString())

    def export_sequence(self):
        try:
            text=encode_sequence(self.get_steps())
            path,_=QFileDialog.getSaveFileName(self,'保存动作序列',str(ROOT/'我的表情.json'),'动作序列 (*.json)')
            if path:self.save_text(path,text);self.append_log('保存','动作序列已保存。')
        except (OSError,ValueError) as exc:self.notify(str(exc))

    def export_log(self):
        path,_=QFileDialog.getSaveFileName(self,'导出日志',str(ROOT/'调试日志.txt'),'文本 (*.txt)')
        if not path:return
        try:self.save_text(path,'\n'.join(self.log_lines))
        except OSError as exc:self.notify(str(exc))

    def notify(self,text):
        QMessageBox.information(self,APP_NAME,text)

    def closeEvent(self,event):
        self.flush_log()
        self.controller.disconnect_port()
        if self.camera.request_shutdown():event.accept()
        else:event.ignore()


def main():
    app=QApplication(sys.argv);app.setApplicationName('WeijuRobotFaceWorkbench')
    app.setWindowIcon(QIcon(str(APP_ICON)))
    app.setOrganizationName('WeijuTechnology')
    app.setFont(QFont('Microsoft YaHei UI',10));app.setStyleSheet(STYLE)
    window=MainWindow()
    screen=app.primaryScreen().availableGeometry()
    window.resize(min(1230,screen.width()-60),min(840,screen.height()-60))
    window.show()
    if '--camera' in sys.argv:QTimer.singleShot(300,window.camera.start_preview)
    return app.exec()


if __name__=='__main__':
    raise SystemExit(main())
