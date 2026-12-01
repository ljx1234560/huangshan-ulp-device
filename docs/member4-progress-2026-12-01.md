# 组员四进度确认（2026-12-01）

11 月 24 日交付分支的 Codex 署名提交由本人使用工具生成。仓库后续提交使用 GitHub 账号 36tar 及账号专用 noreply 邮箱。此次将交付分支 rebase 到最新 main，重写本人旧提交署名，并通过远端 SHA 租约保护更新分支。

## 实际完成情况

| 模块 | 已完成 | 尚未完成的验收 |
| --- | --- | --- |
| 端侧信箱与工作线程 | 单在途、UI ID 对齐、提交时业务快照复制、异步工作线程、回填、取消和迟到结果丢弃。正式/模拟模式已有主机 C 测试 | 默认 vp_net_chat_platform 返回 NULL，真实硬件适配器未注册。尚无手表真实 DeepSeek 回复证据 |
| BLE relay | Windows chat 入口复用 v1 CRC、4 条/64 KiB 重组、分片、NACK，接后端 REST，保留 UI ID，缓存重复请求结果。已有 24 项主机测试 | ai_chat_v1 为新增协议扩展，设备需要能力位和消息编解码，尚未完成端到端真机联调 |
| 聊天后端 | 设备 Token、请求校验、上下文、DeepSeek、会话、限流、本地降级、回环 HTTP 验证 | 手表离线可用话术仍需端侧补齐。后端 local_fallback 只在后端可达时有用 |
| 生图后端 | 提交任务、任务状态、参考图生成、三份 PNG、原子写入、大小与 SHA-256 校验、幂等键、鉴权下载 | 当前仅允许 2 个并发任务，满载返回 429，尚未提供真正等待队列。重启中的任务标记失败 |
| 网络库 | 已明确传输无关适配器边界 | webclient、mbedTLS、cJSON 尚未在产品固件启用并构建验证，不能计为完成 |

2026-11-24 曾真实调用一次 doubao-seedream-5-0-pro-260628，HTTP 200，66.24 秒，1024×1024，下载 137085 字节并解码成功。本地保留报告及图片，原 24 小时 URL 已过期。本次进度核对不再调用付费模型。

## 当前阻塞与配合

- 组员一提供锁定 SDK 与工具链的可运行配置、板卡、正式 GATT 收发入口及内存预算，负责端侧 BLE mailbox 的入队、出队、断开、超时和帧重传。当前电脑缺少锁定 SDK 配置，完整固件无法验证。
- 组员二确认冻结信箱与当前 UI 生命周期集成，验证离线本地兜底、中文显示、重试及切页取消。业务快照只由 UI/业务线程复制。
- 组员三可接手 Windows relay 的能力协商、连接和重连、分片/NACK 验收及启动交付，沿用现成 host/web/tools/ble-bridge，避免新增另一套协议。
- 组员四保留聊天 JSON 编解码、HTTP 适配、错误和本地降级、生图队列及校验、合并与联调责任。模型 Key 始终留在后端 .env，手表仅使用独立设备 Token。

## 12-03 前交付边界

本次先完成 rebase、冲突处理、主机验证并推送本人署名提交。完整 SF32LB52 固件是否可构建，以锁定 SDK 环境中的实际构建日志为准。当前不能承诺已具备完整固件通过的证据。

12-08 的真机聊天验收依次检查工作线程、实际传输、后端 source=deepseek、LVGL 回填以及断网本地话术。12-10 生图剩余工作是等待队列和完整产品入口复测。任何未执行的真机项目保持待验收。

验证入口包括 scripts/test-ai-mailbox.ps1、scripts/test-unit.ps1、AI 后端 pytest 与 tools/smoke_http.py、BLE 桥接 pytest。完整固件使用 scripts/doctor.ps1 和 scripts/build.ps1。

## 本次实际测试结果

- scripts/test-ai-mailbox.ps1 通过 formal 和 mock 两种 C 编译/执行。
- scripts/test-unit.ps1 通过 core 5、service 6、motion 7 例。
- 在 host/ai-backend 运行隔离环境 Python 的 -m pytest -q -p no:cacheprovider tests，33 项通过。tools/smoke_http.py 的 auth/fallback/relay 均 PASS。
- PYTHONPATH 指向 host/web/tools/ble-bridge，隔离环境 Python 的 -m pytest -q -p no:cacheprovider host/web/tools/ble-bridge/tests，24 项通过。
- scripts/build.ps1 已实际尝试，因 SIFLI_SDK_ROOT 未配置而停止，未进入目标板编译。主机测试使用本次合并后的相关模块，完整 main 的资源与前端从 main tree 继承，尚未在本机整体构建。
