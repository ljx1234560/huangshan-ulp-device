# BLE 动态语音回复 ai_audio_v1

本页规定 Windows 中继把 Kokoro 生成的 PCM 交给手表播放的线协议。线上格式为 **16,000 Hz、单声道、16 位有符号小端裸 PCM**。手表验证完整片段后，用已有播放线程调用 `pcm_playback_run()`。聊天文字仍通过 `CHAT_RESULT` 交付。[BLE Sync v1](BLE_SYNC_PROTOCOL.md) · [手表播放入口](../../../src/services/pcm_playback.h)

## 1. 服务与能力协商

- 本扩展使用 BLE Sync v1 的 Service、Control Write 和 Data Notify。启用 `CONFIG_VELAPET_AI_BLE_CHAT` 的实验构建由同一 Windows 连接和消息消费者处理聊天及语音。Control 写入使用有响应写入，Data 上继续接收 `CHAT_REQUEST`、`NACK` 和本文的状态回执。历史同步沿用独立运行模式。
- `PROTOCOL_INFO.capabilities` 同时含 `ai_chat_v1`、`ai_audio_v1` 才启用下发。该响应还提供 `maxAudioBytes`，取本次构建可安全独占的连续 PCM 缓冲容量，必须为偶数且在 2 至 320,000 字节内。固件有可用接收缓冲和播放入口时才宣告能力。320,000 是播放器 10 秒上限，实际容量由板端发布。
- 有效 Frame 长度 `F = min(ATT_MTU - 3, 设备 maxFrameSize, 中继当前每次 Write 可用长度, 182)`。本扩展要求 `F ≥ 82`，例如 MTU 185 且双方限幅为 182 时，`F=182`。能力或 MTU 条件不满足时，仅走已有文字通路。旧 20 字节实验中继按其现有路径运行。
- 握手完成后，从当前 `CHAT_REQUEST` 继承 `session_id`，`cursor` 固定为 `0`。支持本扩展的会话中，同步请求及聊天的普通 `sequence` 使用 `1..0x7fff`。Windows 为每条语音命令分配 `0x8000..0xffff` 内尚未使用的 `sequence`。状态回执沿用对应命令的序号。连接内语音序号耗尽后停止语音，下一次连接重新协商。用高低区间区分现有 `NACK` 所引用的聊天帧和语音帧。仅支持文字的旧连接沿用原分配规则。

## 2. 线格式及分片

同步帧主版本仍是 `1`，所有多字节值为 little-endian。继续使用 16 字节 Header、255 片上限，以及覆盖 Header 和当前片 payload 的 CRC-16/CCITT-FALSE。PCM 的偏移以 **字节**计，必须对齐 2 字节样本。`request_id` 是当前手表聊天记录的 u32 UI 请求编号。

| 类型 | 方向 | 逻辑消息 payload，以字段顺序为准 |
| --- | --- | --- |
| `0x31 AUDIO_BEGIN` | Windows → Control | `request_id:u32, pcm_bytes:u32, pcm_crc32:u32, format:u8`，共 13 字节。`format=1` 为本页规定格式 |
| `0x32 AUDIO_DATA` | Windows → Control | `request_id:u32, offset:u32, pcm:bytes`。PCM 字节数由重组完成后的 payload 长度减 8 得出 |
| `0x33 AUDIO_COMMIT` | Windows → Control | `request_id:u32`。声明已发送所有 PCM |
| `0x34 AUDIO_ABORT` | Windows → Control | `request_id:u32`。撤销同一请求的传输或播放 |
| `0xb1 AUDIO_STATUS` | 手表 Data Notify → Windows | `request_id:u32, next_offset:u32, for_type:u8, status:u8`，共 10 字节。`for_type` 是对应语音命令值 |

每片 payload 容量 `P = F - 18`。一条 `AUDIO_DATA` 的逻辑 payload 最多 1,024 字节，PCM 部分取不超过 `min(1016, 255 × P - 8)` 的最大偶数。Windows 发送连续的块，末块可以更短。`F=182` 时 `P=164`，一条满块消息为 7 个同步帧。接收端每次只为一个语音逻辑消息重组，仍受同步层 4 条／64 KiB 总上限约束。已验收的 PCM 片段存进独立、单份的 `maxAudioBytes` 缓冲。

BEGIN 校验 `format=1`，`pcm_bytes` 是正偶数且不超过已宣告的 `maxAudioBytes`。DATA 的偏移必须等于 `next_offset`，数据长度必须为正偶数且不超过 `pcm_bytes - next_offset`。先校验再拷贝，设备不保留偏移有空洞的块。COMMIT 校验成功的每个当前请求只入队一次。

`pcm_crc32` 是整段原始 PCM 的 **CRC-32/ISO-HDLC**，等于 Python `zlib.crc32(pcm) & 0xffffffff`。接收端只把已验证帧且完整重组的消息交给语音状态机。帧校验通过并写完所有块后，设备仍在 `AUDIO_COMMIT` 校验总字节数及 CRC32。WAV 头、播放时补的尾帧静音都不参与传输校验。CRC 用来发现传输错误。

## 3. 回执、重传和释放

| `status` | 含义 |
| --- | --- |
| `0 ACCEPTED` | BEGIN 已分配或复用缓冲，DATA 已收存，或 ABORT 已受理 |
| `1 QUEUED` | COMMIT 校验通过，PCM 已交给播放线程排队 |
| `2 PLAYED` | 播放结束，`pcm_playback_run()` 返回 0 且已排空、关闭成功 |
| `3 BUSY` | 当前同请求的文本结果还在交接，或旧播放正在停止并占用 PCM 缓冲。新请求尚未分配缓冲 |
| `4 STALE` | `request_id` 已被替换、撤销或失效 |
| `5 INVALID` | 格式、长度或状态转换无效 |
| `6 OFFSET_MISMATCH` | DATA 偏移与当前接收位置不符 |
| `7 INTEGRITY_FAILED` | COMMIT 时总长度或整段 CRC32 不匹配 |
| `8 STOPPED` | 已入队或开始播放的语音被取消，播放线程已释放借用的缓冲 |
| `9 PLAY_FAILED` | 已入队的语音播放失败，播放线程已结束并释放缓冲 |

1. **停等发送。** Windows 发完整条命令，收到同连接、同会话、同 `sequence`、同 `request_id`、同 `for_type` 的 `AUDIO_STATUS` 才能推进。ATT 响应只表示特征值写入。设备在 `BEGIN` 的 `ACCEPTED` 中回 `next_offset=0`，在 `DATA` 的 `ACCEPTED` 中回累计已收字节。COMMIT 的 `QUEUED` 与播放终态回总字节数。其余状态回当前已收字节，缓冲已释放或本次请求从未分配缓冲时回 0。
2. **分片错误。** 沿用 v1 `NACK(sequence:u16, fragment:u8, error:u8)`。可定位的 CRC 错用 `CRC_FAILED=3`，收到末片后仍缺片或该消息 1 秒无新片时用 `FRAGMENT_MISSING=4`。Windows 重发对应缓存原片。每片最多重传 3 次，整条消息重发也计入。忽略其他会话、其他序号的 NACK。
3. **回执丢失。** Windows 发完一条命令后等待状态，2 秒未收到则按原序号重发整条原消息。设备保留一条最近完整命令和其回执，相同序号、类型和 payload 的重发只重送状态，禁止追加两遍 PCM 或再排一次播放。同一序号内容变化返回 `INVALID` 并放弃该语音。提交重传收到 `PLAYED`、`STOPPED` 或 `PLAY_FAILED` 时以终态结束。
4. **超时及错误处理。** 从 BEGIN `ACCEPTED` 起，8 秒没有收存新的 PCM 字节或整个传输超过 60 秒时丢弃未提交片段。Windows 遇 `BUSY` 可用新序号重试同一 BEGIN，每 200 毫秒一次，总等待上限 2 秒。COMMIT 完整性校验失败时丢弃片段并回 `INTEGRITY_FAILED`。遇拒绝码或重试用完就停止下发，连接仍可用时发 `AUDIO_ABORT`，保留已显示的文字。收到 `QUEUED` 后，Windows 可以处理下一条聊天，同时用 COMMIT 序号观察 `PLAYED`、`STOPPED` 或 `PLAY_FAILED`。终态在预计片长加 5 秒仍未收到，记录播放未确认，禁止主动重播。

## 4. 新请求打断与播放线程

```text
手表接受聊天请求 N
  → Windows 发送 CHAT_RESULT，手表校验并交付文字
  → Windows Kokoro 合成并按 PCM 上限检查长度
  → AUDIO_BEGIN / ACCEPTED
  → AUDIO_DATA(offset=0, ...) / ACCEPTED(next_offset)
  → AUDIO_COMMIT / QUEUED
  → 共享播放线程调用 pcm_playback_run(..., &stop, ...)
  → AUDIO_STATUS(PLAYED / STOPPED / PLAY_FAILED)
```

- 手表记录当前已接受的 UI 请求编号与连接世代。新请求被接受时立刻替换目标编号，废弃旧请求未提交的 PCM。已排队而未播放的旧片段取消。正在播放时置同一播放线程的停止标志，等 `pcm_playback_run()` 返回才复用其 PCM 缓冲。设备对旧命令返回 `STALE`，Windows 丢弃已经被替换的异步合成结果。
- Windows 的接收循环持续处理 `CHAT_REQUEST`、`NACK` 和 `AUDIO_STATUS`，语音合成及发送状态由可取消的任务维护。在音频逻辑消息之间优先发送新的 `CHAT_RESULT`。BLE 回调只校验或投递数据，播放线程负责持有 PCM 并执行播放。
- BEGIN 只对当前编号且已经校验为 `cloud` 或 `local_fallback` 的 `CHAT_RESULT` 生效。文本刚到还没交接或旧播放尚未释放缓冲时回 `BUSY`。重复 COMMIT 走幂等回执。板端只在 COMMIT 成功后排一次队。
- `AUDIO_ABORT` 只撤销同连接、同会话、同请求编号的音频。旧 ABORT 不能取消新播放。手表本地停止、页面退出或 BLE 断开同样清理未提交数据并停止该次在线播放。播放线程归还缓冲后才能复用。重连清空当前编号、分片及回执缓存，不自动恢复旧语音。
- Kokoro 输出超过 `maxAudioBytes` 时，Windows 保留原文字，允许按完整句子生成更短的播报，再查长度。若缩短后仍超限则仅显示文字。语音首轮不要求跨连接续传、播放时流式接收或写入 Flash。
- 真实用户内容沿用设备绑定和可信连接要求。实验 GATT 未完成可信配对时，仅用非私密的固定测试文本及其合成 PCM。模型密钥始终留在后端。

## 5. 联调向量与验收

示例 `session_id=1`、`request_id=42`，用 `01 00 ff ff` 两个合成样本校验线上字节。PCM CRC32 为 `0x27deaa86`。这些帧用于编码核对，实际试听用发布包里的问候句或电脑生成的短回复。

| 消息 | 完整 Frame 十六进制，含帧 CRC16 |
| --- | --- |
| BEGIN `sequence=0x8000` | `565001310100008000010d00000000002a0000000400000086aade27019875` |
| DATA `sequence=0x8001` | `565001320100018000010c00000000002a000000000000000100ffff5445` |
| COMMIT `sequence=0x8002` | `565001330100028000010400000000002a000000ce4e` |
| STATUS `QUEUED` | `565001b10100028000010a00000000002a0000000400000033015cd8` |
| STATUS `PLAYED` | `565001b10100028000010a00000000002a0000000400000033023fe8` |

| 用例 | 通过条件 |
| --- | --- |
| 固定回复验收 | 先用当前表端播放路径逐条试验收包，记固件版本、样音名、是否听清和有无截断。已有问候试播记录可作为基线 |
| 完整动态回复 | Windows 生成一段在容量内的短 PCM，文字先显示。BEGIN、DATA 和 COMMIT 回执完整，日志出现 `QUEUED`、`PLAYED`，且手表听到完整回复 |
| 缺片与坏片 | 丢一片或打坏其 CRC16，按 NACK 补发。重复一块或重发 COMMIT 仍只播放一次。篡改整段 CRC32 时返回 `INTEGRITY_FAILED`，手表不播放 |
| 打断与掉线 | 在接收期间和播放期间分别提交一次新请求。旧片段不得重新入队，新片段正常出声。中途断开后重连不继续旧语音，文字路径仍可使用 |
| 能力、MTU 和内存边界 | 缺少能力或 MTU 23 时只走文字。超 `maxAudioBytes` 的 BEGIN 被拒绝，已有文字仍可看，旧手表能继续聊天 |

现场保留固件版本、协商 `F` 和 `maxAudioBytes`，以及 `session_id`、`request_id`、序号、偏移、字节数、回执和播放完成状态。记下实际听感。首轮固定样音结果见[试播记录](../../../docs/watch-voice-trial-2026-12-22.md)。
