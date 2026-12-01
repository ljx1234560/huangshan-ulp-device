# 手表 AI 直连 HTTPS 联调

适用板型为 sf32lb52-lchspi-ulp。使用 sdk.lock 固定的 SiFli SDK 和已验收的前端构建配置。直连需要设备已有可用 IP 网络、可达的 HTTPS 聊天后端和可信 UTC 时钟。Wi-Fi 或其他网络的连接由硬件层负责。

1. 在 AI 后端配置 DeepSeek 模型密钥，并配置独立设备 Token。给测试后端提供可由板卡访问的 HTTPS 地址。TLS 终止层应保留 HTTP 响应的 Content-Length，且不压缩此聊天接口。
2. 在固件仓库根目录运行下面的配置工具。按提示输入后端登记的设备 Token。由终端隐藏输入，也可通过当前进程的 VELAPET_WATCH_DEVICE_TOKEN 传入。工具生成已忽略的设备配置头，设备令牌只使用测试环境的独立凭证。模型密钥留在后端环境中。
3. 在实际可用的 RT-Thread SAL 网络配置上启用 VELAPET_AI_HTTP。该选项选择 SDK 内置的 cJSON、Mbed TLS 和 WebClient。构建后先确认 UI 与网络都正常启动。
4. 联网发送一句聊天，确认后台响应 source=deepseek，手表显示回复。断掉板端网络再发送一次，确认手表显示离线话术。再联网后核对当前皮肤和原会话保留。

```powershell
python scripts/configure-watch-ai.py --host backend.example.test --port 443 --device-id watch-01 --ca backend-ca.pem
.\scripts\doctor.ps1
.\scripts\menuconfig.ps1
.\scripts\build.ps1
```

工作线程从原信箱取件，cJSON 将当前业务快照和皮肤映射到 /api/v1/chat。Mbed TLS 验证信任链、主机名及证书有效期后才发送设备 Token。SDK 的 WebClient POST 会将正文打印到串口，聊天使用经校验的 Mbed TLS 会话收发。后端响应映射成云端、本地降级或错误，再由工作线程用原 UI 请求 ID 回填。

直连固件默认关闭。启用后保留现有诊断 BLE 服务。Windows relay 方案仍需手表正式 GATT 暴露 ai_chat_v1 和对应分片处理，供没有 IP 路径时集成。TLS 和 HTTP 收发循环受 35 秒预算约束，DNS 和初始 TCP 建连依赖所选 SDK 网络栈的超时行为，需在板上测量。完整目标固件的内存占用、RTC、网络重连和 LVGL 中文显示仍需设备验收。

Windows 主机可使用 MinGW、SDK 的 cJSON 源码和Mbed TLS 2.28 官方源码及 OpenSSL测试 HTTPS 实现。脚本使用临时测试证书和合成 Token。

```powershell
python scripts/test-watch-https.py --cjson-dir <SDK下external/cJSON-1.7.17> --mbedtls-source <MbedTLS2.28源码目录>
.\scripts\test-ai-mailbox.ps1
```
