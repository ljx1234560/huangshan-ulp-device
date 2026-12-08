# 手表 GATT 和 Windows 中继联调

锁定环境按仓库的 sdk.lock。请准备可用的 SiFli SDK、蓝牙子模块、工具链和已知可恢复的手表固件。在目标板 sf32lb52-lchspi-ulp 的构建配置中打开 VELAPET_AI_BLE_CHAT。默认实验设备序列号 VP-CHAT-LAB，换成组内约定的唯一测试编号更便于管理。

当前实验服务提供 Control 写入、Data 通知、Device Info 读取、Transfer Status 读取和通知订阅。使用 BLE Sync v1 的 UUID 和帧格式，协商后帧长最多 182 字节。原四字节诊断特征保留。聊天配置目前不宣告历史同步能力。AI 聊天传输开关默认关闭，实验 GATT 还未建立可信配对，联调只使用固定测试文本。

本轮只校验蓝牙链路，不需要配置模型密钥，Windows 使用 probe 模式。先执行 scan 查看手表地址，然后启动 chat 并传入和固件一致的序列号。

```powershell
velapet-bridge scan
velapet-bridge chat --probe --serial VP-CHAT-LAB --address <扫描得到的地址>
```

建议用一个三十分钟联调时段完成三次检查。

1. 首次连接并订阅 Data 和 Transfer Status。送出一条短测试消息，核对 Windows 的 session、sequence、分片数，确认手表显示固定测试回复。
2. 等待至少四十秒再发一条，检查空闲时连接仍然可用。在一次请求途中断开，确认手表显示本地兜底话术。
3. 重连后再发一条，检查 session 已更新、旧回复不会回填。确认默认 MTU 23 可处理短消息，再用协商后的 MTU 测试长文本和缺片 NACK。

编译 SDK 库可选择 VELAPET_AI_SDK_LIB_CHECK。该选项依赖有效的 SAL 配置与 AT 或 lwIP 套接字后端，会编译 webclient、Mbed TLS 及 cJSON。ESP-01S 保持未接线，直连聊天选项保持关闭。这项验证需要完整目标固件构建和链接记录。若 SAL 配置不可用，由组员一提供同版本可构建配置后再测。

Web 生图按 Web 后端自己的任务、审核和下载接口验证。主机测试使用模拟供应商，联调无需触发收费模型。既有真实 Seedream 生图记录见交付分支变更日志。
