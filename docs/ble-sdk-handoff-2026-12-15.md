> 2026-12-15 集成说明：以下为历史中继及快照记录。默认固件只提供诊断通道。current_bridge.py 需要 CONFIG_VELAPET_LEGACY_BLE_RELAY，BLE Sync v1 使用 CONFIG_VELAPET_AI_BLE_CHAT 和 Web 中继。两者不能混用。

# VelaPet 手表聊天联调交接 · 2026-12-15

给组员三、四。本轮只验证 Windows 中继固定回复，ESP-01S 保持未接线。压缩包包含本次可构建的产品源码快照、板型配置、SDK 获取与校验脚本、Windows 中继。SDK 和工具链通过网络安装。请单独解压到短、无空格的路径，不要覆盖自己的工作树。产品基点 db10486e2d84caf411eaad48293921a7b89bf6b4，包含未提交修改，仅检出该提交无法复现。无烧录包。

## 1. 锁定环境

Windows PowerShell 7、Git、PATH 中的 Python 3.13.5。实测 SCons 4.10.1、arm-none-eabi-gcc 14.2.1、sftool 0.1.16。使用 SiFli SDK release/v2.4 的 2.4.6-25-gce2001468。完整哈希见 sdk.lock。SDK 原始 gitlink 是 74a0e8c9，脚本会单独检出蓝牙 875da6be，父仓库显示子模块变化属预期。不要再执行默认 submodule update。

在包根目录新开 pwsh。以下示例用包的同级新目录，已安装时改用自己的目录并跳过 -Clone 和 install.ps1。

```powershell
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $PWD.Path
$env:SIFLI_SDK_ROOT = Join-Path $base 'sifli-sdk-ce2001468'
$env:SIFLI_SDK_TOOLS_PATH = Join-Path $base 'sifli-tools-24'
$env:SIFLI_BOOTSTRAP_PYTHON = (Get-Command python.exe).Source
.\scripts\verify-sdk-lock.ps1 -SdkRoot $env:SIFLI_SDK_ROOT -Clone
& "$env:SIFLI_SDK_ROOT\install.ps1"
.\scripts\verify-sdk-lock.ps1 -SdkRoot $env:SIFLI_SDK_ROOT
.\scripts\doctor.ps1
.\scripts\build.ps1 -Jobs 12
```

新终端需重设上述环境变量，也可把三个变量的本机赋值写入仅本地使用的 .env.local.ps1。校验只检查两个 HEAD 和受跟踪文件，不检查未跟踪文件。已在已有 SDK 上核验和全新构建，未从公网重装。若工具安装拉到其他版本，先核对版本再比较结果。

config/project.psd1 指定 SF32LB52、sf32lb52-lchspi-ulp、hcpu，project/proj.conf 开启 BLUETOOTH、BT_CON_NUM_CUSTOMIZE、CFG_MAX_BT_ACL_NUM=2、AUDIO、AUDIO_PATH_USING_HCPU。src/SConscript 保留 VELAPET_UI_SKIN_IMAGES=1 和 VELAPET_UI_POSE_FRAMES=1。构建脚本在 project 下调用 scons --board=sf32lb52-lchspi-ulp -j12。输出 project/build_sf32lb52-lchspi-ulp_hcpu，实测 main.bin 3,768,784 字节。SDK 有 Python 转义、系统调用桩和链接入口警告，未验证本次产物启动。

## 2. 单次固定回复

本快照没有 VELAPET_AI_BLE_CHAT 宏，src/services/ble_service.c 已注册 20 字节 AI 特征 03000000-0000-0000-0074-6550616c6556，main.map 包含 ble_ai_test。先检查在板固件。关闭其他连接和串口语音轮询，避免争抢请求。以下占位符按现场替换。

```powershell
.\scripts\ports.ps1
.\scripts\serial-command.ps1 -Port COMx -Command ble_test
python -m venv .ble-venv
$py = '.\.ble-venv\Scripts\python.exe'
& $py -m pip install -r host/ble-ai-bridge/requirements.txt
& $py host/ble-ai-bridge/current_bridge.py --self-test
& $py scripts/ble-scan.py --seconds 15 --name VelaPet-BLE
& $py host/ble-ai-bridge/current_bridge.py --address '<本次扫描地址>' --fixed-reply --once
```

看到 CONNECTED 后，在另一终端再查 ble_test 确认 connected=1。用手表聊天页发送一次问候，或单独执行以下诊断。

```powershell
.\scripts\serial-command.ps1 -Port COMx -Command ble_ai_test -ReadSeconds 8
```

期待中继 REQUEST 和同序号 DELIVERED source=fixed_test bytes=6，板端 [ble-ai] result=PASS，聊天页人工确认 BLE OK。仅有 4 字节诊断特征时停止。--once 在处理一条请求后退出，等待或重连时可按 Ctrl+C 结束。固定模式不请求后端，无需密钥，完成帧标为本地来源。此轮不证明联网或模型可用。

## 3. 网络组件单独验证

本次 HCPU 输出的 .config 中 RT_USING_SAL、RT_USING_AT、RT_USING_LWIP、PKG_USING_WEBCLIENT、PKG_USING_MBEDTLS、PKG_USING_CJSON 全部关闭。SAL 无后端。建议在另一个解压副本用 scripts/menuconfig.ps1 单独选定网络栈和包，运行 scripts/build.ps1，再检查生成的 .config、实际编译对象和 main.map。若需证明接口可链接，应从测试入口引用所需 API。未做这三项组件的启用构建或网络实测。

## 4. 声库参考

2026-11-03 用户确认 SPK 接 8 Ω 扬声器，最终 1.5 秒测试音清晰、音量合适。当前接线未复核，蜂鸣器无验证记录。见 src/diagnostics/speaker_test.c，audio_open2(AUDIO_TYPE_LOCAL_MUSIC, AUDIO_TX, …, AUDIO_DEVICE_SPEAKER) → audio_write → audio_close。已测有符号 16 位单声道 PCM、16 kHz，建议导出裸 PCM S16LE，每秒 32,000 字节，10 条各 1 秒约 312.5 KiB。16 KiB 是播放缓冲。WAV 容器、MP3 解码及其他采样率未验收。ptab.h 的 HCPU 代码区 8 MiB、FS 区 4 MiB，未核实文件系统可用空间或划拨声库配额。建议先做短样音。
