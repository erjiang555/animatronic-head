# -*- mode: python ; coding: utf-8 -*-
a = Analysis(['app.py'], pathex=['.'], binaries=[],
    datas=[('assets', 'assets'), ('vendor/orbbec', 'vendor/orbbec')],
    hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False, optimize=0)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='WeijuFaceWorkbench',
    icon='assets/app-icon.ico', debug=False, bootloader_ignore_signals=False,
    strip=False, upx=False, console=False, disable_windowed_traceback=False,
    version='version-info.txt')
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='WeijuFaceWorkbench')
