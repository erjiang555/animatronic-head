import unittest,time
from test_protocol_v2 import APP,Serial
from PySide6.QtTest import QTest
from controller import RobotController
from protocol import get_action,validate_group,WINK_HOME
from app import MainWindow
class WinkTests(unittest.TestCase):
    def setUp(self):
        self.c=RobotController();self.c.serial=Serial();self.c.simulation=False;self.c.protocol_verified=True;self.positions=[];self.c.targets.connect(self.positions.append)
    def tearDown(self):self.c.disconnect_port();self.c.deleteLater();APP.processEvents()
    def test_stop_before_ack_and_late_done(self):
        c=self.c;c.wink.start();c.stop_after_current();self.assertEqual(c.serial.sent,[b'17\r\n'])
        c.receive_line('17 ACK');self.assertEqual(c.serial.sent[-1],b'18\r\n');c.receive_line('17 DONE');self.assertFalse(self.positions)
        c.receive_line('18 ACK');c.receive_line('18 DONE');self.assertEqual(self.positions,[WINK_HOME]);self.assertFalse(c.busy)
    def test_completion_fault_timeout_and_old_version(self):
        c=self.c;c.wink.start();c.receive_line('17 ACK');c.receive_line('17 DONE');self.assertEqual(self.positions,[WINK_HOME])
        c.wink.start();c.receive_line('17 ERROR I2C');self.assertTrue(c.faulted);self.assertFalse(c.wink.active)
        c.disconnect_port();c.serial=Serial();c.protocol_verified=False;c.probe_protocol();c.receive_line('90 INFO PROTOCOL=2 FW=20261110.8');self.assertFalse(c.protocol_verified)
        c.disconnect_port();c.serial=Serial();c.protocol_verified=True;c.wink.start();c.wink.deadline=time.monotonic()-1;c.wink.pump();self.assertTrue(c.faulted);self.assertEqual(self.positions,[WINK_HOME])
    def test_ui_and_ownership(self):
        for cmd in (10,13,18,20,30,32,40,50,60,70,80,82,84,85,86,87,88,89,99):
            with self.assertRaises(ValueError):validate_group([17,cmd])
        self.assertEqual(get_action(17).targets,WINK_HOME);self.assertGreater(get_action(17).timeout_ms,3000)
        w=MainWindow();self.assertEqual(w.micro_tabs.tabText(w.micro_tabs.currentIndex()),'眨眼示意');self.assertEqual(w.micro_tabs.count(),6)
        w.wink_start.click();QTest.qWait(30);self.assertTrue(w.controller.wink.active);self.assertFalse(w.laugh_start.isEnabled());self.assertEqual(w.stop.text(),'停止并归位')
        w.stop.click();QTest.qWait(1600);self.assertFalse(w.controller.busy);self.assertIn('已停止并归位',w.wink_note.text())
        w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
