# 设备皮肤对齐核查（2026-12-01）

结论：当前正式文档与固件实现均为 v1.1 的 5 套内置皮肤；`christmas` 只存在于最新需求，未发现 v1.2 正式中文名、固件 ID、资源数组或设备快照样例。Web 不写入设备皮肤，只对设备快照中的 ID 做只读展示。

| skin_id | 正式中文名 | 文档 | 固件 ID/资源 | 快照契约 | Web 展示 |
|---|---|---|---|---|---|
| `default` | 伏伏 · 日常 | v1.1 | 已实现 | `skins: string[]` 可上报 | 已映射 |
| `sport_blue` | 伏伏 · 晨跑 | v1.1 | 已实现 | 同上 | 已映射 |
| `flame_red` | 伏伏 · 火花 | v1.1 | 已实现 | 同上 | 已映射 |
| `star_purple` | 伏伏 · 星夜 | v1.1 | 已实现 | 同上 | 已映射 |
| `rainbow` | 伏伏 · 泡泡 | v1.1 | 已实现 | 同上 | 已映射 |
| `christmas` | 未冻结，不得编造 | 仅需求提出 | 未发现 | Schema 可承载字符串，但无已验证上报 | 显示原 ID 并标注名称待确认 |

事实来源：

- 文档：根仓库 `docs/appearance-registry.md`（v1.1）。
- 固件 ID：`src/app/velapet_core.h`、`src/app/velapet_core.c`。
- UI ID 与资源：`src/ui/ui_common.c`、`src/ui/ui_skin_image.c`、`src/ui/assets/ui_skin_img_data.c`。
- 后端快照：`host/web/server/app/schemas.py` 的 `skins: list[str]` 和 `host/web/server/app/routers/devices.py` 的快照持久化。
- Web：`host/web/apps/user/src/pages/PetGrowthPage.vue`。

当前不一致：种子数据仍包含“星云围巾/晨光铃铛/薄荷脚印”等展示字符串，而正式跨端契约要求 `skin_id`。这只是 Demo 数据，不能当成真实设备已实现的皮肤 ID。后续应由跨端负责人先冻结 v1.2 的 `christmas` 正式中文名、资源文件与固件常量，再更新快照样例和 Demo 数据；本轮不修改设备协议或固件。
