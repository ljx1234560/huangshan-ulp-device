# VelaPet 表宠语音

电脑端用 Kokoro v1.1-zh 朗读聊天返回的文本，支持普通话和英文混读。下载模型后，语音合成在电脑上完成，无需语音 API 密钥。用户主动点「朗读回复」才播放，生成和播放都在后台线程。切换皮肤配色继续使用同一只宠物的声音。

| 宠物 | Kokoro 音色编号 | 语速倍率 | 选音方向 |
| --- | --- | --- | --- |
| 星云猫 `nova-cat` | 8 | 0.95 | 轻柔、平静 |
| 奶油犬 `biscuit-dog` | 59 | 1.10 | 明快、有活力 |
| 薄荷兔 `mint-rabbit` | 14 | 0.90 | 慢一点、有耐心 |

## 在 Windows 电脑上试用

在仓库根目录执行。沿用 AI 后端的隔离 Python 环境，语音依赖按需安装。模型包约 140 MiB，解包后放在本地测试目录。

```powershell
$py = '.\test-results\ai-backend-venv-host\Scripts\python.exe'
$ttsLab = Join-Path $PWD 'test-results\pet-voice-lab'
New-Item -ItemType Directory -Force $ttsLab | Out-Null
& $py -m pip install -r .\host\ai-backend\requirements-tts.txt
$archive = Join-Path $ttsLab 'kokoro-int8-multi-lang-v1_1.tar.bz2'
curl.exe --fail --location --output $archive 'https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_1.tar.bz2'
if ($LASTEXITCODE -ne 0) { throw 'Model download failed' }
if ((Get-FileHash $archive).Hash -ne '259C9C8BC906D6078E4E0570421885DABB68B539C2F970FCBB890A58EEAF3E9C') { throw 'Model SHA-256 mismatch' }
tar -xf $archive -C $ttsLab
```

模型放在别处时，用 `VELAPET_TTS_MODEL_DIR` 指向解包后的模型目录。音色编号见 [Sherpa-ONNX 模型与音色表](https://k2-fsa.github.io/sherpa/onnx/tts/all/Chinese-English/kokoro-multi-lang-v1_1.html)，模型来源见 [Kokoro v1.1-zh](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh)。

按 [AI 后端说明](../host/ai-backend/README.md) 创建环境和启动本地后端。在另一个 PowerShell 用同一环境运行 `host/ai-backend/tools/desktop_demo.py`。在窗口填入本地后端地址和设备 Token，选择宠物、发一条消息，收到回复后点「朗读回复」。按钮使用发送请求时选中的宠物，全程保留文字回复。

运行 `& $py .\host\ai-backend\tools\desktop_smoke.py --voice` 可用临时回环后端验证聊天回复、WAV 数据和板端 PCM。测试使用本地降级回复，并在系统播放入口捕获 WAV 验证格式。用耳机或电脑扬声器试听可直接点击 Demo 按钮。

也可以不用打开 Demo，直接把一段回复导出成 WAV。输出路径需使用新文件名。

```powershell
& $py .\host\ai-backend\tools\pet_voice.py --pet nova-cat --text '今天辛苦啦。想歇一会儿的话，我陪你。' --output .\assets\generated\pet-voices\reply.wav
```

试听 WAV 为 24 kHz、16 位、单声道 PCM。电脑端每次接受最多 500 个文本字符，聊天演示仍按现有聊天接口的回复长度运行。语音内容与当前聊天走的是同一条文字回复，可用于本地兜底和模型回复。

## 手表播放对接

按组员一 2026-12-15 的交接，板端试播格式为 16 kHz、16 位有符号小端、单声道裸 PCM。导出时指定 `--format pcm`。

```powershell
& $py .\host\ai-backend\tools\pet_voice.py --pet mint-rabbit --text '你好呀。' --format pcm --output .\assets\generated\pet-voices\board-test.pcm
```

PCM 每秒 32,000 字节。业务播放复用组员二分支的 `ui_audio`。它通过 `audio_open(AUDIO_TYPE_LOCAL_MUSIC, AUDIO_TX, ...)` 创建播放客户端，设置 16 kHz、16 位、单声道，从播放线程和缓存回调分块调用 `audio_write()`，结束后调用 `audio_close()`。[组员二的 ui_audio 实现](https://github.com/ljx1234560/huangshan-ulp-device/blob/239ce95f7ceb901fc2d5bcf7e9f62b193d900541/src/ui/ui_audio.c#L79-L123)

锁定的 SiFli SDK `ce2001468` 同时提供以下两个接口，两者共用 `audio_client_init()`。[SDK 接口声明](https://github.com/OpenSiFli/SiFli-SDK/blob/ce2001468f18c5b844efabc12566c8d8a241dd15/middleware/audio/include/audio_server.h#L174-L190) · [SDK 实现](https://github.com/OpenSiFli/SiFli-SDK/blob/ce2001468f18c5b844efabc12566c8d8a241dd15/middleware/audio/audio_manager/audio_server.c#L3566-L3592)

| 用途 | 接口 | 播放设备 |
| --- | --- | --- |
| `ui_audio` 业务播报 | `audio_open()` | 本地音乐 TX 沿用 SDK 路由。SDK 初始化时默认使用板载扬声器 |
| `speaker_test` 硬件诊断 | `audio_open2(..., AUDIO_DEVICE_SPEAKER)` | 显式指定板载扬声器 |

验收包 `README.md` 中的 `audio_open2()` 是 `speaker_test` 的诊断示例。该诊断使用 16 KiB 缓冲，组员二的 `ui_audio` 使用自身的缓存设置。送播指针按 `audio_write()` 实际写入的字节数推进，返回 0 时等待下一次可写机会。自然播完时留出尾部缓存的播放时间，再关闭客户端。[扬声器诊断](../src/diagnostics/speaker_test.c#L20-L76) · [SDK 写入行为](https://github.com/OpenSiFli/SiFli-SDK/blob/ce2001468f18c5b844efabc12566c8d8a241dd15/middleware/audio/audio_manager/audio_server.c#L3594-L3641)

`ui_audio_play(voice_id)` 当前按编号播放内置 PCM。固定回复可以放进现有音频表验收。在线回复由电脑生成同规格 PCM 后，设备仍需接收数据并交给同一条播放线程，缓冲区应保留到播放结束或取消。动态数据接入和真机播放单独验收。[ui_audio 对外接口](https://github.com/ljx1234560/huangshan-ulp-device/blob/239ce95f7ceb901fc2d5bcf7e9f62b193d900541/src/ui/ui_audio.h#L25-L35)

## 固定回复声库验收包

[下载 VelaPet 声库 v0.1.0](https://github.com/36tar/huangshan-ulp-device/releases/download/pet-voice-acceptance-v0.1.0/VelaPet-pet-voice-acceptance.zip)。解压后可用 `preview.wav` 连听六条回复。板端先用 `pcm/greeting.pcm` 试播「你好呀，伏伏在这儿」，采用 16 kHz、16 位、单声道裸 PCM。

六条 PCM 合计约 382 KiB。包内 `README.md` 有台词表，`manifest.json` 记录文件校验值。已验证 PCM 与试听 WAV 的采样一致性。请回传试播的固件版本、是否听清整句、是否有截断或明显杂音。
