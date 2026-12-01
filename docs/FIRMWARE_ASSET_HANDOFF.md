# VelaPet 固件图片资产交接契约

状态：Web 端已实现源图交接边界；设备文件下载、JPG 转换和真机加载尚未实现。本文不构成 OTA 或 BLE 图片传输协议。

## 1. 资产与 ID

- `generation job id`：异步 AI 任务 ID，只用于查询任务状态。
- `asset id`：持久化图片资源 UUID，是下载接口的路径参数。
- `pet instance id`：宠物实例 ID，不是图片 ID。
- `firmware skin id`：管理员审核通过时分配，格式为 `ai_YYYYMMDDHHMMSS`。
- `generationMode=custom_pet` 的资源只供 Web 使用，不能进入官方固件素材管线。
- `generationMode=official_fufu` 且 `reviewStatus=approved` 才是固件候选源图。生成成功不等于审核通过。

内置 ID `default`、`sport_blue`、`flame_red`、`star_purple`、`rainbow` 是保留字。当前代码和 v1.1 文档均未实现 `christmas` 内置皮肤。

## 2. 用户图片内容接口

`GET /api/v1/pets/assets/{asset_id}/content`

- 鉴权：HttpOnly 会话 Cookie；GET 不要求 CSRF Header。
- 授权：仅资源所有者。普通用户不能读取其他用户图片，管理员也不会因角色自动绕过所有权检查。
- 成功：返回原始二进制文件，`Content-Type` 来自已验证的存储元数据；无临时 URL、无 JSON 包装、无链接过期时间。
- 失败：会话缺失/过期为 401；资源不存在、不属于当前用户或文件缺失为 404。
- 该接口用于 Web 预览，不代表图片已通过官方质检。

## 3. 审核与固件候选源图

审核接口：

```http
POST /api/v1/admin/pet-assets/{asset_id}/review
Content-Type: application/json
X-CSRF-Token: <与会话匹配的 CSRF 值>

{"status":"approved","note":"五项 DNA 人工核对通过"}
```

要求管理员会话和 CSRF 校验。`status` 只能是 `approved` 或 `rejected`。自由萌宠返回 409，不能审核为官方素材。审核操作写入管理员审计日志。

固件候选源图接口：

```http
GET /api/v1/admin/pet-assets/{asset_id}/firmware-source
Cookie: velapet_session=<管理员会话>
```

- 仅管理员可调用。
- 只有 `official_fufu + approved + firmware_skin_id` 才返回 200；未审核、拒绝或自由萌宠返回 409。
- 响应是原始二进制源图，Header `X-VelaPet-Firmware-Skin-Id` 返回分配的固件皮肤 ID。
- 此接口返回的是 AI 高分辨率源图，不是可直接写入手表的最终资源。

## 4. 固件转换要求

根据 `docs/appearance-registry.md` v1.1：

- 整帧：220×176 JPG。
- 缩略图：120×96 JPG。
- 转换程序必须校验解码格式、尺寸、文件大小和输出文件名，不得直接把 1K/2K PNG 当作设备资源。
- Web 负责鉴权、所有权、任务/资产 ID 分离、官方审核状态和源图安全读取。
- 固件工具负责人负责裁剪/缩放策略、JPG 编码参数、设备文件布局、传输确认和真机显示验收。

安全下载示例位于 `host/web/server/scripts/download_firmware_asset.py`（独立 Web 开发目录中为 `server/scripts/...`）。脚本从环境读取管理员邮箱并交互读取密码，不接受命令行明文密码，也不包含 Token/API Key：

```powershell
$env:VELAPET_HANDOFF_EMAIL = 'reviewer@example.com'
python host/web/server/scripts/download_firmware_asset.py `
  --base-url http://localhost:8000 `
  --asset-id <asset-uuid> `
  --output .\handoff\fufu-source.png
```

下载失败时不得确认设备同步。401 需要重新登录，403 表示角色不足，404 表示资源或文件不存在，409 表示官方审核条件未满足。脚本只保存源图，不执行设备传输。

## 5. 尚未确认的设备约束

- 仓库当前只有 5 个内置皮肤 ID 和对应数组；未发现 `christmas` 实现或素材。
- v1.1 提到“文件系统下载通道”，但现有固件代码未形成可由本 Web 接口直接调用的完整下载、ACK、断点续传和回滚实现。
- JPG 色彩空间、质量、最大字节数、Flash 分区、文件命名和掉电原子替换仍需固件团队冻结并真机验证。
- 本轮没有实现 OTA、BLE 图片传输或固件写 Flash，也没有宣称完成真机素材联调。

## 6. 2026-12-02 真实接口验收

已使用真实业务数据完成以下接口流程：

1. 管理员 API 登录成功。
2. 对 `reviewStatus=pending` 的官方伏伏资源请求固件源图，服务端按契约返回 HTTP 409。
3. 管理员将该 `official_fufu` 资源审核为 `approved`。
4. 管理员通过固件候选源图接口成功下载二进制图片。
5. 下载结果经 Pillow 验证为 PNG、2048×2048、RGB、6,807,250 字节。

这验证了身份认证、服务端审核边界和高分辨率源图交接，不代表图片已转换成设备资源。验收源图仅保存在本地私有交接目录，没有复制到 Git；正式素材使用权、JPG 转换参数、设备文件下载协议和真机显示仍未验证。
