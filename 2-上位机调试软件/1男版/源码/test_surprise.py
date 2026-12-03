import unittest
from test_protocol_v2 import APP,Serial
from PySide6.QtTest import QTest
from controller import RobotController
from protocol import get_action,validate_group,YAWN_HOME
from app import MainWindow
class SurpriseTests(unittest.TestCase):
    def setUp(self):
        self.c=RobotController();self.c.serial=Serial();self.c.simulation=False;self.c.protocol_verified=True;self.positions=[];self.c.targets.connect(self.positions.append)
    def tearDown(self):self.c.disconnect_port();self.c.deleteLater();APP.processEvents()
    def test_start_stop_race(self):
        c=self.c;c.surprise.start();c.stop_after_current();self.assertEqual(c.serial.sent,[b'86\r\n'])
        c.receive_line('86 ACK');self.assertEqual(c.serial.sent[-1],b'87\r\n');c.receive_line('86 DONE');self.assertFalse(self.positions)
        c.receive_line('87 ACK');c.receive_line('87 DONE');self.assertEqual(self.positions,[YAWN_HOME]);self.assertFalse(c.busy)
    def test_completion_fault_and_version(self):
        c=self.c;c.surprise.start();c.receive_line('86 ACK');c.receive_line('86 DONE');self.assertEqual(self.positions,[YAWN_HOME])
        c.surprise.start();c.receive_line('86 ERROR I2C');self.assertTrue(c.faulted);self.assertFalse(c.surprise.active)
        c.disconnect_port();c.serial=Serial();c.protocol_verified=False;c.probe_protocol();c.receive_line('90 INFO PROTOCOL=2 FW=20261110.2');self.assertFalse(c.protocol_verified)
    def test_ui_and_ownership(self):
        for cmd in (10,13,20,30,32,40,50,60,70,80,82,84,85,87,99):
            with self.assertRaises(ValueError):validate_group([86,cmd])
        self.assertEqual(get_action(86).targets,YAWN_HOME);self.assertGreater(get_action(86).timeout_ms,6000)
        w=MainWindow();self.assertEqual(w.micro_tabs.tabText(w.micro_tabs.currentIndex()),'眨眼示意');self.assertEqual(len(w.module_buttons),10)
        w.surprise_start.click();QTest.qWait(30);self.assertTrue(w.controller.surprise.active);self.assertFalse(w.yawn_start.isEnabled());self.assertFalse(w.speech_start.isEnabled())
        w.surprise_stop.click();QTest.qWait(3100);self.assertFalse(w.controller.busy);self.assertIn('已停止并归位',w.surprise_note.text())
        w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
