import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import QByteArray,QBuffer,QIODevice
from PySide6.QtGui import QImage,QColor
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from orbbec_camera import decode_color,choose_profile,CameraWorker
from camera_panel import CameraPanel

APP=QApplication.instance() or QApplication([])


def wait_until(condition,timeout=2000):
    start=time.monotonic()
    while time.monotonic()-start<timeout/1000:
        APP.processEvents()
        if condition():return True
        QTest.qWait(15)
    return False


class FakeSession:
    def __init__(self,fail=False):self.closed=False;self.fail=fail;self.count=0
    def open(self):return {'name':'Test Orbbec','width':8,'height':4,'fps':30}
    def read(self):
        time.sleep(0.012)
        if self.fail:raise RuntimeError('模拟设备断开')
        self.count+=1;image=QImage(8,4,QImage.Format.Format_RGB888);image.fill(QColor('red'));return image
    def close(self):self.closed=True;return []


class CameraTests(unittest.TestCase):
    def test_profile_prefers_720p30_mjpeg(self):
        choices=[{'format':5,'width':1920,'height':1080,'fps':30},
                 {'format':5,'width':1280,'height':720,'fps':15},
                 {'format':5,'width':1280,'height':720,'fps':30},
                 {'format':5,'width':1280,'height':720,'fps':60}]
        self.assertEqual(choose_profile(choices),choices[2])
        with self.assertRaises(RuntimeError):choose_profile([{'format':0,'fps':30}])

    def test_decoding_owns_pixels_and_honors_color_order(self):
        raw=bytearray([255,0,0,0,0,255]);rgb=decode_color(raw,22,2,1)
        raw[:]=bytes(6)
        self.assertEqual(rgb.pixelColor(0,0),QColor('red'))
        self.assertEqual(rgb.pixelColor(1,0),QColor('blue'))
        bgr=decode_color(bytes([255,0,0]),23,1,1)
        self.assertEqual(bgr.pixelColor(0,0),QColor('blue'))
        with self.assertRaises(ValueError):decode_color(bytes(2),22,1,1)
        with self.assertRaises(ValueError):decode_color(b'broken',5,2,1)

    def test_mjpeg_decodes(self):
        original=QImage(16,8,QImage.Format.Format_RGB888);original.fill(QColor('green'))
        data=QByteArray();buf=QBuffer(data);buf.open(QIODevice.OpenModeFlag.WriteOnly)
        self.assertTrue(original.save(buf,'JPG'));buf.close()
        decoded=decode_color(bytes(data),5,16,8)
        self.assertEqual(decoded.size(),original.size())

    def test_live_poll_stop_restart_and_snapshot(self):
        sessions=[]
        def factory(parent):
            s=FakeSession();sessions.append(s);return CameraWorker(parent,lambda:s)
        with TemporaryDirectory() as folder:
            panel=CameraPanel(folder,worker_factory=factory)
            self.assertIsNone(panel.worker);panel.start_preview();first=panel.worker
            panel.start_preview();self.assertIs(panel.worker,first)
            self.assertTrue(wait_until(lambda:not panel.last_image.isNull()))
            dest=Path(folder)/'frame.png'
            with patch('camera_panel.QFileDialog.getSaveFileName',return_value=(str(dest),'PNG')):
                panel.save_image()
            self.assertTrue(dest.is_file());self.assertEqual(QImage(str(dest)).width(),8)
            panel.stop_preview();self.assertTrue(wait_until(lambda:panel.worker is None))
            self.assertTrue(sessions[0].closed);self.assertTrue(panel.last_image.isNull())
            panel.start_preview();self.assertTrue(wait_until(lambda:not panel.last_image.isNull()))
            self.assertFalse(panel.request_shutdown());self.assertTrue(wait_until(lambda:panel.worker is None))
            self.assertTrue(sessions[1].closed);panel.deleteLater();APP.processEvents()

    def test_device_failure_releases_and_clears(self):
        s=FakeSession(fail=True);panel=CameraPanel('.',worker_factory=lambda p:CameraWorker(p,lambda:s))
        panel.start_preview();self.assertTrue(wait_until(lambda:panel.worker is None))
        self.assertTrue(s.closed);self.assertTrue(panel.failed)
        self.assertTrue(panel.last_image.isNull());self.assertFalse(panel.save.isEnabled())
        panel.deleteLater();APP.processEvents()

    def test_open_failure_releases_partial_session(self):
        class FailingOpen(FakeSession):
            def open(self):raise RuntimeError('No device')
        s=FailingOpen();worker=CameraWorker(session_factory=lambda:s);errors=[]
        worker.problem.connect(errors.append);worker.start()
        self.assertTrue(wait_until(lambda:not worker.isRunning()))
        APP.processEvents();self.assertTrue(s.closed);self.assertEqual(errors,['No device'])
        worker.deleteLater();APP.processEvents()


if __name__=='__main__':unittest.main()
