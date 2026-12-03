"""Protocol2 command catalogue from 协议.xlsx, plus versioned sequence migration."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json,re

APP_VERSION='2026.11.27.1'
INNER_BROW_MAX_DEGREES=35
INNER_BROW_MAX_X10=INNER_BROW_MAX_DEGREES*10
PROTOCOL_LABEL='女版 · 统一协议V2 · 微表情联动'
PROTOCOL_INFO='90 INFO PROTOCOL=2 FW=20261127.1'

def number(value):
    result=format(Decimal(str(value)).normalize(),'f')
    return '0' if result=='-0' else result

def command_text(value):
    return f'{value:02d}' if type(value) is int else str(value)

def parse_command(value):
    text=command_text(value)
    match=re.fullmatch(r'(\d{2})(?:,(\d{1,3}(?:\.\d)?))?',text)
    if not match:raise ValueError('指令格式为两位编号或编号,参数。')
    code=int(match[1]);parameter=Decimal(match[2]) if match[2] is not None else None
    bounds={82:(0,100),13:(60,110),15:(80,150),20:(0,100),22:(0,INNER_BROW_MAX_DEGREES),24:(0,30),30:(0,60),40:(7.2,103),70:(0,50),72:(0,50)}
    if parameter is not None:
        if code not in bounds or not Decimal(str(bounds[code][0]))<=parameter<=Decimal(str(bounds[code][1])):
            raise ValueError('该指令不接受此参数或参数越界。')
    if code not in COMMAND_CODES:raise ValueError('指令不在协议表中。')
    return code,parameter

COMMAND_CODES=(10,11,12,13,14,15,16,17,18,20,21,22,23,24,25,30,31,32,33,40,41,42,50,51,60,61,70,71,72,80,81,82,83,84,85,86,87,88,89,90,91,98,99)
CHANNELS={
    1:('左上眼皮',0),2:('左下眼皮',44),3:('右上眼皮',70),4:('右下眼皮',64),
    5:('眼球左右',84),6:('眼球上下',150),7:('嘴部开合',7.2),9:('左眉心',135),10:('右眉心',30),
    11:('右眉梢',80),12:('左眉梢',0),13:('左颧骨',0),14:('左鼻子',0),
    15:('右颧骨',180),16:('右鼻子',180),17:('上嘴唇①',85),18:('上嘴唇②',95),
    19:('上嘴唇③',90),21:('嘴角上提①',0),22:('嘴角后拉①',0),23:('嘴角上提②',180),24:('嘴角后拉②',180),
    25:('下嘴唇中间',90),26:('下嘴唇②',175),27:('下嘴唇③',5)}
SPEECH_HOME={c:CHANNELS[c][1] for c in (7,17,18,19,25,26,27)}
YAWN_HOME={c:home for c,(_,home) in CHANNELS.items() if c not in (14,16)}
WINK_HOME={c:CHANNELS[c][1] for c in (1,2,3,4,9,10,11,12)}
HOME_CODES=(99,)
DEFAULTS={82:100,13:84,15:150,20:100,22:INNER_BROW_MAX_DEGREES,24:30,30:60,40:15.2,70:50,72:50}
NAMES={10:'眨眼一次',11:'睁眼',12:'闭眼',13:'眼球左右',14:'眼球左右回中',15:'眼球上下',16:'眼球上下回中',17:'眨眼示意3秒',18:'停止示意并归位',20:'一起挑眉',21:'全部眉毛归位',22:'眉心上挑',23:'眉心归位',24:'眉尾上挑',25:'眉尾归位',
       30:'颧骨拉升',31:'颧骨归位',32:'鼻子拉升',33:'鼻子归位',40:'张嘴',41:'闭嘴',42:'张合嘴三次',50:'上嘴唇提起（龇牙）',51:'上嘴唇归位',
       60:'下嘴唇下移',61:'下嘴唇归位',70:'嘴角后拉',71:'嘴角归位',72:'嘴角上拉',80:'模拟说话20秒',81:'停止说话并归位',82:'微笑',83:'微笑归位',84:'打哈欠14秒',85:'停止哈欠并归位',86:'惊讶6秒',87:'停止惊讶并归位',88:'大笑8秒',89:'停止大笑并归位',90:'查询协议版本',91:'查询运行状态',98:'停止后续动作',99:'面部整体归位'}

def targets_for(code,parameter=None):
    value=DEFAULTS.get(code,0) if parameter is None else float(parameter)
    x=round(value*10)
    if code in (17,18):return WINK_HOME.copy()
    if code in (84,85,86,87,88,89):return YAWN_HOME.copy()
    if code in (82,83):
        x=0 if code==83 else x
        cheek=(200*x+500)//1000;lift=(300*x+500)//1000;pull=(lift*4+5)//10
        return {13:cheek/10,15:(1800-cheek)/10,21:lift/10,22:pull/10,23:(1800-lift)/10,24:(1800-pull)/10}
    if code in (13,15):return {5 if code==13 else 6:x/10}
    if code in (14,16):return {5:84} if code==14 else {6:150}
    if code==20:
        inner=(INNER_BROW_MAX_X10*x+500)//1000;outer=(3*x+5)//10
        return {9:(1350-inner)/10,10:(300+inner)/10,11:(800-outer)/10,12:outer/10}
    if code==22:return {9:(1350-x)/10,10:(300+x)/10}
    if code==24:return {11:(800-x)/10,12:x/10}
    if code==30:return {13:x/10,15:(1800-x)/10}
    if code==40:return {7:x/10}
    if code in (70,72):
        minor=(x*4+5)//10
        lift,pull=(minor,x) if code==70 else (x,minor)
        return {21:lift/10,22:pull/10,23:(1800-lift)/10,24:(1800-pull)/10}
    return {10:{},11:{1:0,2:44,3:70,4:64},12:{1:62,2:67,3:28,4:35},21:{9:135,10:30,11:80,12:0},
      23:{9:135,10:30},25:{11:80,12:0},31:{13:0,15:180},32:{14:30,16:155},33:{14:0,16:180},
      41:{7:7.2},42:{7:7.2},50:{17:115,18:61.7,19:70},51:{17:85,18:95,19:90},60:{25:145,26:135,27:38},61:{25:90,26:175,27:5},
      71:{21:0,22:0,23:180,24:180},80:SPEECH_HOME,81:SPEECH_HOME,90:{},91:{},98:{},99:{c:v[1] for c,v in CHANNELS.items()}}[code].copy()

@dataclass(frozen=True)
class Action:
    code:object
    wire_code:int
    name:str
    group:str
    targets:dict
    reply:str
    start:str
    timeout_ms:int
    resources:frozenset
    @property
    def packet(self):return (command_text(self.code)+'\r\n').encode('ascii')

def get_action(value):
    code,param=parse_command(value)
    key=code if param is None else f'{code:02d},{number(param)}'
    group='眼睛' if code<20 else '眉毛' if code<30 else '颧骨与鼻子' if code<40 else '嘴部' if code<70 else '嘴角' if code<80 else '微表情' if code<90 else '系统'
    targets=targets_for(code,param)
    resources=set(targets)
    if code in (10,11,12):resources={1,2,3,4}
    if 20<=code<=25:resources={9,10,11,12}
    if code in (17,18,84,85,86,87,88,89):resources=set(CHANNELS)
    if code in (90,91,98):resources={'system'}
    tail='' if param is None else ' '+number(param)
    name=NAMES[code]+(' '+number(param)+('%' if code in (20,82) else '°') if param is not None else '')
    if key=='30,15':name='颧骨轻笑15°'
    reply=PROTOCOL_INFO if code==90 else '91 STATUS STATE=IDLE ACTIVE=-' if code==91 else f'{code:02d} DONE{tail}'
    start='' if code in (90,91) else f'{code:02d} ACK{tail}'
    return Action(key,code,name,group,targets,reply,start,
                  6000 if code==17 else 11000 if code==88 else 9000 if code==86 else 17000 if code==84 else 23000 if code==80 else 15000 if code==42 else 4000,frozenset(resources))

ACTIONS={c:get_action(c) for c in COMMAND_CODES}

def validate_group(commands):
    if not isinstance(commands,list) or not 1<=len(commands)<=8:raise ValueError('每组需要1～8个动作。')
    used=set();result=[]
    for cmd in commands:
        if type(cmd) not in (int,str):raise ValueError('动作编号必须是两位编号或带参数的指令文本。')
        a=get_action(cmd)
        if a.wire_code in (90,91,98) and len(commands)!=1:raise ValueError('系统查询和停止指令需单独执行。')
        if used & a.resources:raise ValueError('同组动作控制区域冲突，请分成不同组。')
        used.update(a.resources);result.append(a.code)
    return result

def validate_steps(steps):
    if not isinstance(steps,list) or not 1<=len(steps)<=100:raise ValueError('动作序列需要1～100组。')
    checked=[]
    for step in steps:
        if not isinstance(step,dict) or set(step) not in ({'command','hold_ms'},{'commands','hold_ms'}):raise ValueError('每组需要commands和hold_ms。')
        commands=validate_group([step['command']] if 'command' in step else step['commands'])
        hold=step['hold_ms']
        if type(hold) is not int or not 0<=hold<=60000:raise ValueError('组后保持时间应为0～60000毫秒。')
        checked.append({'commands':commands,'hold_ms':hold})
    return checked

OLD_TO_NEW={1:10,2:30,3:31,4:32,5:33,6:41,7:40,8:42,10:20,11:21,13:22,14:23,15:12,16:11,17:24,18:25,19:50,20:51,22:70,23:71,24:60,25:61,26:'30,15',27:31}
def decode_sequence(raw):
    if len(raw)>65536:raise ValueError('序列文件不能超过64KB。')
    data=json.loads(raw)
    if not isinstance(data,dict):raise ValueError('不是有效动作序列文件。')
    fmt=data.get('format')
    if fmt=='robot-face-sequence-v3':
        if data.get('protocol')!=2:raise ValueError('序列协议版本不匹配。')
        return validate_steps(data.get('steps'))
    if fmt not in ('robot-face-sequence-v1','robot-face-sequence-v2'):raise ValueError('不支持的序列文件版本。')
    migrated=[]
    for step in data.get('steps',[]):
        if not isinstance(step,dict) or set(step) not in ({'command','hold_ms'},{'commands','hold_ms'}):raise ValueError('旧序列结构无效。')
        old=step['commands'] if 'commands' in step else [step['command']]
        if not isinstance(old,list) or any(type(c) is not int or c not in OLD_TO_NEW for c in old):
            raise ValueError('旧序列含已移除动作（如皱眉12）或未知编号，需手动调整。')
        group=[OLD_TO_NEW[c] for c in old]
        if not 1<=len(group)<=8:raise ValueError('旧序列每组需要1～8个动作。')
        used=set()
        for cmd in group:
            a=get_action(cmd);channels=set(a.targets) if a.wire_code!=10 else {1,2,3,4}
            if channels & used:raise ValueError('旧序列同组动作控制区域冲突，需手动调整。')
            used.update(channels)
        # Old inner+outer brow actions used immediate poses. Serialize now when they share the smooth controller.
        try:migrated.append({'commands':validate_group(group),'hold_ms':step['hold_ms']})
        except ValueError:
            for i,c in enumerate(group):migrated.append({'commands':[c],'hold_ms':step['hold_ms'] if i==len(group)-1 else 0})
    return validate_steps(migrated)

def encode_sequence(steps):return json.dumps({'format':'robot-face-sequence-v3','protocol':2,'steps':validate_steps(steps)},ensure_ascii=False,indent=2)

class LineBuffer:
    def __init__(self):self.pending=bytearray()
    def feed(self,data):
        self.pending.extend(data)
        if len(self.pending)>16384:self.pending.clear();raise ValueError('串口数据过长，请检查端口和波特率。')
        result=[]
        while b'\n' in self.pending:
            line,_,self.pending=self.pending.partition(b'\n')
            line=bytes(line).decode('ascii',errors='replace').strip()
            if line:result.append(line)
        return result
