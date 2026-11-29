# 姿态帧真机试验与操作口径（2026-11-29）

## 结论

- `72fab56` 已随 `a7d46de` 合入 `main`；无需切回 `member-2/appearance-registry`。
- 稳定 `main`（`db10486`）启用皮肤插画，但未启用姿态帧。真机试验改动保存在 `fix/pose-rgb565-trial` 分支，需从远端检出后在各自电脑构建。
- 原指南的“JPG 走同一套解码路径”不符合本机证据：普通 JPG 被标记为 `LV_IMG_CF_RAW` 时，SiFli 把它送入 EZIP，历史真机曾在 `bf0_hal_epic.c:3302` 断言。本试验先把两张新增帧转为原生 RGB565，再编译启用。
- 首页单击此前把舞台对象传给帧播放器；试验代码改为传图片对象。取消播放时不再调用“动画自然结束”回调。

## 当前可复现步骤

检出 `fix/pose-rgb565-trial` 后，在仓库根目录执行。先按本机路径配置被 Git 忽略的 `.env.local.ps1`：

```powershell
node scripts/gen-pose-frames.js
.\scripts\build.ps1 -Jobs 8
.\scripts\ports.ps1
.\scripts\flash.ps1 -Port COM8
.\scripts\serial-command.ps1 -Port COM8 -Command 'ui_status'
```

`src/SConscript` 定义 `VELAPET_UI_SKIN_IMAGES=1` 与 `VELAPET_UI_POSE_FRAMES=1`。不要直接编辑生成的 `project/build_sf32lb52-lchspi-ulp_hcpu/rtconfig.h`。构建日志应有 `ui_pose_img_data.o`，生成的帧描述符应为 `LV_IMG_CF_TRUE_COLOR`。

## 本次证据

- `node scripts/gen-pose-frames.js`：4 个帧表条目、2 张新增 RGB565 图；重复生成 SHA-256 不变。
- 完整固件构建成功；试验 `main.bin` 2,734,648 字节，SHA-256 `B9E609087E1B8F2BB9B2F76B5722E4769B4FB008039D1E5E3B3B0C9AFBF478B3`，低于 8 MiB 分区容量。
- COM8 是唯一 CH340；烧录主镜像与 flash table 后，下载器校验成功。重启日志有 UI 初始化 PASS、LCD ON、BLE 广播 PASS，观察窗内未见 EPIC 断言。
- 用户观察到单击后的局部姿态变化。一次有界 `tp_ctrl click 195 120` 产生 `PET_TAP1`，随后的 `ui_status` 返回 PASS；该注入只证明事件路径，不替代人的视觉观察。

## 效果边界与恢复

- 当前仅默认皮肤的呼吸和开心动作各有 2 帧；双击跳舞、欢呼及其他四套皮肤没有帧素材，仍走原整图动画回退。`happy_2.jpg` 是轻微姿态变化，不是“腾空”大动作。
- 用户反馈原呼吸示范帧每 120ms 切换像不停跳动；已让插画待机保持静止，单击开心帧仍保留。未来换成对齐、变化细微的呼吸素材后再启用待机切帧。
- 尚未测量实际帧率、长时间稳定性、反复切页与触摸手感；用户的目视反馈未附屏幕视频。
- 若试验固件异常，可检出稳定 `main`（`db10486`）重新构建恢复镜像。此前本机恢复镜像 SHA-256 为 `396EE245465750EAA01EC6C8FE2407B3571D16433CEF0228A34BEB14C452F424`。确认实际串口后运行受控 `scripts/flash.ps1 -Port COMx`；不需要擦除整片 Flash。
