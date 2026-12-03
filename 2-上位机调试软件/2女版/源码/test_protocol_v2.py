import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest,time,json
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from protocol import *
from controller import RobotController
from app import MainWindow
APP=QApplication.instance() or QApplication([])
class Serial:
    def __init__(self):self.sent=[];self.opened=True
    def isOpen(self):return self.opened
    def close(self):self.opened=False
    def clear(self,*args):return True
    def write(self,data):self.sent.append(bytes(data));return len(data)
class ProtocolTests(unittest.TestCase):
    def test_authoritative_commands_and_wire(self):
        self.assertEqual(set(ACTIONS),{10,11,12,13,14,15,16,17,18,20,21,22,23,24,25,30,31,32,33,40,41,42,50,51,60,61,70,71,72,80,81,82,83,84,85,86,87,88,89,90,91,98,99})
        for code in ACTIONS:self.assertEqual(get_action(code).packet,f'{code:02d}\r\n'.encode())
        self.assertEqual(get_action('22,7.5').targets,{9:127.5,10:37.5})
        self.assertEqual(get_action(60).targets,{25:145,26:135,27:38})
        self.assertEqual(get_action(61).targets,{25:95,26:175,27:5})
        self.assertEqual(get_action(99).targets[25],95)
        self.assertEqual(SPEECH_HOME[25],95)
        self.assertEqual(YAWN_HOME[25],95)
        self.assertEqual(get_action(22).targets,{9:100,10:65})
        self.assertEqual(get_action('22,35').targets,{9:100,10:65})
        self.assertEqual(get_action(20).targets,{9:100,10:65,11:50,12:30})
        self.assertEqual(get_action('20,50').targets,{9:117.5,10:47.5,11:65,12:15})
        self.assertEqual(get_action('40,30').packet,b'40,30\r\n')
    def test_ranges_and_invalid_formats(self):
        for cmd in ('1','01','26','37','90,1','80,20','40,7.1','40,103.1','22,35.1','22,40','20,100.1','30,60.1','70,50.1','72,50.1','40,1.23','40,-1','40,1e2','10\n41'):
            with self.assertRaises(ValueError,msg=cmd):get_action(cmd)
    def test_groups_protect_shared_motion_engine(self):
        self.assertEqual(validate_group([10,20,70]),[10,20,70])
        for group in ([22,24],[80,40],[30,'30,15'],[99,11],[90,10]):
            with self.assertRaises(ValueError):validate_group(group)
    def test_v3_roundtrip_and_versioned_migration(self):
        steps=[{'commands':[10,'30,15'],'hold_ms':100}]
        self.assertEqual(decode_sequence(encode_sequence(steps)),steps)
        old=json.dumps({'format':'robot-face-sequence-v2','steps':[{'commands':[1,10,22],'hold_ms':50},{'commands':[26],'hold_ms':100}]})
        self.assertEqual(decode_sequence(old),[{'commands':[10,20,70],'hold_ms':50},{'commands':['30,15'],'hold_ms':100}])
        with self.assertRaises(ValueError):decode_sequence(json.dumps({'format':'robot-face-sequence-v2','steps':[{'command':12,'hold_ms':0}]}))
        with self.assertRaises(ValueError):decode_sequence(json.dumps({'format':'robot-face-sequence-v3','protocol':1,'steps':steps}))
        with self.assertRaises(ValueError):decode_sequence(json.dumps({'format':'robot-face-sequence-v2','steps':[{'commands':[1,15],'hold_ms':0}]}))
    def test_line_buffer_chunking(self):
        b=LineBuffer();self.assertEqual(b.feed(b'40 ACK '),[]);self.assertEqual(b.feed(b'30\r\n40 DONE 30\n'),['40 ACK 30','40 DONE 30'])
class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.c=RobotController();self.s=Serial();self.c.serial=self.s;self.c.simulation=False;self.c.protocol_verified=True
        self.positions=[];self.c.targets.connect(self.positions.append)
    def tearDown(self):self.c.disconnect_port();self.c.deleteLater();APP.processEvents()
    def test_version_gate_before_every_motion_entry(self):
        self.c.protocol_verified=False
        for call in (lambda:self.c.run([{'command':10,'hold_ms':0}]),lambda:self.c.jaw.set_angle(200),self.c.speech.start):
            with self.assertRaises(ValueError):call()
        self.assertEqual(self.s.sent,[]);self.c.probe_protocol();self.assertEqual(self.s.sent,[b'90\r\n'])
        self.c.receive_line(PROTOCOL_INFO);self.assertTrue(self.c.protocol_verified)
        self.c.run([{'command':10,'hold_ms':0}]);self.assertEqual(self.s.sent[-1],b'10\r\n')
    def test_wrong_version_and_timeout_cannot_replay(self):
        self.c.protocol_verified=False;self.c.probe_protocol();self.c.receive_line('90 INFO PROTOCOL=1 FW=old')
        self.assertTrue(self.c.faulted);self.assertEqual(self.s.sent,[b'90\r\n'])
        self.c.disconnect_port();QTest.qWait(20);self.assertEqual(len(self.s.sent),1)
    def test_fixed_action_waits_ack_and_done(self):
        self.c.run([{'commands':[10,24,70],'hold_ms':0}])
        self.assertEqual(self.s.sent,[b'10\r\n'])
        for code in (10,24,70):self.c.receive_line(f'{code} ACK')
        self.assertEqual(self.s.sent,[b'10\r\n',b'24\r\n',b'70\r\n'])
        for code in (10,24,70):self.c.receive_line(f'{code} DONE')
        QTest.qWait(20);self.assertFalse(self.c.busy);self.assertFalse(self.c.faulted)
    def test_parameter_sequence_and_completion(self):
        self.c.run([{'commands':['30,15'],'hold_ms':0},{'commands':[31],'hold_ms':0}])
        self.assertEqual(self.s.sent,[b'30,15\r\n']);self.c.receive_line('30 ACK 15');self.c.receive_line('30 DONE 15');QTest.qWait(20)
        self.assertEqual(self.s.sent[-1],b'31\r\n');self.c.receive_line('31 ACK');self.c.receive_line('31 DONE');QTest.qWait(20)
        self.assertEqual(self.positions[-1],{13:0,15:180});self.assertFalse(self.c.busy)
    def test_done_without_ack_and_error_fault(self):
        self.c.run([{'command':40,'hold_ms':0}]);self.c.receive_line('40 DONE');self.assertTrue(self.c.faulted);self.assertEqual(self.positions,[])
    def test_slider_latest_rate_and_fractional_wire(self):
        c=self.c.inner_brow;c.set_angle(75);self.assertEqual(self.s.sent,[b'22,7.5\r\n'])
        for v in range(76,351):c.set_angle(v)
        self.assertEqual(len(self.s.sent),1);self.c.receive_line('22 ACK 7.5');c.last_sent=time.monotonic()-0.11;c.pump()
        self.assertEqual(self.s.sent[-1],b'22,35\r\n');self.c.receive_line('22 DONE 7.5');self.assertEqual(self.positions,[])
        self.c.receive_line('22 ACK 35');self.c.receive_line('22 DONE 35');self.assertEqual(self.positions,[{9:100,10:65}]);self.assertFalse(self.c.busy)
    def test_stop98_clears_unsent_and_keeps_accepted(self):
        self.c.run([{'commands':[10,30],'hold_ms':0},{'commands':[40],'hold_ms':0}]);self.c.stop_after_current()
        self.assertEqual(self.s.sent,[b'10\r\n',b'98\r\n'])
        self.c.receive_line('98 ACK');self.c.receive_line('98 DONE');self.c.receive_line('10 ACK');self.c.receive_line('10 DONE')
        self.assertFalse(self.c.busy);self.assertEqual(len(self.s.sent),2)
    def test_queued98_stops_remaining_sequence(self):
        self.c.run([{'command':98,'hold_ms':0},{'command':40,'hold_ms':0}]);self.c.receive_line('98 ACK');self.c.receive_line('98 DONE');QTest.qWait(20)
        self.assertEqual(self.s.sent,[b'98\r\n']);self.assertFalse(self.c.busy)
    def test_speech_start_stop_race(self):
        self.c.speech.start();self.c.speech.stop();self.assertEqual(self.s.sent,[b'80\r\n'])
        self.c.receive_line('80 ACK');self.assertEqual(self.s.sent[-1],b'81\r\n')
        self.c.receive_line('80 DONE');self.assertEqual(self.positions,[])
        self.c.receive_line('81 ACK');self.c.receive_line('81 DONE');self.assertEqual(self.positions,[SPEECH_HOME]);self.assertFalse(self.c.busy)
    def test_queries_read_state_error_without_motion_failure(self):
        messages=[];self.c.status.connect(messages.append)
        self.c.run([{'command':91,'hold_ms':0}]);self.c.receive_line('91 STATUS STATE=ERROR ACTIVE=-');QTest.qWait(20)
        self.assertFalse(self.c.faulted);self.assertEqual(self.positions,[]);self.assertEqual(self.s.sent,[b'91\r\n'])
        self.assertEqual(messages[-1],'91 STATUS STATE=ERROR ACTIVE=-')
    def test_ui_numbers_tabs_and_fractional_brow(self):
        w=MainWindow();w.show();APP.processEvents()
        self.assertEqual(w.protocol_table.rowCount(),43)
        self.assertEqual(w.brow_widgets['inner_brow']['slider'].maximum(),350)
        labels=[b.text() for b in w.action_buttons]
        self.assertTrue(any(x.startswith('10 ') for x in labels));self.assertFalse(any('皱眉' in x for x in labels))
        w.brow_widgets['inner_brow']['slider'].setValue(75);QTest.qWait(220)
        self.assertEqual(w.brow_widgets['inner_brow']['value'].text(),'7.5°')
        self.assertIn('127.5°',w.target_table.item(w.rows[9],3).text())
        w.load_steps([{'commands':['30,15'],'hold_ms':0}]);self.assertIn('30,15',w.sequence.item(0,0).text())
        w.demo.setChecked(False);self.assertFalse(w.jaw_slider.isEnabled());self.assertFalse(w.speech_start.isEnabled())
        w.close();w.deleteLater();APP.processEvents()
if __name__=='__main__':unittest.main()
