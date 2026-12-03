import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import time,unittest
from PySide6.QtTest import QTest
from test_protocol_v2 import APP,Serial
from controller import RobotController
from app import MainWindow
from protocol import get_action,validate_group,CHANNELS
class EyeSliderTests(unittest.TestCase):
    def setUp(self):
        self.c=RobotController();self.s=Serial();self.c.serial=self.s;self.c.simulation=False;self.c.protocol_verified=True
        self.positions=[];self.c.targets.connect(self.positions.append)
    def tearDown(self):self.c.disconnect_port();self.c.deleteLater();APP.processEvents()
    def test_defaults_home_and_axis_independence(self):
        for code,ch in ((13,5),(14,5),(15,6),(16,6)):
            self.assertEqual(get_action(code).targets,{ch:84 if ch==5 else 150})
        self.assertEqual(CHANNELS[6],('眼球上下',150));self.assertEqual(validate_group([10,'13,65','15,95']),[10,'13,65','15,95'])
        for values in ([13,14],[15,16],[99,13]):
            with self.assertRaises(ValueError):validate_group(values)
    def test_fractional_targets_and_limits(self):
        for name,code,ch,lo,hi in (('eye_horizontal',13,5,600,1100),('eye_vertical',15,6,800,1500)):
            control=getattr(self.c,name)
            for value in (lo-1,hi+1,True,90.5):
                with self.assertRaises(ValueError):control.set_angle(value)
            control.set_angle(905);self.assertEqual(self.s.sent[-1],f'{code},90.5\r\n'.encode())
            self.c.receive_line(f'{code} ACK 90.5');self.c.receive_line(f'{code} DONE 90.5')
            self.assertEqual(self.positions[-1],{ch:90.5});self.assertFalse(self.c.busy)
    def test_superseded_eye_target_and_stop(self):
        control=self.c.eye_horizontal;control.set_angle(900)
        for value in (910,940,1000,650):control.set_angle(value)
        self.assertEqual(self.s.sent,[b'13,90\r\n']);self.c.receive_line('13 ACK 90');control.last_sent=time.monotonic()-0.11;control.pump()
        self.assertEqual(self.s.sent[-1],b'13,65\r\n');self.c.receive_line('13 DONE 90');self.assertEqual(self.positions,[])
        control.set_angle(1000);control.stop();self.assertEqual(self.s.sent[-1],b'98\r\n')
        self.c.receive_line('13 ACK 65');self.c.receive_line('13 DONE 65');self.assertEqual(self.positions,[{5:65}]);self.assertFalse(self.c.busy)
    def test_old_v2_firmware_cannot_enable_eye_commands(self):
        self.c.protocol_verified=False;self.c.probe_protocol();self.c.receive_line('90 INFO PROTOCOL=2 FW=20261108.2')
        self.assertTrue(self.c.faulted);self.assertFalse(self.c.protocol_verified)
        with self.assertRaises(ValueError):self.c.eye_vertical.set_angle(900)
        self.assertEqual(self.s.sent,[b'90\r\n'])
    def test_ui_two_sliders_and_readonly_targets(self):
        w=MainWindow();w.show();APP.processEvents()
        self.assertEqual(w.left_tabs.tabText(w.left_tabs.currentIndex()),'微表情')
        for name,lo,hi,ch,value in (('eye_horizontal',600,1100,5,805),('eye_vertical',800,1500,6,1499)):
            widgets=w.eye_widgets[name];self.assertEqual((widgets['slider'].minimum(),widgets['slider'].maximum()),(lo,hi));self.assertTrue(widgets['field'].isReadOnly())
            widgets['slider'].setValue(value);QTest.qWait(240)
            self.assertEqual(widgets['field'].text(),f'{value/10:g}°');self.assertIn(str(value/10),w.target_table.item(w.rows[ch],3).text())
            w.restore_eye(name);QTest.qWait(240);self.assertEqual(widgets['field'].text(),'84°' if ch==5 else '150°')
        w.demo.setChecked(False)
        self.assertFalse(w.eye_widgets['eye_horizontal']['slider'].isEnabled());self.assertFalse(w.eye_widgets['eye_vertical']['slider'].isEnabled())
        w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
