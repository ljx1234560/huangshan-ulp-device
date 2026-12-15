> 2026-12-15 集成说明：以下为历史中继及快照记录。默认固件只提供诊断通道。current_bridge.py 需要 CONFIG_VELAPET_LEGACY_BLE_RELAY，BLE Sync v1 使用 CONFIG_VELAPET_AI_BLE_CHAT 和 Web 中继。两者不能混用。

# VelaPet 蓝牙连接与 AI 通信

此文档针对产品仓库 `huangshan-ulp-device` 的 SF32LB52 / RT-Thread 固件。课程资料目录 `member_code` 的旧 MiMo 服务不是当前联调入口。

## 链路与边界

```text
手表 VelaPet-BLE（自定义 GATT）
    ↔ Windows 上的 Bleak 桥接程序
    ↔ 127.0.0.1:8000 的 host/ai-backend
    ↔ DeepSeek（密钥只在后端 .env）
```

这是开发机代手表访问 AI 的 **BLE 应用层中继**。手表没有因此获得 IP 地址；不要把它称为 Bluetooth PAN、手表直连互联网或 Wi-Fi。2026-10-27 的 `CHALLENGELOG.md` 记录过真实 BLE、DeepSeek、手表回复闭环。不同日期烧录的固件可能只有 4 字节诊断特征、另有 20 字节 AI 特征，或走串口后备通道；先核对当前镜像和特征，再选桥接程序。`host/ble-ai-bridge/bridge.py` 是早期 20 字节邮箱的历史程序，不能直接用于当前 4 字节诊断服务或 BLE Sync v1。

## 从板端确认当前连接

在仓库根目录的 PowerShell 中：

```powershell
.\scripts\ports.ps1
.\scripts\serial-command.ps1 -Port COMx -Command 'ble_test'
```

将 `COMx` 换成当天列出的 **USB-SERIAL CH340** 端口，不要猜测或使用 Windows 蓝牙虚拟串口。`powered=1 connected=1 advertising=0 name=VelaPet-BLE` 表示板端当前有 BLE 客户端连接；`connected=0` 表示当前未连接。`advertising=1` 仅是板端软件状态，不能证明电脑或手机能扫描到广播。2026-12-08 的 COMx 实测返回 `connected=1`，所以 Windows 设备管理器未列出 `VelaPet-BLE` 不能据此判定板子未连接。

要由本机新建连接，先退出占用 BLE 的桥接或手机客户端，再扫描：

```powershell
.\test-results\bleak-venv\Scripts\python.exe scripts\ble-scan.py --seconds 15 --name VelaPet-BLE
```

扫描结果的地址必须取当天值。若 `NOT_FOUND`，用手机通用 BLE 扫描器交叉验证；板端 `connected=1` 时先确认连接它的客户端，不能要求它同时广播。历史记录曾出现板端显示广播但电脑与手机均扫描不到的情况，见 `CHALLENGELOG.md`；不要仅凭本机 PnP `OK` 或已配对列表下结论。

## 验证 AI 回复

先确认当前固件提供独立的 20 字节 AI 特征（`current_bridge.py` 使用的 UUID 为 `03000000-0000-0000-0074-6550616c6556`）。只有 4 字节诊断特征时，BLE 读写成功并不能完成 AI 聊天。配置产品后端的忽略文件 `host/ai-backend/.env`，使 `VELAPET_CHAT_PROVIDER=deepseek`；模型密钥只放后端。需要设备认证时，将对应设备 Token 通过桥接进程的 `VELAPET_DEVICE_TOKEN` 环境变量传入。

在两个 PowerShell 终端分别启动：

```powershell
.\test-results\ai-backend-venv-host\Scripts\python.exe host\ai-backend\run.py
```

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
.\test-results\bleak-venv\Scripts\python.exe host\ble-ai-bridge\current_bridge.py --address '<当天扫描到的地址>' --once
```

`/health` 只说明后端已启动及其配置，不能证明模型能回复。桥接应依次出现 `CONNECTED`、`REQUEST`、`DELIVERED`；`DELIVERED source=cloud` 说明后端返回云端回复，`source=local_fallback` 说明只拿到本地降级回复。还要在板端看到请求和结果 `PASS`，并在聊天页看到新回复。只看到 `ble_test connected=1`、后端 `/health` 或桥接 `CONNECTED`，都不足以确认 AI 全链路。`--once` 会在处理一条请求后退出。

语音试验还有 USB 串口后备路径：`host/local-asr/serial_watch.py --port COMx`。它曾完成真实转写、云端 AI 回复和手表显示，但该结果应记为**串口链路**，不能记为 BLE 联调成功；详情见 [语音输入记录](voice-input-2026-12-01.md)。

## 排查顺序

1. `scripts/ports.ps1` 是否找到 CH340；`ble_test` 是否报告 `powered=1`，以及当前是否已有客户端连接。
2. 无连接时由独立 BLE 扫描器发现 `VelaPet-BLE`，核对当天地址；发现失败时用手机交叉验证。
3. 核对固件实际 GATT 特征与所选桥接程序是否匹配；4 字节诊断、20 字节旧邮箱、独立 AI 特征和 BLE Sync v1 不能混用。
4. 检查产品后端 `127.0.0.1:8000/health`、桥接 `REQUEST`/`DELIVERED`、板端结果及 UI。若 `source=local_fallback`，再查产品后端的供应商配置与错误码。

不要用课程资料中旧 MiMo 后端的余额或模型错误，推断产品 DeepSeek 链路状态。
