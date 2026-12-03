# 1 男版上位机

- 软件：2026.11.14.2；配套男版 2pwm 固件：`FW=20261114.2`。
- [Windows 64 位便携包](维聚机器人表情调试台_2026.11.14.2_Windows64位_免安装.zip)。解压整个 ZIP 后运行 `WeijuFaceWorkbench.exe`，保留旁边的 `_internal` 目录。
- [源码](源码/) 和 [协议表](协议.xlsx) 分别用于开发和查询控制目标。启动默认是演示模式；连接实际机器时选择对应串口，等待软件确认固件版本。
- SHA-256：`c790db7b81616cb1f8bd413b67258d6c3912e62d309c9d959d1b624abc7d1e6b`。

源码运行：在 Windows 64 位 Python 3.12 环境中进入 `源码` 目录，安装 `requirements.txt`，再执行 `python app.py`。重新打包可在同一目录执行 `pyinstaller --clean --noconfirm WeijuFaceWorkbench.spec`。包内已经包含 Python、Qt 和相机 SDK 运行库；换电脑使用时无需另装 Python。控制板未识别时需安装 CH340 串口驱动。

男版软件只对应男版角度。男版固件工程见仓库 [`1-固件/男版/2pwm`](../../1-固件/男版/2pwm/)。
