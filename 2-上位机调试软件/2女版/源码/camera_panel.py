"""Upper-right color preview independent of the robot's serial connection."""
import time
from pathlib import Path
from datetime import datetime,timezone,timedelta
from PySide6.QtCore import Qt,QTimer,Signal
from PySide6.QtGui import QImage,QPixmap,QPainter,QColor
from PySide6.QtWidgets import QWidget,QGroupBox,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QFileDialog,QSizePolicy
from orbbec_camera import CameraWorker
from ui_widgets import StableText


class ImageView(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.image=QImage();self.message='开启奥比中光相机，查看机器人画面'
        self.setMinimumSize(280,150);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent,True)

    def set_image(self,image):self.image=image;self.update()
    def clear(self,message):self.image=QImage();self.message=message;self.update()

    def paintEvent(self,event):
        painter=QPainter(self);painter.fillRect(self.rect(),QColor('#142133'))
        if not self.image.isNull():
            size=self.image.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
            x=(self.width()-size.width())//2;y=(self.height()-size.height())//2
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(x,y,QPixmap.fromImage(self.image).scaled(size,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        else:
            painter.setPen(QColor('#b8c8dc'))
            painter.drawText(self.rect().adjusted(18,10,-18,-10),Qt.AlignmentFlag.AlignCenter|Qt.TextFlag.TextWordWrap,self.message)


class CameraPanel(QGroupBox):
    log=Signal(str,str)
    shutdown_ready=Signal()

    def __init__(self,output_dir,parent=None,worker_factory=CameraWorker):
        super().__init__('奥比中光 · 机器人实时图像',parent)
        self.output_dir=Path(output_dir);self.worker_factory=worker_factory;self.worker=None
        self.last_image=QImage();self.last_time=0;self.last_counter=0;self.closing=False;self.failed=False;self.info={}
        self.last_status_update=0
        layout=QVBoxLayout(self);layout.setContentsMargins(10,19,10,9);layout.setSpacing(5)
        self.view=ImageView();layout.addWidget(self.view,1)
        buttons=QHBoxLayout()
        self.start=QPushButton('开启预览');self.start.clicked.connect(self.start_preview)
        self.stop=QPushButton('停止预览');self.stop.clicked.connect(self.stop_preview);self.stop.setEnabled(False)
        self.save=QPushButton('保存图片');self.save.clicked.connect(self.save_image);self.save.setEnabled(False)
        for b in (self.start,self.stop,self.save):buttons.addWidget(b)
        layout.addLayout(buttons)
        self.status=StableText('相机未开启 · 彩色预览');self.status.setObjectName('sub')
        layout.addWidget(self.status)
        self.timer=QTimer(self);self.timer.setInterval(50);self.timer.timeout.connect(self.poll_frame)

    def start_preview(self):
        if self.worker is not None:return
        self.failed=False;self.last_image=QImage();self.last_counter=0;self.save.setEnabled(False)
        self.last_status_update=0
        self.view.clear('正在连接奥比中光相机…');self.status.setText('正在连接，请稍候…')
        self.start.setEnabled(False);self.stop.setEnabled(True)
        self.worker=self.worker_factory(self)
        self.worker.connected.connect(self.on_connected)
        self.worker.problem.connect(self.on_error)
        self.worker.finished.connect(self.on_finished)
        self.worker.start();self.timer.start()

    def on_connected(self,info):
        self.info=info
        self.status.setText(f'{info["name"]} · {info["width"]}×{info["height"]} · 等待图像')
        self.log.emit('相机',f'已连接 {info["name"]}，彩色模式 {info["width"]}×{info["height"]} / {info["fps"]} fps。')

    def poll_frame(self):
        if self.worker is None:return
        latest=self.worker.take_latest()
        if latest is None:return
        counter,image,stamp=latest
        if time.monotonic()-stamp>2:
            self.save.setEnabled(False);self.status.setText('等待新图像 · 画面暂未更新');return
        if counter==self.last_counter:return
        self.last_counter=counter;self.last_time=stamp;self.last_image=image
        self.view.set_image(image);self.save.setEnabled(True)
        name=self.info.get('name','奥比中光')
        if time.monotonic()-self.last_status_update>=0.5:
            self.status.setText(f'{name} · {image.width()}×{image.height()} · 实时 · 已接收{counter}帧')
            self.last_status_update=time.monotonic()

    def on_error(self,message):
        self.failed=True;self.timer.stop();self.last_image=QImage();self.save.setEnabled(False)
        self.view.clear('相机未连接或图像中断\n请检查 USB、供电，或关闭其他相机软件')
        self.status.setText(message);self.log.emit('相机',message)

    def stop_preview(self):
        self.timer.stop();self.save.setEnabled(False);self.stop.setEnabled(False)
        if self.worker is not None:
            self.worker.requestInterruption();self.status.setText('正在释放相机…')

    def on_finished(self):
        worker=self.worker;self.worker=None;self.timer.stop()
        if worker:worker.deleteLater()
        self.start.setEnabled(not self.closing);self.stop.setEnabled(False);self.save.setEnabled(False)
        if not self.failed:
            self.view.clear('相机已停止');self.last_image=QImage();self.status.setText('相机已停止 · 设备已释放')
        if self.closing:self.shutdown_ready.emit()

    def save_image(self):
        if self.last_image.isNull() or time.monotonic()-self.last_time>2:return
        image=self.last_image.copy()
        stamp=datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d-%H%M%S')
        path,_=QFileDialog.getSaveFileName(self,'保存机器人图像',str(self.output_dir/f'机器人图像-{stamp}.png'),'PNG图像 (*.png)')
        if path:
            if image.save(path,'PNG'):self.log.emit('相机',f'图片已保存：{path}')
            else:self.log.emit('相机','图片保存失败，请检查目录权限。')

    def request_shutdown(self):
        self.closing=True
        if self.worker is None:return True
        self.stop_preview();return False
