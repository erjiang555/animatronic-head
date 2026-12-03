import unittest,time
from test_protocol_v2 import APP,Serial
from PySide6.QtTest import QTest
from controller import RobotController
from protocol import get_action,validate_group,YAWN_HOME
from app import MainWindow
class LaughTests(unittest.TestCase):
    def setUp(self):
        self.c=RobotController();self.c.serial=Serial();self.c.simulation=False;self.c.protocol_verified=True;self.positions=[];self.c.targets.connect(self.positions.append)
    def tearDown(self):self.c.disconnect_port();self.c.deleteLater();APP.processEvents()
    def test_start_stop_race(self):
        c=self.c;c.laugh.start();c.stop_after_current();self.assertEqual(c.serial.sent,[b'88\r\n'])
        c.receive_line('88 ACK');self.assertEqual(c.serial.sent[-1],b'89\r\n');c.receive_line('88 DONE');self.assertFalse(self.positions)
        c.receive_line('89 ACK');c.receive_line('89 DONE');self.assertEqual(self.positions,[YAWN_HOME]);self.assertFalse(c.busy)
    def test_completion_fault_version_and_timeout(self):
        c=self.c;c.laugh.start();c.receive_line('88 ACK');c.receive_line('88 DONE');self.assertEqual(self.positions,[YAWN_HOME])
        c.laugh.start();c.receive_line('88 ERROR I2C');self.assertTrue(c.faulted);self.assertFalse(c.laugh.active)
        c.disconnect_port();c.serial=Serial();c.protocol_verified=False;c.probe_protocol();c.receive_line('90 INFO PROTOCOL=2 FW=20261110.7');self.assertFalse(c.protocol_verified)
        c.disconnect_port();c.serial=Serial();c.protocol_verified=True;c.laugh.start();c.laugh.deadline=time.monotonic()-1;c.laugh.pump();self.assertTrue(c.faulted);self.assertEqual(self.positions,[YAWN_HOME])
    def test_ui_ownership_and_stop(self):
        for cmd in (10,13,20,30,32,40,50,60,70,80,82,84,85,86,87,89,99):
            with self.assertRaises(ValueError):validate_group([88,cmd])
        self.assertEqual(get_action(88).targets,YAWN_HOME);self.assertGreater(get_action(88).timeout_ms,8000)
        w=MainWindow();self.assertEqual(w.micro_tabs.tabText(w.micro_tabs.currentIndex()),'眨眼示意');self.assertEqual(w.micro_tabs.count(),6)
        w.laugh_start.click();QTest.qWait(30);self.assertTrue(w.controller.laugh.active);self.assertFalse(w.surprise_start.isEnabled());self.assertFalse(w.speech_start.isEnabled())
        self.assertEqual(w.stop.text(),'停止并归位');w.stop.click();QTest.qWait(3100);self.assertFalse(w.controller.busy);self.assertIn('已停止并归位',w.laugh_note.text())
        w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
