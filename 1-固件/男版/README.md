# 男版固件

本目录收录男版仿真人头的 [2pwm 工程](2pwm/)。

- 导入日期：2026-12-02。
- 主控：STM32F103RCT6，Keil 目标设备为 `STM32F103RC`。
- 舵机驱动：PCA9685。
- 工程文件：`2pwm/PCA9685_CH15_Test.uvprojx`。
- Keil 目标名：`PCA9685_CH15_Test`。
- 代码中的协议版本为 `2`，固件版本标识为 `20261114.2`。

## 工程内容

| 路径 | 内容 |
| --- | --- |
| `2pwm/Core/` | 控制程序、通信协议和 PCA9685 驱动封装 |
| `2pwm/Drivers/` | CMSIS 与 STM32 HAL 驱动，保留原许可证 |
| `2pwm/Startup/` | STM32 启动文件 |
| `2pwm/Tests/` | 原有仿真与协议验证脚本 |
| `2pwm/Objects/` | 导入时已有的 HEX、BIN 和 AXF 固件文件 |
| `2pwm/*.md` | 原有协议、动作说明及历史变更记录 |

## 构建

使用 Keil uVision 5 / ARMCC 5 打开工程，或在 `2pwm` 目录执行原有构建脚本：

```powershell
.\build.ps1 -KeilRoot 'D:\Program Files\Keil_v5'
```

也可使用顺序编译脚本 `build_serial.ps1`。根据本机安装位置调整 `-KeilRoot`。构建输出位于 `Objects` 目录；构建脚本不执行硬件烧录。

## 导入说明

源码、工程、文档、测试脚本与保留的固件文件按原文件复制并校验 SHA-256，未重新编译或进行硬件验证。原有文档包含历史参数，具体行为以对应版本源码为准。

编译中间文件、生成的列表和日志、Python 缓存及 Keil 个人界面配置不纳入版本管理。

导入时的固件文件 SHA-256：

```text
41F0209597C49B7B995B2633583B86D2083762CA4F9FA299F257B833AE2B2A5C  PCA9685_CH15_Test.hex
322C69ACFCA50AD7F973DC191B61A49228ACD0A4D70671911CE37810EDF2E9EB  PCA9685_CH15_Test.bin
A4C53FDF676EECBDDA23913508BB28EF23B18B84FF75BA7E0C7A482CE6897DD3  PCA9685_CH15_Test.axf
```
