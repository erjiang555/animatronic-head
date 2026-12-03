import unittest
from unittest.mock import patch
from test_protocol_v2 import APP,Serial
from PySide6.QtTest import QTest
from controller import RobotController
from protocol import PROTOCOL_INFO
from app import MainWindow

class Port:
    def __init__(self,description):self.label=description
    def description(self):return self.label
    def manufacturer(self):return 'wch.cn'
    def portName(self):return 'COM30'
class Transport(Serial):
    def __init__(self):super().__init__();self.opened=False;self.name=None
    def setPortName(self,name):self.name=name
    def setBaudRate(self,*a):pass
    def setDataBits(self,*a):pass
    def setParity(self,*a):pass
    def setStopBits(self,*a):pass
    def setFlowControl(self,*a):pass
    def setDataTerminalReady(self,*a):pass
    def setRequestToSend(self,*a):pass
    def open(self,*a):self.opened=True;return True
class PortabilityTests(unittest.TestCase):
    def test_com30_robot_handshake_before_motion(self):
        c=RobotController();s=Transport();c.serial=s
        try:
            with patch('controller.QSerialPortInfo',return_value=Port('USB-SERIAL CH340')):c.connect_port('COM30')
            self.assertEqual(s.name,'COM30');self.assertFalse(c.protocol_verified)
            with self.assertRaises(ValueError):c.wink.start()
            QTest.qWait(230);self.assertEqual(s.sent,[b'90\r\n'])
            c.receive_line(PROTOCOL_INFO);self.assertTrue(c.protocol_verified)
            self.assertEqual(s.sent,[b'90\r\n'])
        finally:c.disconnect_port();c.deleteLater();APP.processEvents()
    def test_known_generator_is_rejected_without_transmission(self):
        c=RobotController();s=Transport();c.serial=s
        try:
            with patch('controller.QSerialPortInfo',return_value=Port('FY6900 signal generator')):
                with self.assertRaises(ValueError):c.connect_port('COM7')
            self.assertFalse(s.opened);self.assertEqual(s.sent,[])
        finally:c.disconnect_port();c.deleteLater();APP.processEvents()
    def test_port_list_does_not_mislabel_com30_robot(self):
        with patch('app.QSerialPortInfo.availablePorts',return_value=[Port('USB-SERIAL CH340')]):w=MainWindow()
        try:
            i=w.ports.findData('COM30');self.assertGreaterEqual(i,0);self.assertNotIn('信号发生器',w.ports.itemText(i))
            self.assertTrue(w.demo.isChecked());self.assertFalse(w.controller.serial.isOpen())
        finally:w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
