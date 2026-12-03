# 2 女版上位机

- 软件：2026.12.03.2；配套女版 3pwm 固件：`FW=20261203.2`。
- [Windows 64 位便携包](女版面部表情调试台_2026.12.03.2_Windows_x64.zip)。解压整个 ZIP 后运行 `WeijuFaceWorkbench.exe`，保留旁边的 `_internal` 目录。
- [源码](源码/) 和 [协议表](协议.xlsx) 分别用于开发和查询控制目标。启动默认是演示模式；连接实际机器时选择对应串口，等待软件确认固件版本。
- SHA-256：`2e8f7cb4da8b94260977e828b67ebb701405243ab9bc4790559c9da99f91cbbd`。

女版下中嘴唇 PWM25 上电、归位及联动基准均为 95°，下移为 145°。源码运行：在 Windows 64 位 Python 3.12 环境中进入 `源码` 目录，安装 `requirements.txt`，再执行 `python app.py`。重新打包可在同一目录执行 `pyinstaller --clean --noconfirm WeijuFaceWorkbench.spec`。便携包已包含 Python、Qt 和相机 SDK 运行库；控制板未识别时需安装 CH340 串口驱动。

女版固件工程位于仓库 `codex/female-firmware` 分支的 `1-固件/女版/3pwm`。固件文件已更新，尚未烧录开发板。男版 2pwm 固件不能与这版女版角度混用。
