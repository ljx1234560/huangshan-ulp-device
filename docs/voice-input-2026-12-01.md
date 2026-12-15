> 集成版需单独启用 CONFIG_VELAPET_SERIAL_RELAY 或 CONFIG_VELAPET_LEGACY_BLE_RELAY。以下为原试验记录。

# 手表语音输入：调研与开发版实现

日期：2026-12-01。目标硬件：黄山派 SF32LB52、板载麦克风、CH340 调试串口和 BLE。当前实现是**有线开发版**；尚未声称脱离 USB 或在手表芯片上运行识别模型。

## 厂商方案与本项目选择

| 厂商或平台 | 已公开能力 | 对 VelaPet 的启发 |
| --- | --- | --- |
| [Apple Watch](https://support.apple.com/en-lamr/guide/watch/apdaf7837856/watchos) | 在文本输入位置点听写键，语音转成文字；[Apple 的功能列表](https://www.apple.com/watchos/feature-availability/)列出部分语言的设备端听写。 | 将语音作为聊天输入方式，先显示转写文字供用户确认。Apple 的设备端能力不能推断本板也能运行同类模型。 |
| [Galaxy Watch](https://www.samsung.com/us/support/answer/ANS10003362/) | 消息编辑页提供麦克风语音输入，并允许选择输入语言。 | 保留文字键盘和快捷消息，麦克风作为并列入口。 |
| [华为手表](https://consumer.huawei.com/en/support/content/en-us16018061/) | 手表支持语音转文字；公开说明该功能依赖配对的华为或兼容安卓手机。 | 对资源较紧的手表，配对设备承担识别是可行架构。 |
| [Wear OS](https://developer.android.com/training/wearables/user-input/voice) | 提供系统语音识别 Activity 供应用调用。 | 我们的 RT-Thread 固件没有 Wear OS 的系统识别 API，需要自建音频传输与识别服务。 |

现有板级录音链路能生成 16 kHz、单声道、16 位 PCM；3 秒约 96 KiB。开发机使用 [faster-whisper 的 CPU INT8 模式](https://github.com/SYSTRAN/faster-whisper)和本地缓存的 `base` 模型转写中文。选择短按录音、转写回显、用户确认发送，可限制采集窗口并避免识别错误直接触发 AI 请求。

## 已实现链路

1. 开发机先打开串口并通过 BLE 宣告接收端就绪。聊天页“语音”按钮仅在接收端就绪后启动独立 RT-Thread 录音线程，录制 3 秒。`asr_capture` 原有串口诊断命令仍可使用。
2. 开发机 `watch_voice.py` 监听串口 PCM 帧，核对长度及 FNV 校验，然后本地转写。
3. 转写文字经现有 20 字节 BLE AI 特征的帧类型 7/8 回传；类型 9 为接收端就绪，类型 10 为未识别语音或处理失败。设备仅在按下语音按钮后的 120 秒内接收结果，校验总字节数和 UTF-8，UI 线程取走并填入输入框。最多 240 字节，不自动发送。切离聊天页会丢弃待显示文本。
4. 脚本重连 BLE AI 桥接；用户确认文字后点“发送”，沿现有 `/api/v1/chat` 后端链路收取回复。模型密钥留在后端 `.env`。

这里的原始 PCM 仍走 **USB 串口**。正常路径用 BLE 回传文字；当 BLE 广播不可见时，`serial_watch.py` 通过同一串口完成接收端就绪、文字回填、用户确认后的 AI 请求和回复。现有 GATT 服务未做配对认证，仅适合受控开发环境，不能作为上线的私人语音通道。下一版应由配对手机或受信任伴随端接收有序 BLE 音频帧，并增加连接认证、丢帧检测、取消/超时与隐私提示；量测 BLE 吞吐、耗电及识别延迟后再决定 PCM、ADPCM 或其他编码。不要把 4 字节诊断特征当作网络。

## 运行及验收

先使用 `scripts/ports.ps1` 和 `scripts/ble-scan.py` 确认当天的 CH340 端口和 BLE 地址，确保本地 Whisper 模型已缓存。经板型、电源和恢复路径复核后，用以下脚本备份当前 8 MiB 主镜像分区，再仅烧录 `main.bin`；它保留高风险操作确认提示，不改 bootloader 或 Flash 表。`-WhatIf` 可先检查命令目标。

```powershell
.\scripts\flash-main-trial.ps1 -Port COMx -WhatIf
.\scripts\flash-main-trial.ps1 -Port COMx -Confirm
```

脚本会打印备份路径和 SHA-256；若需要恢复，用同一已核实的端口、同一 `0x12020000` 地址，执行 `sftool -p COMx -c SF32LB52 -m nor write_flash --verify '<备份文件绝对路径>@0x12020000'`。先核对备份确实为 8 MiB。随后启动本地 AI 后端，并确认其设备 Token 配置及环回监听，再运行：

```powershell
.\test-results\local-asr-venv\Scripts\python.exe -m pip install -r host\local-asr\requirements.txt
.\test-results\local-asr-venv\Scripts\python.exe host\local-asr\watch_voice.py --port COMx --address '<当天扫描到的地址>'
```

看到 `WATCH_VOICE state=READY` 后打开聊天页，点“语音”并说一句中文；等待 `result=DELIVERED` 和 `BLE_AI_CURRENT state=CONNECTED`，在手表上核对转写文本，点“发送”，检查回复气泡。无语音时应显示重试提示。脚本处理一次 AI 请求后退出。真实麦克风、转写准确度、UI 手感、BLE 重连和云端回复仍需在烧录后的板上逐项验证；构建通过不代替这些验收。

## 已完成的本地检查

- `scripts/doctor.ps1`：正常工具链环境通过。
- `python scripts/gen-pose-rgb565.py`：生成已验收的 17 帧资源。
- `scripts/build.ps1 -Jobs 8`：完整目标板构建通过；皮肤和姿态帧开关均为 1。
- `scripts/test-unit.ps1`：核心 5、服务 6、运动 7 例通过。
- `node scripts/test-frame-durations.js`：已验收前端帧节奏与素材一致性 33 例通过。
- 既有板录音 WAV：本地 ASR 输出非空 4 字；脚本载入与 BLE 文本帧检查通过。未把识别内容写进日志。

## 烧录准备复核（2026-12-01）

- `host/local-asr/tests/test_watch_voice.py`：模拟 96,000 字节串口 PCM、缺块拒绝、240 字节中文 BLE 文本、接收端握手到 AI 桥接移交，共 4 例通过。
- 本机已有的 3 秒板载录音和安静样本分别转写出 4 字、0 字；仅报告长度，不记录语音内容。样本在被忽略的 `test-results/` 内，不作为仓库交付。
- `scripts/test-ai-backend.ps1`：7 例通过；`scripts/test-unit.ps1`：5/6/7 例通过；前端帧检查 33 例通过。
- `scripts/flash-main-trial.ps1 -Port COMx -WhatIf`：识别唯一 CH340 端口、目标地址 `0x12020000`、8 MiB 分区及仅写主镜像的操作；未实际备份或烧录。正式执行前仍需复核当时端口及电源连接。
- 最终 `main.bin` 为 3,766,420 字节，SHA-256 `FAF6EA94A8933F04E6AAFAAAA19C8CAE68B7675DDCF9597173E98C94E7E53AE0`。后续若重新构建，先重新核对哈希。

## 2026-12-01 真机测试补充：串口后备通道

第一次烧录后，COMx 上的新固件 `ui_status` 与 `ble_test` 均回应，但电脑多次扫描不到 `VelaPet-BLE`，用户用手机 BLE 扫描也看不到。停止/重启广播、受控 RTS 复位以及按广播地址直接连接仍无效。该问题需单独排查无线电链路；不能把固件的 `advertising=1` 当作空中广播证据。

为继续验证手表麦克风到 AI 的主流程，增加 `voice_bridge` 串口命令及 `host/local-asr/serial_watch.py`。它使用同一条 CH340 线：电脑先发送 `ready`，用户在手表点“语音”，3 秒 PCM 经串口转写，分块文字回填输入框；用户点“发送”后，电脑读取 UI 请求、调用现有本地 AI 后端，并把回复分块回填。所有 UI 修改仍在 LVGL 线程消费桥接结果。运行命令：

```powershell
.\test-results\local-asr-venv\Scripts\python.exe host\local-asr\serial_watch.py --port COMx
```

该脚本默认持续等待下一次手表点按，按 Ctrl+C 才退出。2026-12-01 的真机第二次主镜像为 3,768,232 字节，SHA-256 `5B905E08650E97ADEB06125034F44380135301D53B8D4945B1C195D2E5971474`；烧录脚本先备份旧主区到 `releases/pre-voice-trial-20261201-164312-main-8MiB.bin`（8 MiB，SHA-256 `C3DBF44574BE2B6D850D03C6C486CE9E24C21C0D542B8F21D2A5EE54ACC647C4`），再只写入主镜像且验证成功。手表已触发一次真实录音，PCM 96,000 字节校验通过，转写的 2 字已回填；用户确认后串口桥接收到 `custom` 请求，云端回复已由固件接受。具体文字是否准确、回复气泡的目视效果仍由用户确认。

## 2026-12-01 自适应停录更新

用户已确认上述一次转写和回复气泡均正常。随后将固定 3 秒录音改为设备端能量判定：忽略麦克风启动前 100 毫秒，按 20 毫秒块计算平均绝对幅度；连续 100 毫秒高于阈值才认定开始说话，末尾持续 1.2 秒安静后停录。最长录 8 秒；5 秒未检测到说话则报无语音。PC 端接收上限同步扩为 256,000 字节，仍对完整 PCM 校验 FNV；无语音结果会返回手表重试提示。该规则仅用板上采样实测设定，环境噪声和轻声说话仍需真机校准。

`scripts/build.ps1 -Jobs 8`、7 个串口/BLE 协议测试通过。既有安静 WAV 不触发，既有语音 WAV 触发。第三次主镜像 3,768,504 字节，SHA-256 `1D78C02F8D72C6292A434F550BA882CA650430A0D2ABCD4420333D1429EEADCE`；在 COMx 先备份 8 MiB 主区到 `releases/pre-voice-trial-20261201-165817-main-8MiB.bin`（SHA-256 `7BADAD36D95FE890CDC02446999212A937EB1395266C12060E86F55AD18ADCC51`），再只烧录主镜像且工具校验成功。AI 后端与 `serial_watch.py` 已重新启动，等待用户说超过 3 秒的句子以验证实际停录时长和准确度。

空闲观察时发现电脑端旧的 120 秒等待按钮超时会退出，已改为持续待命并重新运行 7 个协议测试。此项只涉及电脑端脚本，无需再次烧录。未确认真实长句识别前，不把阈值视为最终校准。

随后真机点击暴露 256 KB 连续 PCM 缓冲区申请失败；改为 32 KB 环形缓冲区边录边传，串口仍逐块校验长度与 FNV。第一版流式输出又因 RT-Thread 控制台缓冲区默认 128 字节截断 64 字节音频帧，出现手表“语音处理失败”；已将 `CONFIG_RT_CONSOLEBUF_SIZE` 配为 256 并重建。单次 8 MiB 备份在末尾两次读超时且均未写 Flash，烧录脚本现改为两段各 4 MiB 读取、验证后合并。最终本轮主镜像 3,768,768 字节，SHA-256 `92169EFF3CE4F51231C040485873B66CFE665950E31592225880C5D59E1FA175`；完整备份 `releases/pre-voice-trial-20261201-172335-main-8MiB.bin` SHA-256 `6B002E2B4D81A77896341BEEE66DDC9AA495BB61BEA927C94914E64FFC80CF55`。主区写入与工具校验通过，聊天语音桥已恢复待命。该流式版本仍待用户再次讲话，不能先声称转写成功。

复测仍报告“语音处理失败”：约 4.56 秒音频的完整长度已上报，但主机只收到一个不完整分块。进一步检查 SDK 的 `rt_kprintf` 后发现实际经过 ULOG，独立的 `ULOG_LINE_BUF_SIZE` 仍为 128；这才是串口帧持续被截断的原因。将 `CONFIG_ULOG_LINE_BUF_SIZE` 同样设为 256 后重建。新主镜像 3,768,784 字节，SHA-256 `7A86E916636547B0D6B52CA90D8D9E97084FF80968B2487BCBD34006B14A4EA6`；两段备份合并镜像 `releases/pre-voice-trial-20261201-174023-main-8MiB.bin` SHA-256 `1F5975531F6528390CF7114A3FAEC0AA6C1FF8BB86B778FF79EDF009733985A3`。主区烧录与校验通过。

此版本首次真机录到 144,640 字节（约 4.52 秒），主机完整 FNV 校验通过并向手表回填 8 字；用户确认自己说的“你好呀，我是李通宇”与屏幕转写相同，随后点发送，云端 AI 回复成功送达。桥接恢复 READY。随后另一次采集 177,280 字节（约 5.54 秒）校验通过并回填 11 字；用户未在 120 秒内确认发送，桥接按设计记录 `SEND_TIMEOUT` 后恢复 READY。用户正在继续做稳定性测试，后续准确度仍以逐次原话和屏幕文字为准。
