# 12 月 22 日手表语音试验

本地集成基线为 `5fc9724`，包含前端 `9970091`、同步主线后的 `40e0515` 和桌面朗读 `990398f`。板型为 `sf32lb52-lchspi-ulp`，HCPU，SDK 锁定在 `ce200146`。本次试验需要 20 字节开发中继，不能与 BLE Sync v1 同时使用。

## 已验证的范围

- `88f782d` 的问候试播回执为 `bytes=56412 padding=1188 drained=1 close=0`。用户确认整句清晰、无截断或杂音、音量合适，三种主页手势与语音对应，字幕同步，快速连点正常。
- **`69497b5` 长按松手抑制误单击，待真机复测。** 后续镜像已包含该修复，尚未单独验收松手行为。按住直到欢呼出现，只松手并等待至少一秒，核对仅出现一次长按事件、无额外单击或切音。再分别验证单击、双击仍可触发。
- 集成分支已合并 `9ea30f9` 和 `239ce95`。聊天辅助函数各保留一份前置声明。结合手表实况的语音与 AI 并发验收见[共享管理端说明](../host/web/docs/WEB_BLUETOOTH.md)。

## 构建与检查

1. 使用 [音库 v0.1.0 发布页](https://github.com/36tar/huangshan-ulp-device/releases/tag/pet-voice-acceptance-v0.1.0) 的原始 ZIP，放到 `test-results/`。编译前按仓库指南准备本机环境并执行 `scripts/doctor.ps1`。音库不入库。
2. 仅在试验配置中启用 `CONFIG_VELAPET_LEGACY_BLE_RELAY=y`。确认生成的 `.config` 同时有 `CONFIG_AUDIO=y`、`CONFIG_AUDIO_USING_MANAGER=y` 与 `CONFIG_AUDIO_PATH_USING_HCPU=y`，保留两个图像开关。
3. 在仓库根目录执行以下 PowerShell 命令，任一检查失败即停止。

```powershell
python tests/hardware-in-loop/prepare_greeting.py test-results/VelaPet-pet-voice-acceptance.zip
node scripts/test-frame-durations.js
node scripts/test-talk-audio.js
gcc -std=c99 -Wall -Wextra -Werror -Itools/stub -Isrc/services src/services/pcm_playback.c tests/unit/test_pcm_playback.c -o test-results/pcm-test.exe
.\test-results\pcm-test.exe
$env:VELAPET_GREETING_TEST = '1'
try { .\scripts\build.ps1 -Jobs 12 } finally { Remove-Item Env:VELAPET_GREETING_TEST }
```

生成器核对压缩包散列、六条 PCM 清单及配对 WAV 的音频数据，只生成问候的字节数组。未启用实验环境变量时不包含试播命令。13 条前端台词独立保留。在线聊天展示模型文本，当前仅完全离线的预设聊天分支使用录音。桌面朗读见[表宠语音](pet-voice.md)。

## 板端验收

先停中继，确认供电、跳线、扬声器和 USB，再枚举 CH340。按仓库指南核对恢复镜像后，用 `scripts/flash-main-trial.ps1 -Port COMx -Confirm` 备份和校验主程序。不要与其他持有串口的客户端并行。

- 查看 `ble_test`、`ui_status` 和 `help`。在设备空闲且听音人员准备好后，执行一次 `scripts/serial-command.ps1 -Port COMx -Command greeting_test -ReadSeconds 6`。原始文件为 16 kHz 单声道 S16LE，56,412 字节，约 1.76 秒。锁定 SDK 的此播放模式每次取 1,600 字节，不足一块时不消费尾部数据。发送端另补 1,188 字节静音，原文件不变。
- 记录 `bytes=56412 padding=1188 drained=1 close=0` 和人工听感。检查「你好呀，伏伏在这儿！」首尾、杂音和音量。串口不能代替听感。
- 请组员二核对单击爱心、双击跳舞、长按星星雨与对应字幕和声音，连点后只应保留最新请求。停顿超过 3.2 秒再点一次并切页，检查气泡消失和重建。请硬件线复核缓存与 DMA 配置。
- 退出串口工具后恢复中继，核实 20 字节读取和语音握手。在 AI 页手动确认转写并发送，分别核对云端来源、板端回执与屏幕回复。
