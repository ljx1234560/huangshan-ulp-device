# Web 交付复核 · 2026-12-22

Web 端已能用演示账号完整浏览主要页面，也能使用本地数据库和授权接口。尚缺手表真实运动数据的同步证据、部分运营指标、导出和商品订单功能。当前手表 20 字节中继负责聊天，不能据此验收 Web BLE Sync v1。

## 当前实现

| 范围 | 已核对 | 待完成或待验收 |
| --- | --- | --- |
| [用户端](../host/web/apps/user/src/router.ts) | 注册、登录、概览、运动、AI 教练、萌宠工坊、宠物成长、设备中心、个人资料。登录后 7 页均能打开 | [成长历史](../host/web/apps/user/src/pages/PetGrowthPage.vue)为演示记录，任务区含写死的 MOCK 标记。未见商品列表、详情、订单或兑换记录路由 |
| [管理端](../host/web/apps/admin/src/router.ts) | 登录、运营概览、用户、设备、AI 服务统计、运营分析。登录后 5 页均能打开。概览日期筛选会传递查询条件 | [概览](../host/web/apps/admin/src/pages/OverviewPage.vue)、[用户](../host/web/apps/admin/src/pages/UsersPage.vue)、[设备](../host/web/apps/admin/src/pages/DevicesPage.vue)的导出按钮没有绑定操作。[运营分析](../host/web/apps/admin/src/pages/AnalyticsPage.vue)中仍有固定转化率和目标完成率 |
| [服务端](../host/web/server/tests/test_integration.py) | 权限隔离、绑定、游标续传、上传去重、宠物快照、生成任务、运动建议均有测试。登录后接口对接已验证 | 尚未用真实佩戴数据核对设备日活、任务完成率、断连补传与重复上传后的统计 |
| [蓝牙桥接](../host/web/tools/ble-bridge/README.md) | Python 协议与桥接测试通过 | 需另用匹配的同步固件，核对绑定设备的硬件记录。不能让第二个客户端争用聊天中继 |

## 本轮验证

- 远端 `main` 为 `430ecbf`，已包含 Web 平台 `166d62f`、AI 集成 `862c942`、官方伏伏 `49820ea` 和中继 `24f22e4`。本轮合并没有改动 `host/web`。
- 在 `host/web` 执行 `pnpm install --frozen-lockfile --ignore-scripts` 和 `pnpm check`。双端类型检查及打包通过，部分 JS 包超过 500 kB。共享库 2 项、API 6 项通过，两个页面应用各自使用 `--passWithNoTests`，没有页面级自动测试。
- 在独立虚拟环境安装 `server[dev]` 与 `tools/ble-bridge[dev]`，分别在对应目录执行 `python -m pytest tests`，通过 97 项和 25 项。
- Windows 无头 Edge 用全新上下文分别访问 Mock 和 Real 构建。Real 使用临时 FastAPI、SQLite、演示种子数据和模拟模型。两种模式分别登录用户和管理员，逐个加载登录后路由，检查正文存在及未回到登录页。Real 模式首次访问时未登录的会话恢复请求返回 401，随后登录及数据接口共 33 次返回 200。未做生产部署或真实模型生图。

建议组员三先打通一条可追踪的真机记录，从绑定、上传到用户页与管理员统计逐项对账，再完成导出、替换静态指标。商品和订单功能需与后端确认接口及权限。
