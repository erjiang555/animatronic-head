import unittest,time
from test_protocol_v2 import APP,Serial
from PySide6.QtTest import QTest
from controller import RobotController
from protocol import get_action,validate_group
from app import MainWindow

class SmileTests(unittest.TestCase):
    def test_pose_and_conflicts(self):
        self.assertEqual(get_action(82).targets,{13:20,15:160,21:30,22:12,23:150,24:168})
        self.assertEqual(get_action('82,50').targets,{13:10,15:170,21:15,22:6,23:165,24:174})
        self.assertEqual(get_action(83).targets,get_action('82,0').targets)
        for group in ([82,30],[82,70],[82,72],[83,31],[82,99]):
            with self.assertRaises(ValueError):validate_group(group)
        self.assertEqual(validate_group([82,80]),[82,80])
        for command in ('82,100.1','82,-1','83,1'):
            with self.assertRaises(ValueError):get_action(command)
    def test_live_home_and_stale_done(self):
        c=RobotController();s=Serial();c.serial=s;c.simulation=False;c.protocol_verified=True;positions=[];c.targets.connect(positions.append)
        c.smile.set_angle(100);c.smile.set_angle(0);self.assertEqual(s.sent,[b'82,100\r\n'])
        c.receive_line('82 ACK 100');c.smile.last_sent=time.monotonic()-.11;c.smile.pump()
        self.assertEqual(s.sent[-1],b'82,0\r\n');c.receive_line('82 DONE 100');self.assertEqual(positions,[])
        c.receive_line('82 ACK 0');c.receive_line('82 DONE 0');self.assertFalse(c.busy);self.assertEqual(positions,[get_action(83).targets])
        c.disconnect_port();c.deleteLater();APP.processEvents()
    def test_smile_ui_and_version_gate(self):
        w=MainWindow();w.show();APP.processEvents()
        self.assertEqual(w.micro_tabs.tabText(w.micro_tabs.currentIndex()),'眨眼示意')
        self.assertEqual((w.smile_slider.minimum(),w.smile_slider.maximum()),(0,100))
        w.smile_slider.setValue(50);QTest.qWait(230)
        self.assertEqual(w.smile_fields[13].text(),'10°');self.assertEqual(w.smile_fields[21].text(),'15°')
        w.smile_home.click();QTest.qWait(230);self.assertEqual(w.smile_fields[21].text(),'0°')
        w.demo.setChecked(False);self.assertFalse(w.smile_slider.isEnabled())
        c=w.controller;s=Serial();c.serial=s;c.probe_protocol();c.receive_line('90 INFO PROTOCOL=2 FW=20261108.4')
        self.assertFalse(c.protocol_verified)
        with self.assertRaises(ValueError):c.smile.set_angle(10)
        w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
