# 真机验收前端基线（2026-12-01）

- 前端来源：`member-2/pose-rgb565-fix` 提交 `335cbdb`；上一版已验收基线保留在 `integration/verified-frontend-02a649b`。
- 仅增加 `src/SConscript` 中的 `VELAPET_UI_POSE_FRAMES=1`，并保留 `VELAPET_UI_SKIN_IMAGES=1`。前端动画逻辑和素材保持组员二提交的版本。
- `python scripts/gen-pose-rgb565.py` 生成默认皮肤 17 帧（呼吸 6、开心 2、跳舞 6、欢呼 3），与提交的生成文件一致；`node scripts/test-frame-durations.js` 33 项通过。
- `scripts/build.ps1 -Jobs 8` 通过，`ui_pose_img_data.o` 参与编译。真机试验烧录的 `main.bin` 为 3,741,824 字节，SHA-256 `FC23EC43F4015196D28136A45BDE5FFABA3F63FAB5050D39EC5482A73EBCE539`。合并后的独立工作树再次构建，大小相同，SHA-256 `AEFC990F69537FDB192A913444568F7DDC7C2258AD5617B4AD128157C6E6F6D2`；构建路径或时间不同可导致二进制哈希不同。两者均低于 8 MiB 分区容量。
- COM8 经确认是 CH340；主镜像与 Flash 表烧录校验通过。启动有 UI PASS、LCD ON、BLE 广播 PASS，观察窗内未见 EPIC 断言。一次有界触摸注入得到 `PET_TAP1`，随后 `ui_status=PASS`。
- 用户目视确认：待机呼吸平顺、双击跳舞顺眼且无裁切。画面观感结论来自用户观察，串口日志只证明初始化与事件路径。

## 复现与恢复

在本分支配置本机 `.env.local.ps1` 后执行：

```powershell
python scripts/gen-pose-rgb565.py
.\scripts\build.ps1 -Jobs 8
.\scripts\ports.ps1
.\scripts\flash.ps1 -Port COMx
```

烧录前确认实际 CH340 串口，保留脚本交互确认。此基线尚未集成 Wi-Fi 测试固件；其他功能联调须合入同一源码构建，并重新验证网络和界面。
