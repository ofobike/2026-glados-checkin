# 🎁 GLaDOS 签到提醒工具

<div align="center">

**自动查积分 · 推送提醒 · 一键手动签到**

无需写代码 · 无需买服务器 · 每日只读查询并推送签到提醒

</div>

---

## ⚠️ 先说清楚：为什么不能"全自动签到"

2026 年 11 月起，GLaDOS 官网启用 **Cloudflare Turnstile** 人机验证来拦截云端自动签到。
GitHub Actions / 云服务器运行在**机房 IP** 上，无法通过 Turnstile，因此**纯 API 自动签到已被官方放弃**（上游仓库已明确承认）。

本项目与上游同步调整定位：**云端任务不再尝试自动签到**，改为——

1. 每天只读查询你的**积分 / 剩余天数 / 今日是否已签到**
2. 推送到你的微信 / Telegram / 钉钉 / Bark / Server酱
3. 提醒里附带 **官网签到直达链接**，你点一下、人工过验证即可入账

> 你只需**每天花 10 秒点一次签到链接**，其余（查积分、看流水中没签到、推送提醒）自动完成。

---

## ✨ 核心功能

| 功能 | 说明 |
| --- | --- |
| 🔍 **只读查询** | 每天自动读取积分、剩余天数，绝不发起签到请求（不撞 Turnstile） |
| 📅 **今日已签判定** | 读取官方积分流水，准确判断今天是否已签到；已签则提示无需操作 |
| 📱 **多渠道推送** | 微信 / Telegram / 钉钉 / Server酱 / Bark 任一或组合 |
| 🔗 **签到直达链接** | 提醒内附 `https://glados.cloud/console/checkin`，一点即到签到页 |
| 🧭 **失败原因速查** | Cookie 失效 / 设备不匹配 / 需要手动验证等，给出针对性指引 |

---

## 🚀 快速开始

### 第一步：Fork 并配置仓库 Secret

1. Fork 本项目到你的 GitHub
2. 在仓库 **Settings → Secrets and variables → Actions → New repository secret** 添加：

| Secret | 说明 |
| --- | --- |
| `GLADOS_COOKIE` | 你 GLaDOS 账号的 Cookie（见下方获取方法），**必填** |
| `GLADOS_USER_AGENT` | 创建该 Cookie 会话的浏览器 User-Agent（配到 **Variables**），可选但强烈建议 |

### 第二步：获取 GLaDOS Cookie

1. 打开 [https://glados.cloud](https://glados.cloud) 并登录
2. 按 F12 打开开发者工具 → Network，刷新页面
3. 任选一个请求，在 **Request Headers** 里复制整个 `Cookie:` 值
4. 它应包含完整的 `gld:sess=...; gld:sess.sig=...`（2026-09 新版会话）
5. 把这段完整 Cookie 粘进 `GLADOS_COOKIE`

> 用 Cookie-Editor 扩展点 **Export → JSON** 导出的整段 JSON 也支持，直接粘即可。

### 第三步：配置定时触发

GitHub Actions 自带的 `schedule` 对新仓库不稳定，推荐用免费的 **cron-job.org** 触发：

1. 注册 [cron-job.org](https://cron-job.org)，新建任务
2. 触发方式选 **URL 触发**
3. 填入 GitHub Actions `workflow_dispatch` 接口，POST 请求体：
   ```json
   {"ref": "main", "inputs": {"mode": "notify_only"}}
   ```
4. 设置每天运行时间（如 09:30）保存

> `mode=notify_only` 是关键——它以**只读提醒**方式运行，不尝试签到、不撞 Turnstile。

### 第四步：完成

配置好后，每天定时会自动查积分并推送提醒（附签到链接），你打开提醒里的链接去官网点一下签到即可。

---

## 🔧 运行模式

用 `RUN_MODE` 环境变量或 workflow dispatch 的 `mode` 参数指定：

| 模式 | 说明 |
| --- | --- |
| `notify_only` | **推荐默认**。只读查积分/天数，判断今日是否已签，推送提醒（附签到链接）。Turnstile 时期用这个 |
| `checkin` | 尝试完整自动签到。Turnstile 时期基本会被拦，一般不再使用 |
| `diagnose` | 只读诊断：验证 Cookie 能否查询账号状态，不签到、不推送 |
| `notify_test` | 推送渠道自检：给所有已配置渠道发一条测试消息 |

workflow 默认值已是 `notify_only`，不传 `mode` 也按只读提醒运行。

---

## 📱 推送渠道配置（按需选一个或多个）

| 渠道 | 需配置的 Secret |
| --- | --- |
| PushPlus（微信） | `PUSHPLUS_TOKEN` |
| Server酱（微信） | `SEND_KEY` |
| 钉钉机器人 | `DINGTALK_TOKEN` |
| Telegram | `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` |
| Bark（iOS） | `BARK_KEY` |

选好推渠道后，在 Secrets 里配置对应 Token 即可。可先用 `notify_test` 模式验证渠道通了没有。

---

## ⚠️ 常见问题

**Q: 为什么还提示"未签到"？我明明签了**
可能当天官方积分流水中尚未出现今天的签到入账（同步有延迟）。过一会儿再触发 `notify_only` 通常会更新。若长时间仍显示未签到，请对照官网实际流水确认。

**Q: 签到链接点不开 / 签不上**
`https://glados.cloud/console/checkin` 是官方签到页。若打不开，请确认没走代理、或用浏览器直接登录 glados.cloud 处理。

**Q: 显示 Cookie 过期 / 设备不匹配**
重新登录 glados.cloud，导出最新 Cookie 更新 `GLADOS_COOKIE`，并在 Variables 里把 `GLADOS_USER_AGENT` 配成创建该 Cookie 会话的浏览器 UA。

**Q: 能恢复全自动签到吗？**
若官方日后撤下 Turnstile，把 workflow 的 `mode` 改回 `checkin` 即可恢复完整自动签到尝试。

---

## 📄 其他文档

- [SYNC_GUIDE.md](SYNC_GUIDE.md) — 同步策略
- [UPSTREAM_SYNC_RUNBOOK.md](UPSTREAM_SYNC_RUNBOOK.md) — 上游同步实战手册
