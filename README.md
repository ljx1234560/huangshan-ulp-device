# Huangshan ULP Device

[VelaPet 进度与构建模式](docs/project-progress.md) · [开发日志](CHALLENGELOG.md) · [BLE Sync v1 联调](docs/watch-ble-lab.md)

立创·黄山派 SF32LB52-ULP 的产品级软硬件开发仓库。仓库以 `sf32lb52-lchspi-ulp` 为唯一默认目标板，覆盖固件、硬件版本、机械结构、生产资料和硬件在环测试。

## 本机开发环境

- SDK 与板型版本见 [sdk.lock](sdk.lock)。
- 调试串口：1,000,000 baud

机器路径保存在被 Git 忽略的 `.env.local.ps1` 中。团队成员可复制 `.env.example.ps1` 并按自己的电脑修改。

## 快速开始

在 PowerShell 中运行：

```powershell
 # 在本仓库根目录运行，COMx 替换为实际识别的 CH340 串口。

# 检查 SDK、工具链和串口
.\scripts\doctor.ps1

# 编译黄山派固件
.\scripts\build.ps1

# 查看可用串口
.\scripts\ports.ps1

# 烧录；必须明确目标串口，脚本还会要求确认
.\scripts\flash.ps1 -Port COMx

# 查看运行日志
.\scripts\serial-monitor.ps1 -Port COMx
```

如果需要在当前终端手工使用 `scons`、`sdk.py` 等命令，请点调用环境脚本：

```powershell
. .\scripts\env.ps1
```

## 目录职责

- `project/`：SCons、Kconfig 和固件构建配置。
- `src/`：产品固件源代码。
- `boards/`：未来自研 PCB 所需的项目级 BSP；当前直接使用 SDK 自带黄山派 BSP。
- `hardware/`：参考设计、自研 PCB、BOM 与生产文件。
- `mechanical/`：外壳和装配设计。
- `scripts/`：环境、构建、烧录、串口和自动检查。
- `tests/`：单元测试与硬件在环测试。
- `docs/`：架构、上电、测试和权限说明。
- `host/web/`：Vue 用户端与管理端、FastAPI 数据服务、Windows BLE 桥接及主机可测的同步协议候选代码；不直接修改设备权威状态。

默认固件集成六皮肤界面、离线聊天回复、BLE 诊断和音频测试。语音与联网中继按需单独开启，构建模式与验收边界见[项目进度](docs/project-progress.md)。
