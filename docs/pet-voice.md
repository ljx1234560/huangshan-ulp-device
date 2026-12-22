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

PCM 每秒 32,000 字节。板端通过 `audio_open2`、`audio_write`、`audio_close` 分块送播，16 KiB 是播放缓冲，约可容纳半秒音频。4 MiB 是文件系统规划分区，声库可用额度还需实测。现有 BLE GATT 联调走文字固定回复，动态语音下发、读取和真机播放单独验收。

## 固定回复声库验收包

[下载 VelaPet 声库 v0.1.0](https://github.com/36tar/huangshan-ulp-device/releases/download/pet-voice-acceptance-v0.1.0/VelaPet-pet-voice-acceptance.zip)。解压后可用 `preview.wav` 连听六条回复。板端先用 `pcm/greeting.pcm` 试播「你好呀，伏伏在这儿」，采用 16 kHz、16 位、单声道裸 PCM。

六条 PCM 合计约 382 KiB。包内 `README.md` 有台词表，`manifest.json` 记录文件校验值。已验证 PCM 与试听 WAV 的采样一致性。请回传试播的固件版本、是否听清整句、是否有截断或明显杂音。
