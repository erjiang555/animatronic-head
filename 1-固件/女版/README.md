# 女版固件

本目录收录女版仿真人头的 [3pwm 工程](3pwm/)，位于 Git 主分支 `main`。

- 导入日期：2026-12-02。
- 主控：STM32F103RCT6，Keil 目标设备为 `STM32F103RC`。
- 舵机驱动：PCA9685。
- 工程文件：`3pwm/PCA9685_CH15_Test.uvprojx`。
- Keil 目标名：`PCA9685_CH15_Test`。
- 代码与现有 BIN 文件中的固件版本标识为 `20261203.2`，协议版本为 `2`。

## 女版参数

当前版本将下嘴唇中间 PWM25（第二块驱动板 `0x41` / CH8）的初始化与归位目标设为 95°，下移目标为 145°。详细参数见[当前校准说明](3pwm/女版PWM25统一95度_20261203.md)、[当前协议表](3pwm/女版协议_固件2026.12.03.2.xlsx)及源码。

## 工程内容

| 路径 | 内容 |
| --- | --- |
| `3pwm/Core/` | 控制程序、通信协议和 PCA9685 驱动封装 |
| `3pwm/Drivers/` | CMSIS 与 STM32 HAL 驱动，保留原许可证 |
| `3pwm/Startup/` | STM32 启动文件 |
| `3pwm/Tests/` | 原有仿真与协议验证脚本 |
| `3pwm/Objects/` | 导入时已有的 HEX、BIN 和 AXF 固件文件 |
| `3pwm/基线资料/` | 原有基线说明、协议表与校验记录 |
| `3pwm/烧录记录/` | 原有烧录日志、校验结果、备份与读回文件 |
| `3pwm/*.md`、`3pwm/*.txt`、`3pwm/*.xlsx` | 原有协议、女版工程说明及动作记录 |

## 构建

使用 Keil uVision 5 / ARMCC 5 打开工程，或在 `3pwm` 目录执行原有构建脚本：

```powershell
.\build.ps1 -KeilRoot 'D:\Program Files\Keil_v5'
```

也可使用顺序编译脚本 `build_serial.ps1`。根据本机安装位置调整 `-KeilRoot`。构建输出位于 `Objects` 目录；构建脚本不执行硬件烧录。

## 导入说明

最初导入 150 个原始文件时，逐一校验 SHA-256，并检查 Keil 工程引用的 22 个文件完整存在。下列哈希值是导入时的历史记录。当前 `20261203.2` 版本已重新编译和运行 ARM 仿真检查；开发板尚未烧录本版固件。

编译中间文件、生成的列表和日志、Python 缓存及 Keil 个人界面配置不纳入版本管理。原目录中的 `1应用软件` 为配套上位机运行包，未纳入本次固件导入；原始文档中指向该运行包的路径仅供参考。

最初导入时的固件文件 SHA-256：

```text
988EF3BA9C046290DAB89022C7616B169D597A12C7ECD2312824B1C15E61F0B1  PCA9685_CH15_Test.hex
CD6400FB933E6227ECA8F1ECCB827CFDEC41BB7B4FC2B297D14B5B3C6699175D  PCA9685_CH15_Test.bin
585FE749D8AE5CDA3E3BA2F3D360C159708DBAA42629B542C90C52D5AAF22E8E  PCA9685_CH15_Test.axf
```
