# VelaPet Windows BLE Bridge

该程序把正式 VelaPet BLE 同步协议转换为现有 FastAPI 设备上传 API。它不会把设备名称或 MAC 当作所有权依据；用户必须先在 Web 完成设备绑定，桥接程序再用用户邮箱/密码换取短期、限定设备的 Bridge Token。

```powershell
Set-Location 'E:\作业\velapet\web'
py -3.12 -m venv tools\ble-bridge\.venv
tools\ble-bridge\.venv\Scripts\python.exe -m pip install -e 'tools\ble-bridge[dev]'

tools\ble-bridge\.venv\Scripts\velapet-bridge.exe scan --seconds 10
tools\ble-bridge\.venv\Scripts\velapet-bridge.exe sync `
  --address '<扫描结果中的地址>' `
  --serial 'VP-52U-2400168' `
  --email 'demo@velapet.cn' `
  --api-url 'http://localhost:8000'
```

密码通过隐藏输入读取，不写配置文件。桥接逐批执行“BLE 重组 → FastAPI 提交 → ACK”，不会一次缓存全部历史；只有数据库确认 `ackCursor` 后才发送设备 ACK。分片缓存限制为 4 条逻辑消息/64 KiB，超时 watchdog 会按缺片编号发送 NACK。日志状态包括扫描、发现、连接、同步、成功、失败与断开。

设备绝对游标、HTTP 上传偏移、ACK 游标和数据库持久化游标是四个独立概念。桥接不会再把非零设备游标直接当成新 HTTP 任务偏移。

完整协议见 `docs/BLE_SYNC_PROTOCOL.md`。没有手表时使用测试中的 `FakeBleTransport`，但 Fake 测试不是真机 BLE 证据。


## 手表 AI 聊天

在同一源码仓库中安装 host/ai-backend/requirements.txt 和本桥接包，再启动 AI 后端。使用 velapet-bridge chat --address <scan返回的地址> --serial <绑定设备序列号> --api-url http://127.0.0.1:8000 运行聊天中继。设备 Token 从 VELAPET_RELAY_TOKEN 环境变量读取，未设置时终端隐藏输入。模型 Key 留在 AI 后端。

chat 模式复用现有分片和 CRC/NACK，实现已完成请求缓存、默认 MTU 的完整 UTF-8 截短及 UI request_id 对齐。设备需要提供 BLE_SYNC_PROTOCOL.md 第 12 节的 ai_chat_v1 能力位和两个消息类型。正式 GATT 和能力位的真机验证仍由硬件/手表端共同完成。

### 动态语音试播

在同一个桥接 Python 环境安装 `host/ai-backend/requirements-tts.txt`，并按[语音环境说明](../../../../docs/pet-voice.md)准备 Kokoro 模型。带 `--voice` 的聊天模式使用支持 `ai_audio_v1` 的 Sync v1 试验固件。固定问候可先用 `--probe` 试播。

```powershell
velapet-bridge chat --address '<扫描结果中的地址>' --serial '<手表序列号>' --probe --voice
```

中继先发送聊天文字，再用薄荷兔音色在本机合成同一句的裸 PCM。手表确认整段后，日志会出现 `audio QUEUED`，实际播完后应出现 `audio PLAYED`。播放中发起新请求，旧语音的终态应是 `audio STOPPED`。连接时缺少语音能力、有效帧长不足或音频超过板端所报容量时，保留文字回复。正常聊天联调沿用上面的后端与设备 Token 配置，将测试命令中的 `--probe` 去掉。[动态语音线协议](../../docs/BLE_AUDIO_REPLY_V1.md)
