# 真机验收前端基线（2026-11-29）

- 前端来源：`member-2/pose-rgb565-fix` 提交 `02a649b`。
- 本分支仅在 `src/SConscript` 增加 `VELAPET_UI_POSE_FRAMES=1`；原有 `VELAPET_UI_SKIN_IMAGES=1` 保持。前端业务和动画源码未修改。
- `python scripts/gen-pose-rgb565.py` 生成 13 帧，产物与提交版本完全一致。
- `scripts/build.ps1 -Jobs 8` 成功；`main.bin` 大小 3,431,768 字节，SHA-256 `DFD756EB0D1DCD609717342D696305AB32E42B75C5C6686E20731B119BD83461`。
- COM8（CH340）烧录校验通过；启动日志显示 UI 初始化 PASS、LCD ON、BLE 广播 PASS。一次有界触摸注入得到 `PET_TAP1`，随后 `ui_status=PASS`。用户目视确认待机平静，单击和双击角色完整、对齐、无贴顶或裁切。

## 复现和恢复

在本分支配置本机 `.env.local.ps1` 后运行：

```powershell
python scripts/gen-pose-rgb565.py
.\scripts\build.ps1 -Jobs 8
.\scripts\ports.ps1
.\scripts\flash.ps1 -Port COMx
```

烧录前用 `ports.ps1` 确认实际 CH340 串口，保留烧录脚本的交互确认。本分支是前端效果基线；Wi-Fi 测试工作树的固件是另一份镜像。未把 Wi-Fi 功能合入本分支，因此恢复这份镜像后需重新构建集成版才能同时测试 Wi-Fi 和已验收前端。
