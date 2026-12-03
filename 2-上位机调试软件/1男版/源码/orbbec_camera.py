"""Orbbec SDK v2 color preview. The SDK is never opened at module import."""
import ctypes as C
import os
import time
from pathlib import Path
from threading import Lock
from PySide6.QtCore import QThread, Signal, QStandardPaths
from PySide6.QtGui import QImage

P,U,I = C.c_void_p,C.c_uint32,C.c_int
EP = C.POINTER(P)
SDK_DIR = Path(__file__).resolve().parent/'vendor'/'orbbec'


def choose_profile(profiles):
    supported=[p for p in profiles if p['format'] in (5,22,23) and p['fps']<=30]
    if not supported:
        raise RuntimeError('相机没有可用的 MJPEG / RGB 彩色模式。')
    return min(supported,key=lambda p:(p['format']!=5,abs(p['width']*p['height']-1280*720),-p['fps']))


def decode_color(data,fmt,width,height):
    if not 0<width<=8192 or not 0<height<=8192:
        raise ValueError('相机图像尺寸无效。')
    if fmt==5:
        image=QImage.fromData(data,'JPG')
    elif fmt in (22,23):
        if len(data)!=width*height*3:
            raise ValueError('RGB 图像长度与分辨率不匹配。')
        image=QImage(data,width,height,width*3,
                     QImage.Format.Format_RGB888 if fmt==22 else QImage.Format.Format_BGR888).copy()
    else:
        raise ValueError('不支持的彩色图像格式。')
    if image.isNull() or image.width()!=width or image.height()!=height:
        raise ValueError('彩色图像解码失败。')
    return image


class OrbbecSession:
    def __init__(self,sdk_dir=SDK_DIR):
        self.resources=[];self.started=False;self.pipeline=None;self.lib=None
        self.dll_directory=None;self.sdk_dir=Path(sdk_dir);self.info={}

    def call(self,name,result,args,*values):
        fn=getattr(self.lib,name);fn.argtypes=args+[EP];fn.restype=result
        error=P();answer=fn(*values,C.byref(error))
        if error:
            message=self.lib.ob_error_get_message(error).decode('utf-8','replace')
            self.lib.ob_delete_error(error)
            raise RuntimeError(f'{name}: {message}')
        return answer

    def keep(self,create,delete,args,*values):
        resource=self.call(create,P,args,*values)
        if not resource:raise RuntimeError(f'{create}: 未返回有效资源')
        self.resources.append((delete,resource));return resource

    def open(self):
        dll=self.sdk_dir/'OrbbecSDK.dll'
        if not dll.exists():raise RuntimeError('未找到奥比中光 SDK，请保留完整程序文件夹。')
        self.dll_directory=os.add_dll_directory(str(self.sdk_dir))
        self.lib=C.CDLL(str(dll))
        self.lib.ob_error_get_message.argtypes=[P];self.lib.ob_error_get_message.restype=C.c_char_p
        self.lib.ob_delete_error.argtypes=[P];self.lib.ob_delete_error.restype=None
        self.call('ob_set_logger_severity',None,[I],3)
        logdir=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'camera-logs'
        logdir.mkdir(parents=True,exist_ok=True)
        self.call('ob_set_logger_to_file',None,[I,C.c_char_p],3,str(logdir).encode('utf-8'))
        self.call('ob_set_extensions_directory',None,[C.c_char_p],str(self.sdk_dir/'extensions').encode('utf-8'))
        context=self.keep('ob_create_context_with_config','ob_delete_context',[C.c_char_p],str(self.sdk_dir/'OrbbecSDKConfig.xml').encode('utf-8'))
        devices=self.keep('ob_query_device_list','ob_delete_device_list',[P],context)
        count=self.call('ob_device_list_get_count',U,[P],devices)
        if not count:raise RuntimeError('未检测到奥比中光相机，请检查 USB、供电和相机占用。')
        candidates=[]
        for index in range(count):
            name=self.call('ob_device_list_get_device_name',C.c_char_p,[P,U],devices,index).decode('utf-8','replace')
            serial=self.call('ob_device_list_get_device_serial_number',C.c_char_p,[P,U],devices,index).decode('utf-8','replace')
            candidates.append((index,name,serial))
        index,name,serial=next((p for p in candidates if 'femto bolt' in p[1].lower()),candidates[0])
        device=self.keep('ob_device_list_get_device','ob_delete_device',[P,U],devices,index)
        self.pipeline=self.keep('ob_create_pipeline_with_device','ob_delete_pipeline',[P],device)
        profiles=self.keep('ob_pipeline_get_stream_profile_list','ob_delete_stream_profile_list',[P,I],self.pipeline,2)
        choices=[]
        for index in range(self.call('ob_stream_profile_list_get_count',U,[P],profiles)):
            profile=self.call('ob_stream_profile_list_get_profile',P,[P,I],profiles,index)
            try:
                choice={'index':index,'format':self.call('ob_stream_profile_get_format',I,[P],profile)}
                for key in ('width','height','fps'):
                    choice[key]=self.call('ob_video_stream_profile_get_'+key,U,[P],profile)
                choices.append(choice)
            finally:self.call('ob_delete_stream_profile',None,[P],profile)
        chosen=choose_profile(choices)
        profile=self.keep('ob_stream_profile_list_get_profile','ob_delete_stream_profile',[P,I],profiles,chosen['index'])
        config=self.keep('ob_create_config','ob_delete_config',[])
        self.call('ob_config_enable_stream_with_stream_profile',None,[P,P],config,profile)
        self.call('ob_pipeline_start_with_config',None,[P,P],self.pipeline,config)
        self.started=True;self.info={'name':name,'serial':serial,**chosen}
        return self.info

    def read(self):
        frameset=self.call('ob_pipeline_wait_for_frameset',P,[P,U],self.pipeline,500)
        if not frameset:return None
        frame=None
        try:
            frame=self.call('ob_frameset_get_color_frame',P,[P],frameset)
            if not frame:return None
            fmt=self.call('ob_frame_get_format',I,[P],frame)
            width=self.call('ob_video_frame_get_width',U,[P],frame)
            height=self.call('ob_video_frame_get_height',U,[P],frame)
            size=self.call('ob_frame_get_data_size',U,[P],frame)
            if not 0<size<=64*1024*1024:raise RuntimeError('图像数据长度无效。')
            data=C.string_at(self.call('ob_frame_get_data',P,[P],frame),size)
            return decode_color(data,fmt,width,height)
        finally:
            if frame:self.call('ob_delete_frame',None,[P],frame)
            self.call('ob_delete_frame',None,[P],frameset)

    def close(self):
        errors=[]
        if self.started:
            try:self.call('ob_pipeline_stop',None,[P],self.pipeline)
            except Exception as exc:errors.append(str(exc))
            self.started=False
        for name,resource in reversed(self.resources):
            try:self.call(name,None,[P],resource)
            except Exception as exc:errors.append(str(exc))
        self.resources.clear()
        if self.dll_directory:self.dll_directory.close();self.dll_directory=None
        return errors


class CameraWorker(QThread):
    connected=Signal(object)
    problem=Signal(str)

    def __init__(self,parent=None,session_factory=OrbbecSession):
        super().__init__(parent);self.session_factory=session_factory
        self.lock=Lock();self.latest=None;self.counter=0

    def take_latest(self):
        with self.lock:
            return self.latest

    def run(self):
        session=self.session_factory()
        try:
            info=session.open()
            if self.isInterruptionRequested():return
            self.connected.emit(info);last=time.monotonic()
            while not self.isInterruptionRequested():
                image=session.read()
                if image is None:
                    if time.monotonic()-last>6:
                        raise RuntimeError('相机超过6秒没有图像，请检查连接或其他程序占用。')
                    continue
                last=time.monotonic()
                with self.lock:
                    self.counter+=1;self.latest=(self.counter,image,last)
        except Exception as exc:
            if not self.isInterruptionRequested():self.problem.emit(str(exc))
        finally:
            session.close()
