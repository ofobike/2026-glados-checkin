# 🎁 每天+20积分，GLaDOS 自动签到提醒工具

<div align="center">

**不用写代码 · 不用买服务器 · 自动提醒 + 一键签到**

**每天自动查积分 / 推送签到提醒，你只需打开链接点一下官网签到**

---

### ✨ 为什么选择本项目？

| 优势                  | 说明                                                |
| --------------------- | --------------------------------------------------- |
| ✅ **自动提醒**       | 每天自动读取积分/剩余天数，推送签到提醒并附官网直达链接 |
| ✅ **真实签到**       | 2026-11 起官方用 Turnstile 拦云端自动签到，本工具改为提醒+手动过验证，确保签到真实入账 |
| ✅ **新手友好**       | 全程图解，不会也能照着做                            |
| ✅ **自带排查工具**   | Cookie 诊断、推送自检、失败原因速查，不用到处问人   |
| ✅ **多渠道推送**     | 支持 Bark/Telegram/微信/钉钉/Server酱 多种推送渠道 |
| ✅ **作者持续维护**   | 遇到问题提Issue，作者很乐意帮忙                     |

---

### 📱 签到成功预览

![签到成功示例](images/success.jpg)

> **手动签到成功后，通过官网签到能获得 +12 ~ +20 积分，累积可兑换会员时长！**
>
> 注：此预览为官网**手动签到成功**后的展示。2026-11 起云端自动签到被 Cloudflare Turnstile 拦下，本项目提供的是只读提醒 + 签到链接，需人工点一次完成验证。

---

### 🚀 3步搞定，自动提醒 + 一键签到

```text
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│   ① Fork 项目    ──→  点一下右上角 Fork 按钮                 │
│                                                             │
│   ② 配置 Cookie  ──→  浏览器复制一下，贴到 GitHub Secrets    │
│                                                             │
│   ③ 配置 cron    ──→  5分钟填好，每天自动查积分并推送提醒    │
│                                                             │
│   ✅ 完成！每天自动查积分 + 推送签到链接，点一下即签到       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**[👉 点击开始配置](#-快速部署)**

---

[![Auto Checkin](https://github.com/lankerr/2026-glados-checkin/actions/workflows/checkin.yml/badge.svg)](https://github.com/lankerr/2026-glados-checkin/actions)
[![GitHub Stars](https://img.shields.io/github/stars/lankerr/2026-glados-checkin?style=social)](https://github.com/lankerr/2026-glados-checkin)

**⭐ 觉得有用？点个 Star 支持一下！**

</div>

---

## 📑 目录

- [💡 重要说明](#-重要说明)
- [🔥 为什么你需要这个](#-为什么你需要这个)
- [✨ 功能特点](#-功能特点)
- [🛠 配置参数](#-配置参数-环境变量)
- [📱 推送渠道说明](#-推送渠道说明)
- [🔐 认证与诊断](#-认证与诊断)
- [🚀 快速部署](#-快速部署)
- [⭐ 推荐方案：cron-job.org 配置定时](#-推荐方案cron-joborg-配置定时)
- [💻 本地/独立服务器部署](#-本地独立服务器部署教程)
- [🌅 Bark 独立每日早报](#-bark-独立每日早报)
- [🌱 Bark 习惯提醒](#bark-习惯提醒)
- [📲 iOS 快捷指令联动](#ios-快捷指令联动)
- [❄️ NixOS 服务配置](#️-nixos-服务配置)
- [📊 推送效果预览](#-推送效果预览)
- [❓ 常见问题](#-常见问题)
- [📂 项目文件](#-项目文件)
- [🤝 需要帮助](#-需要帮助)
- [📝 更新日志](#-更新日志)

---

## 💡 重要说明

> 本项目 Fork 自 [lankerr/2026-glados-checkin](https://github.com/lankerr/2026-glados-checkin)，并添加了大量自定义功能。
>
> **同步策略**：只同步上游的核心签到逻辑更新，跳过代码清理和文档更新。详见 [SYNC_GUIDE.md](SYNC_GUIDE.md) 与 [UPSTREAM_SYNC_RUNBOOK.md](UPSTREAM_SYNC_RUNBOOK.md)（实战操作手册）。

---

> ⚠️ **关于自动签到的现状（2026-11 起）**
>
> 2026-11 起，GLaDOS 官网启用 **Cloudflare Turnstile** 人机验证来拦截云端自动签到。GitHub Actions / 云服务器的机房 IP **无法通过 Turnstile**，上游仓库已官方确认并放弃云端自动签到（原话：「机房 IP 无法通过 Turnstile」）。
>
> 因此本项目与上游同步调整定位：**云端定时任务不再发起签到请求**，改为 **`notify_only` 只读提醒**——每天自动读取积分/剩余天数、查询官方流水判断今日是否已签到、推送提醒并附 **官网签到直达链接**。你只需打开链接、人工完成一次 Turnstile 验证即可真实签到入账。
>
> 若官方日后撤下 Turnstile，可手动将 workflow 的 `mode` 设回 `checkin` 恢复完整自动签到。

---

> 为了确保**每日只读提醒**稳定运行，推荐使用 **cron-job.org**（免费服务）来触发，触发时传 `mode=notify_only`。
>
> GitHub Actions 的自带定时功能对新仓库不太稳定，可能不会自动触发。
>
> **别担心！** 配置 cron-job.org 只需要额外 5 分钟，一次搞定持久有效。
>
> [👉 跳转查看 cron-job.org 配置教程](#-推荐方案cron-joborg-配置定时)

---

## 🔥 为什么你需要这个？

> > **⚠️ 重要：如果你使用其他签到脚本失败，显示 "please checkin via [https://glados.cloud](https://glados.cloud)"，请使用本项目！**

GLaDOS 在 2026 年初进行了 API 更新，**绝大多数旧签到脚本已失效**。我们通过抓包分析发现了问题：

| 问题       | 旧脚本                  | 本项目（已修复）           |
| ---------- | ----------------------- | -------------------------- |
| 签到 Token | `glados.one` ❌         | `glados.cloud` ✅          |
| 域名支持   | rocks/network ❌        | cloud ✅                   |
| 签到结果   | "please checkin via..." | "Checkin!" 或 "Repeats" ✅ |

<details>
<summary><b>🔬 技术细节：我们是怎样修复问题的（感兴趣的看）</b></summary>

### 🔬 我们的探索过程

#### 问题现象

- GitHub Actions 可以正常运行
- 推送消息显示 "成功0/1"
- 签到结果始终为 "please checkin via https://glados.cloud"
- 手动点击签到按钮正常，但机器人签到无效

#### 排查步骤

1️⃣ **浏览器抓包分析**

- 使用 Chrome DevTools 抓取真实签到请求
- 对比浏览器请求和 Python 脚本请求的差异

2️⃣ **尝试的方案（失败）**

- ❌ 添加更多 Headers（sec-ch-ua、sec-fetch-\* 等）
- ❌ 使用 requests.Session 保持会话
- ❌ 使用 curl_cffi 模拟浏览器 TLS 指纹
- ❌ 添加代理配置

3️⃣ **最终发现**
通过对比不同 token 值的请求结果：

```python
# 失败 ❌
{'token': 'glados.one'}  → "please checkin via https://glados.cloud"

# 成功 ✅
{'token': 'glados.cloud'} → "Checkin Repeats! Please Try Tomorrow"
```

**问题根源**：GLaDOS 更新了 API，签到 token 必须从 `glados.one` 改为 `glados.cloud`！

</details>

---

> **📢 重要提示**
>
> - GLaDOS 官网已迁移至 **glados.cloud**（不再是 glados.rocks）
> - 本项目专为 2026 积分制度优化，每天自动查积分并推送签到提醒
> - 完全免费，使用 GitHub Actions，无需自己的服务器
> - 不会的话可以提 Issue，作者很乐意帮助技术新手！
> - ⚠️ 2026-11 起官方用 Turnstile 拦云端自动签到，本项目改为「只读提醒 + 签到链接」，需人工点一下完成验证

---

## ✨ 功能特点

| 功能                    | 说明                                    |
| ----------------------- | --------------------------------------- |
| 🎯 **精准积分**         | 获取真实积分数据 + 每日变化量           |
| 🎁 **兑换提示**         | 显示当前可兑换选项及差额，带进度条      |
| ⏰ **每日自动提醒**    | 自动查积分/天数，推送签到提醒 + 官网直达链接（Turnstile 时期需手动点一次签到）|
| 🔄 **失败重试**         | 首次失败自动重试一次                    |
| 📱 **多渠道推送**       | 微信/Telegram/钉钉/Server酱/Bark 五选一或组合 |
| 📊 **积分趋势图**       | ASCII 趋势图展示近7天积分变化           |
| 🔥 **连续签到统计**     | 记录连续签到天数和最佳纪录              |
| 💰 **签到价值估算**     | 自动换算积分对应的会员天数和人民币      |
| 🎯 **智能兑换推荐**     | 根据积分增速推荐最优兑换方案            |
| 🔮 **积分预测**         | 预测何时能达到兑换门槛                  |
| 🏆 **签到成就系统**     | 解锁徽章：连续签到、积分里程碑等        |
| 🎰 **每日签到运势**     | 签到后随机生成今日运势                  |
| 🎮 **签到等级系统**     | 青铜→白银→黄金→铂金→钻石→王者 等级进阶 |
| 🎨 **ASCII Art 庆祝**   | 签到成功时显示庆祝图案                  |
| 🗓 **农历/节气/节日**   | 显示今日节气、传统节日、生肖年          |
| 💬 **每日英语名言**     | 每天推送一条编程/人生英语名言           |
| 🎂 **签到周年纪念**     | 里程碑庆祝：100天、1年等                |
| 🗓 **签到热力图**       | 近30天签到日历，一眼看清签到情况        |
| 📅 **本月签到统计**     | 本月签到天数/总天数 + 签到率进度条      |
| 📝 **积分变化明细**     | 展示最近积分变化记录及原因              |
| 🏅 **历史最高积分**     | 追踪积分历史峰值                        |
| 🚨 **续期预警**         | 会员到期前自动提醒续期                  |
| 🎁 **本次签到积分**     | 显示本次签到实际获得的积分数            |
| 📊 **周报/月报**        | 周日/月末自动推送汇总报告              |
| 👗 **天气穿衣建议**     | 根据温度自动推荐穿搭                    |
| 🏖 **假期倒计时**       | 显示距离最近法定节假日的天数            |
| 🌅 **日出日落**         | 显示当日日出日落时间和日照时长          |
| ☀️ **天气 + 每日一句**  | 推送附带天气预报和励志语录              |
| 🍪 **Cookie 过期告警**  | Cookie 失效时自动发送告警通知           |
| ☁️ **2026 API**         | 适配最新 glados.cloud API               |
| 🍪 **gld:sess 新版会话** | 2026-09 起支持新版 `gld:sess`/`gld:sess.sig`，同时兼容旧版 `koa:sess` |
| 🔐 **认证失败检测**     | 识别 `device-mismatch`/`没有权限`，停止无效重试并提示重新登录  |
| 🧪 **只读诊断模式**     | `RUN_MODE=diagnose` 只验证 Cookie 有效性，不签到、不兑换、不推送 |
| 🔔 **推送渠道自检**     | `RUN_MODE=notify_test` 给每个已配置渠道各发一条测试消息并汇总成败 |
| 📡 **上游更新监控**     | `RUN_MODE=upstream` 上游仓库有新提交时 Bark 提醒，附移植指引 |
| 🧭 **失败原因速查**     | Cookie 过期告警按账号附一行针对性的修复指引 |
| 🍪 **JSON 导出直贴**    | 支持直接粘贴 Cookie-Editor 导出的完整 JSON，自动解析 |
| 🔄 **智能域名切换**     | 自动尝试 cloud → rocks → network        |
| 📋 **多账号支持**       | 一个配置管理多个 GLaDOS 账号            |
| 🌍 **自定义天气城市**   | 通过环境变量配置天气城市                |
| 🎯 **自定义签到时间**   | 通过环境变量配置签到时间                |
| 📋 **签到日志导出**     | 自动导出签到历史为 CSV 文件             |
| 📰 **今日头条新闻**     | 推送今日热点新闻                        |
| 💰 **加密货币/汇率**    | BTC/ETH 价格 + 美元汇率                |
| 🏋️ **每日健康提示**    | 根据天气推送健康小贴士                  |
| 🎬 **每日电影推荐**     | 每天推荐一部高分电影                    |
| 📉 **签到率趋势**       | 近4周签到率变化趋势                     |
| ⏰ **签到时间分布**     | 分析你的签到习惯（早鸟/夜猫型）         |
| 🎯 **月度目标**         | 设置每月签到目标，追踪完成进度          |
| 🎲 **签到小游戏**       | 签到后猜数字，增加趣味性                |
| 📝 **签到日记**         | 通过环境变量附带每日心情记录            |
| 🌍 **世界问候语**       | 每天用不同语言说"你好"                 |
| 🔋 **服务器状态**       | 显示运行环境信息                        |
| 📅 **历史上的今天**     | 推送历史上的今天重要事件                |
| 🧹 **自动清理数据**     | 自动清理超过10天的历史数据              |
| 💕 **土味情话**         | 每天一句甜蜜情话                        |
| 🌈 **彩虹屁**           | 每天一句夸张赞美                        |
| ♈ **星座运势**          | 爱情/事业/财运/健康运势（需配置星座）   |
| 😂 **每日段子**         | 每天一个冷笑话                          |
| 🧩 **脑筋急转弯**       | 每天一个趣味问答                        |
| 📖 **每日成语**         | 成语故事 + 释义                         |
| 🍚 **今天吃什么**       | 随机推荐今日美食                        |
| 🌅 **早安问候**         | 每天一句暖心早安语                      |
| 🗃 **自定义倒数日**     | 生日自动算岁数，支持公历/农历生日、纪念日/考试倒计时 |
| 📊 **生活指数**         | 紫外线/运动/洗车/穿衣/舒适度指数       |
| 🔧 **持续维护**         | 发现问题及时修复                        |

### 📦 本项目自定义功能（上游无）

以下功能为本项目添加，上游仓库不包含：

| 类别 | 功能 |
|------|------|
| **推送渠道** | PushPlus、Telegram、Server酱、钉钉机器人、Bark 增强推送 |
| **数据统计** | 签到热力图、本月统计、积分明细、历史最高、续期预警、签到率趋势、时间分布、月度目标 |
| **生活资讯** | 天气穿衣建议、假期倒计时、日出日落、今日头条、加密货币行情、健康提示、电影推荐、生活指数 |
| **趣味内容** | 签到运势、土味情话、彩虹屁、星座运势、每日段子、脑筋急转弯、每日成语、今天吃什么、早安问候、世界问候语 |
| **实用工具** | 签到小游戏、签到日记、自定义倒数日、签到成就系统、积分预测、周报月报、服务器状态、历史上的今天 |
| **运维诊断** | `RUN_MODE=notify_test` 渠道自检、`RUN_MODE=upstream` 上游更新监控、失败原因速查指引（`diagnose` 只读诊断移植自上游 #23） |

> 💡 完整的自定义功能列表和代码位置，请参考 [SYNC_GUIDE.md](SYNC_GUIDE.md)。

---

## 🛠 配置参数 (环境变量)

本项目支持以下环境变量配置：

| 变量名               | 必填  | 说明                                                                       |
| -------------------- | ----- | -------------------------------------------------------------------------- |
| `GLADOS_COOKIE`      | ✅ 是 | GLaDOS 的 Cookie。支持 `gld:sess=...; gld:sess.sig=...` 请求头格式、Cookie-Editor JSON 导出和纯 JWT。多个账号请用 `&` 或换行符分隔（JSON 导出只能一段=一个账号）。详见 [认证与诊断](#-认证与诊断) |
| `PUSHPLUS_TOKEN`     | ❌ 否 | PushPlus 微信推送 Token。                                                  |
| `TELEGRAM_BOT_TOKEN` | ❌ 否 | Telegram 机器人的 Token（例如 `123456:ABC-DEF1234...`）                    |
| `TELEGRAM_CHAT_ID`   | ❌ 否 | 接收推送的 Telegram Chat ID                                                |
| `SEND_KEY`           | ❌ 否 | Server酱推送 Key（免费推送到微信公众号）                                   |
| `DINGTALK_TOKEN`     | ❌ 否 | 钉钉机器人 Webhook 的 access_token                                        |
| `BARK_KEY`           | ❌ 否 | Bark 推送 Key（iOS 推送）                                                  |
| `BARK_SERVER`        | ❌ 否 | Bark 服务地址，默认 `https://api.day.app`，自建服务可填写自己的地址。       |
| `BARK_GROUP`         | ❌ 否 | Bark 通知分组，默认 `GLaDOS`。                                             |
| `BARK_BADGE_MODE`    | ❌ 否 | Bark 角标模式：`days` 显示最少剩余天数，`success` 显示成功数，`fail` 显示失败数，`off` 关闭。 |
| `BARK_BADGE`         | ❌ 否 | Bark 固定角标数字。配置后优先于 `BARK_BADGE_MODE`。                        |
| `BARK_ICON`          | ❌ 否 | Bark 通知图标 URL。                                                        |
| `BARK_IMAGE`         | ❌ 否 | Bark 通知配图 URL。                                                        |
| `BARK_ACTION`        | ❌ 否 | Bark 点击动作，例如 `none` 可禁用点击跳转。                                |
| `BARK_CATEGORY`      | ❌ 否 | Bark 自定义通知分类，配合 iOS 通知动作使用。                               |
| `BARK_LOW_DAYS`      | ❌ 否 | 剩余天数低于该值时升级 Bark 通知级别，默认 `7`。                           |
| `BARK_CALL_ON_EXPIRE` | ❌ 否 | Cookie 过期时启用 Bark 电话式提醒：`true` / `false`，默认 `false`。         |
| `BARK_COPY_MODE`     | ❌ 否 | Bark 长按复制内容：`summary` 摘要、`full` 完整报告、`off` 关闭。默认 `summary`。 |
| `BARK_COPY_LIMIT`    | ❌ 否 | Bark 复制内容最大字符数，默认 `800`。                                      |
| `HEARTBEAT_GRACE_MINUTES` | ❌ 否 | 签到后多少分钟仍未成功才告警，默认 `12`。                                 |
| `HEARTBEAT_BARK_LEVEL` | ❌ 否 | 心跳告警 Bark 级别，默认 `timeSensitive`。                                |
| `HEARTBEAT_BARK_SOUND` | ❌ 否 | 心跳告警铃声，默认 `alarm`。                                              |
| `EXCHANGE_ALERT_ENABLED` | ❌ 否 | 是否开启积分可兑换提醒，默认 `true`。                                    |
| `EXCHANGE_BARK_LEVEL` | ❌ 否 | 兑换提醒 Bark 级别，默认 `timeSensitive`。                                |
| `EXCHANGE_BARK_SOUND` | ❌ 否 | 兑换提醒铃声，默认 `bell`。                                               |
| `PUSH_LEVEL`         | ❌ 否 | 推送级别：`all` (默认，每次均推送) 或 `fail_only` (仅有账号签到失败时推送) |
| `GLADOS_USER_AGENT`  | ❌ 否 | 创建当前 `gld:sess` 会话的浏览器 User-Agent。2026-09 新版接口会校验登录设备，UA 不匹配会返回 device-mismatch 导致签到失败；在 GitHub 仓库 Settings → Secrets and variables → **Variables** 里新增 `GLADOS_USER_AGENT` 即可 |
| `CHECKIN_DIAGNOSTIC_ONLY` | ❌ 否 | 设为 `true` 时只读诊断：仅验证 Cookie 能否查询账号状态，不签到、不兑换、不推送。等价于 `RUN_MODE=diagnose` |
| `UPSTREAM_MONITOR_REPO` | ❌ 否 | 上游更新监控跟踪的仓库，默认 `lankerr/2026-glados-checkin`。`RUN_MODE=upstream` 使用 |
| `UPSTREAM_BARK_LEVEL` / `UPSTREAM_BARK_SOUND` | ❌ 否 | 上游更新提醒的 Bark 级别/铃声，默认 `active` / `birdsong` |
| `WEATHER_CITY`       | ❌ 否 | 天气城市，默认 `杭州`。例如 `北京`、`上海`                                |
| `CHECKIN_HOURS`      | ❌ 否 | 自定义签到时间，默认 `09:30,21:30`。多个时间用逗号分隔                    |
| `MONTHLY_GOAL`       | ❌ 否 | 每月签到目标天数，默认 `25`。用于月度目标追踪                              |
| `MOOD_NOTE`          | ❌ 否 | 签到日记内容，每次签到时附带的心情记录                                    |
| `ZODIAC_SIGN`        | ❌ 否 | 星座名称，如 `白羊座`、`天蝎座`。不填则不显示星座运势                    |
| `COUNTDOWN_EVENTS`   | ❌ 否 | 自定义倒数日，格式: `纪念日:11-18,生日:1995-03-15,农历生日:lunar:1995-08-20`（逗号分隔） |
| `COUNTDOWN_BIRTHDAY_LIMIT` | ❌ 否 | 倒数日里最多展示几组生日，默认 `3`，同一天生日会先合并再计算。          |
| `COUNTDOWN_DATE_LIMIT` | ❌ 否 | 倒数日里最多展示几组普通日期，默认 `5`，同一天日期会先合并再计算。      |
| `IMPORTANT_DAY_REMINDER_DAYS` | ❌ 否 | 智能重要日提醒节点，默认 `30,7,3,1,0`。                               |
| `MORNING_TODOS` / `DAILY_TODOS` | ❌ 否 | Bark 每日早报里的今日待办，支持换行或分号分隔。                 |
| `MORNING_REMINDER` / `DAILY_REMINDER` | ❌ 否 | Bark 每日早报里的每日提醒。                              |
| `HABIT_TYPE` | ❌ 否 | Bark 习惯提醒类型，支持 `water`、`stand`、`study`、`exercise`、`sleep`、`medicine`、`eye`、`random`。 |
| `HABIT_DEDUPE_MINUTES` | ❌ 否 | 习惯提醒去重窗口，默认 `20` 分钟。                                    |
| `HABIT_RANDOM_TASKS` | ❌ 否 | 随机小任务列表，支持换行或分号分隔。                                  |
| `*_SHORTCUT_NAME` | ❌ 否 | Bark 通知点击后运行 iOS 快捷指令，例如 `HABIT_SHORTCUT_NAME=学习专注`。 |
| `*_SHORTCUT_INPUT` | ❌ 否 | 快捷指令 input 参数，例如 `text`。                                    |
| `*_SHORTCUT_TEXT` | ❌ 否 | 传给快捷指令的文本内容。                                               |

### 高级微调变量（一般不用改）

以下变量都有合理默认值，只有需要精细控制通知文案长度、分级或临时关闭某类任务时才配置（Actions 部署请配到 **Secrets**，workflow 已全部接线；本地/服务器部署用环境变量即可）：

| 变量 | 默认值 | 说明 |
| ---- | ------ | ---- |
| `BARK_EVENT_BODY_LIMIT` | `480` | Bark 事件类推送（兑换/心跳等）锁屏正文长度上限 |
| `BARK_LEVEL_LOW_DAYS` | `timeSensitive` | 剩余天数低于 `BARK_LOW_DAYS` 时使用的通知级别 |
| `HEARTBEAT_FORCE` | `false` | 手动测试心跳用，填 `true` 忽略时间窗口直接检查 |
| `HABIT_ENABLED` / `ACTIONS_MONITOR_ENABLED` / `UPSTREAM_MONITOR_ENABLED` | `true` | 设为 `false` 可临时关闭对应独立任务 |
| `MORNING_BARK_BODY_LIMIT` / `MORNING_BARK_COPY_LIMIT` | `1200` | 早报正文 / 长按复制的字符上限 |
| `HABIT_BARK_BODY_LIMIT` / `HABIT_BARK_COPY_LIMIT` | `800` | 习惯提醒正文 / 复制上限 |
| `IMPORTANT_DAY_BARK_BODY_LIMIT` / `IMPORTANT_DAY_BARK_COPY_LIMIT` | `1200` | 重要日提醒正文 / 复制上限 |
| `ACTIONS_MONITOR_BARK_BODY_LIMIT` / `ACTIONS_MONITOR_BARK_COPY_LIMIT` | `1200` | Actions 监控正文 / 复制上限 |
| `IMPORTANT_DAY_TITLE` | 自动 | 覆盖重要日提醒标题 |
| `IMPORTANT_DAY_DAYS` | `30,7,3,1,0` | `IMPORTANT_DAY_REMINDER_DAYS` 的别名 |
| `IMPORTANT_DAY_BARK_LEVEL_{URGENT,SOON,EARLY}` | `timeSensitive` / `active` / `passive` | 重要日按临近程度分级 |
| `IMPORTANT_DAY_BARK_SOUND_{URGENT,SOON,EARLY}` | `alarm` / `bell` / `birdsong` | 重要日按临近程度配铃声 |
| `ACTIONS_MONITOR_LEVEL_ERROR` / `ACTIONS_MONITOR_SOUND_ERROR` | `timeSensitive` / `alarm` | 监控 API 自身出错时的提醒级别 |
| `GLADOS_RUN_MODE` | 空 | `RUN_MODE` 的别名，某些环境不便用 `RUN_MODE` 时替代 |

> 💡 **推送渠道可自由组合**：你可以同时配置多个推送渠道，签到结果会同时推送到所有已配置的渠道。详见 [推送渠道说明](#-推送渠道说明)。

---

## 📱 推送渠道说明

本项目支持 **5 种推送渠道**，可按需选择一个或多个：

| 渠道        | 平台         | 费用 | 获取方式                                                        | 需要的变量            |
| ----------- | ------------ | ---- | --------------------------------------------------------------- | --------------------- |
| **PushPlus** | 微信         | 以官方当前套餐为准 | [pushplus.plus](https://www.pushplus.plus) 微信扫码登录获取 Token | `PUSHPLUS_TOKEN`      |
| **Telegram** | Telegram     | 免费 | 通过 @BotFather 创建机器人，获取 Token 和 Chat ID               | `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` |
| **Server酱** | 微信公众号   | 免费 | [sct.ftqq.com](https://sct.ftqq.com) 注册获取 SendKey           | `SEND_KEY`            |
| **钉钉**     | 钉钉         | 免费 | 创建钉钉群机器人，获取 Webhook access_token                     | `DINGTALK_TOKEN`      |
| **Bark**     | iOS          | 免费 | App Store 下载 Bark 应用，复制 Key                              | `BARK_KEY`            |

> 💡 **推荐**：iPhone 用户优先选 **Bark**（免费、原生通知、支持角标/声音/跳转/复制/分级提醒）；跨平台优先选 **Telegram**。PushPlus 是否适合取决于它当前的套餐和预算。
>
> 所有渠道的核心内容一致，PushPlus 和 Telegram 支持 HTML 美化，Server酱和钉钉使用 Markdown 格式，Bark 使用短摘要 + 原生通知增强。

---

## 🔐 认证与诊断

> 本章是 2026-09 之后**最容易踩坑**的部分，第一次配置失败请先读完这里再提 Issue。

### 30 秒速查：我该做什么？

| 现象 | 原因 | 解决 |
| ---- | ---- | ---- |
| 推送显示「设备校验失败」/ `device-mismatch` | Cookie 与运行环境的浏览器指纹不一致 | 配置 [`GLADOS_USER_AGENT`](#-设备校验失败怎么办) |
| 推送显示「会话被拒绝(401/403)」 | Cookie 过期或被官方注销 | 重新登录导出 Cookie，更新 `GLADOS_COOKIE` |
| 推送显示 `please checkin via https://glados.cloud` | 脚本 token 过旧或官方要求人工签到 | 用本项目（token 已改为 `glados.cloud`）；仍失败则人工签到一次 |
| 完全没收到推送 | 渠道没配对 | 跑一次 [`RUN_MODE=notify_test`](#-推送渠道自检notify_test) |
| 不知道 Cookie 到底有没有效 | — | 跑一次 [`RUN_MODE=diagnose`](#-只读诊断diagnose) |
| 上游修了新 bug 却不知道 | — | 加一个 [`RUN_MODE=upstream`](#-上游更新监控upstream) 定时任务 |

### 🍪 Cookie 怎么获取最稳（三种格式都支持）

**方式一：Cookie-Editor「导出 JSON」——最推荐，不会漏字段**

1. 在 [glados.cloud](https://glados.cloud) 登录并打开 Console 页面
2. 点浏览器工具栏的 Cookie-Editor 图标 → 底部 **Export** → 选择 **JSON** 格式
3. 全选复制，直接把**整段 JSON 粘进 `GLADOS_COOKIE`**（GitHub Secret 和本地环境变量都可以）

```json
[
  {"domain": ".glados.cloud", "expirationDate": 1790000000, "hostOnly": false,
   "httpOnly": true, "name": "gld:sess", "sameSite": "lax", "secure": true,
   "session": false, "storeId": null, "value": "eyJ1c2VySWQiOi..."},
  {"domain": ".glados.cloud", "name": "gld:sess.sig", "httpOnly": true,
   "value": "abcdef123456"}
]
```

程序会自动把 JSON 里的 `name`/`value` 拼成请求头格式。**JSON 内部的换行和 `&` 不会被当成多账号分隔符**——整段 JSON 永远只算**一个**账号，这一点不用担心格式化工具把 Cookie 拆成多行。

**方式二：手动拼两个字段（老写法，仍有效）**

```text
gld:sess=你的长字符串; gld:sess.sig=你的短字符串
```

> ⚠️ 分号 `;` 后面必须有一个空格；两个字段都要在。缺 `gld:sess.sig` 时程序会打警告，新版接口可能返回「没有权限」。

**方式三：`Copy value` 只复制单条** —— 会缺 `gld:sess.sig`，程序会告警提示，不推荐。

**多账号怎么写**（非 JSON 格式时）：

| 分隔符 | 写法 | 适用 |
| ------ | ---- | ---- |
| 换行 | 每行一个 Cookie | 最清晰，推荐 |
| `&` | `cookie1&cookie2` | 单行紧凑写法 |

> ⚠️ **JSON 格式只支持单个账号**。整段 JSON 永远只解析出 1 个账号；把两段 JSON 用换行或 `&` 拼在一起会解析失败（日志提示 `Cookie 看起来是 JSON 导出，但解析失败`）。
>
> 需要**多账号**时请改用「手动拼两个字段」的写法，用换行或 `&` 分隔：
>
> ```text
> gld:sess=AAA长串; gld:sess.sig=aaa短串
> gld:sess=BBB长串; gld:sess.sig=bbb短串
> ```
>
> 或者在 Cookie-Editor 里分别导出两个账号的 JSON，各自粘到不同仓库/不同 Secret。

### 📱 设备校验失败怎么办

对应日志/推送里的 `device-mismatch` 提示。

**原理**：2026-09 起 GLaDOS 新版接口不只验 Cookie，还会核对「这个 `gld:sess` 会话是谁创建的」。服务端记录了创建会话时浏览器的 **User-Agent**，签到请求带的 UA 与它不匹配就返回 `device-mismatch`——**重试一万次也不会成功**，所以本项目遇到它会立刻停止，不再浪费请求。

```text
浏览器（登录成功，创建 gld:sess）  →  服务端记下 UA_A
GitHub Actions（Python 脚本签到）  →  请求带 UA_B
UA_A ≠ UA_B  →  ❌ device-mismatch
```

**解决**：把**复制 Cookie 那个浏览器**的 UA 配成 `GLADOS_USER_AGENT`。

获取自己的 UA（任选一种）：

- 浏览器打开 <https://www.whatismybrowser.com/detect/what-is-my-user-agent/> 直接复制
- 或按 F12 → Console 输入 `navigator.userAgent` 回车，复制引号内的内容
- Edge / Chrome / 各类国产浏览器**UA 各不相同**，必须用登录 GLaDOS 的那个浏览器

在 GitHub 上配置（⚠️ **注意位置**）：

1. 仓库 **Settings** → **Secrets and variables** → **Actions**
2. 切到上方的 **Variables** 标签（**不是** New repository secret！）
3. 点 **New repository variable**，Name 填 `GLADOS_USER_AGENT`，Value 粘贴完整 UA
4. 保存后重新 Run workflow 即可

本地/服务器部署写法：

```bash
# UA 里含空格、括号、分号，务必用双引号整体包起来
export GLADOS_USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
```

> 💡 **只改 UA 字符串不够**：新版接口还会核对 `Sec-CH-UA` 系列 Client Hints 头。程序会按你填的 UA 自动重建这些头（Chromium 内核浏览器才附带；Firefox/Safari 的 UA 不会附带，与真实浏览器行为一致），所以你只需要填 `GLADOS_USER_AGENT` 一项。
>
> 💡 不配置也能跑：脚本内置一个默认 UA（`Windows NT 10.0; Win64; x64` 的 Chrome/120），运气好正好匹配就无需处理；**只有收到 device-mismatch 才需要配**。
>
> ⚠️ 换了浏览器、或浏览器自动升级了版本号，UA 会变，需要回来更新这个 Variable。
>
> ⚠️ 手机浏览器也能登录 GLaDOS：如果 Cookie 来自手机，就把手机上那个浏览器的 UA 填进去（可用"请求桌面网站"关掉后的 UA 为准，含 `Mobile` 标记，程序会自动带上 `Sec-CH-UA-Mobile: ?1`）。

### 🧪 只读诊断：`diagnose`

只查登录状态、**绝不签到、绝不兑换、绝不推送**，也不打印任何账号隐私（邮箱等）。适合「Cookie 到底还能不能用」的确认。

**GitHub Actions**：Actions → Run workflow → mode 选 `diagnose`

**本地**：

```bash
# 只读诊断，退出码 0=全部账号可读取，1=有账号失败
RUN_MODE=diagnose python3 checkin.py

# 等价写法（给只想用环境变量的人）
CHECKIN_DIAGNOSTIC_ONLY=true python3 checkin.py
```

日志长这样：

```text
[2026-10-30 09:12:03] 🔎 只读诊断：仅查询登录状态，不签到、不兑换、不推送
[2026-10-30 09:12:03] 浏览器 User-Agent: 已配置
[2026-10-30 09:12:05] ✅ 账号 1: 登录状态查询成功
[2026-10-30 09:12:07] ❌ 账号 2: 会话认证被拒绝；服务端拒绝设备校验；请核对会话和 User-Agent 配置 [code=-2, reason=device-mismatch]
```

> ⚠️ **重要认知**：诊断通过 ≠ 签到一定通过。诊断只验证「会话可读」，签到还要过设备校验这一关。日志末尾会重复提醒这一点。

### 🔔 推送渠道自检：`notify_test`

新配了一个渠道、或者怀疑推送掉了，先跑它。给**每个已配置渠道**（PushPlus / Server酱 / Telegram / 钉钉 / Bark）各发一条测试消息，最后打印汇总。不需要 `GLADOS_COOKIE`。

**GitHub Actions**：Actions → Run workflow → mode 选 `notify_test`

**本地**：

```bash
RUN_MODE=notify_test python3 checkin.py
```

```text
[2026-10-30 09:15:01] 🔔 推送渠道自检开始（只发消息，不签到、不读取 Cookie）...
[2026-10-30 09:15:05] 📱 自检结果: ✅ PushPlus | ✅ Telegram | ❌ Server酱 | ✅ 钉钉 | ✅ Bark
[2026-10-30 09:15:05] ⚠️ 1/5 个渠道失败，请检查对应 Secrets 配置与网络可达性
```

全部通过时末尾是 `✅ 全部 5 个已配置渠道自检通过`；某个渠道抛网络异常时会先打一行 `❌ Telegram 自检异常: ConnectionError`（只打异常类名，不泄漏 token）。

> 💡 自检走的是和真实签到**完全相同**的发送函数，所以「自检成功」就等于真实推送通路没问题；退出码 0 全通过、1 有失败，方便脚本判断。
>
> 💡 没配任何渠道时会直接报错退出，提醒你至少配一个。

### 📡 上游更新监控：`upstream`

本项目是 [lankerr/2026-glados-checkin](https://github.com/lankerr/2026-glados-checkin) 的 fork，同步策略是「看上游改了什么、把逻辑移植过来」。**上游修了认证/接口问题时，你未必知道**——这个任务就是解决这个信息差。

**GitHub Actions**：Actions → Run workflow → mode 选 `upstream`

**cron-job.org** 建议每天早上一次（如 08:00）：

```json
{ "ref": "main", "inputs": { "mode": "upstream" } }
```

行为：

- 发现上游 `main` 有新提交 → Bark 提醒，附 commit 链接、标题、提交时间
- **首次运行只记录基线，不推送**（不然一开就刷屏）
- 同一个 commit 不重复提醒
- 上游 API 挂掉 / 限流 / 仓库改名 → 安全跳过，不误报

推送长这样（标题 + 正文）：

```text
上游更新: 2026-glados-checkin 有新提交

📦 上游仓库有新提交，可能需要移植修复

最新 commit: b3f1c2d4
信息: fix: adapt session validation for glados.cloud (2026-10)
时间: 2026-10-30 16:42:05

操作提示: 按 UPSTREAM_SYNC_RUNBOOK.md 评估并移植；若涉及认证/接口修复（参考 #19/#23），优先处理
```

日志侧的关键输出：

```text
[2026-10-30 08:00:12] 📡 上游更新监控开始...
[2026-10-30 08:00:13]    上游: lankerr/2026-glados-checkin
[2026-10-30 08:00:13]    最新提交: b3f1c2d4 fix: adapt session validation...
[2026-10-30 08:00:13] ✅ 已记录基线 commit b3f1c2d4，后续有新提交才会提醒
```

可选配置（配到 **Secrets**，workflow 里已接线 `${{ secrets.UPSTREAM_* }}`；配在 Variables 不会生效）：

| 变量 | 默认值 | 说明 |
| ---- | ------ | ---- |
| `UPSTREAM_MONITOR_REPO` | `lankerr/2026-glados-checkin` | 想跟踪别的 fork 时改这里 |
| `UPSTREAM_MONITOR_TOKEN` | 自动复用 | 独立限流 token；不设则依次取 `ACTIONS_MONITOR_TOKEN` → `GH_TOKEN` → `GITHUB_TOKEN` |
| `UPSTREAM_BARK_LEVEL` | `active` | 提醒级别 |
| `UPSTREAM_BARK_SOUND` | `birdsong` | 铃声 |
| `UPSTREAM_GROUP_SUFFIX` | `上游` | Bark 分组后缀 |
| `UPSTREAM_MONITOR_ENABLED` | `true` | 设为 `false` 可临时关闭 |

> 💡 提醒依赖 `BARK_KEY`；没配 Bark 时日志会说明并跳过推送（`⚠️ 未配置 BARK_KEY，上游更新仅输出日志`）。

### 🧭 失败原因速查

Cookie 过期告警的末尾，现在会**按账号**附一行针对性的下一步动作（不是泛泛的「请更新 Cookie」）：

| 失败类型 | 告警里的指引 |
| -------- | ------------ |
| `device-mismatch` | 把复制该 Cookie 的浏览器 UA 配到 `GLADOS_USER_AGENT`，重跑签到 |
| `401` / `403` | 重新登录 glados.cloud，Cookie-Editor 导出完整 `gld:sess` + `gld:sess.sig`，先用 `diagnose` 验证 |
| `Automated check-in detected` | 先更新 Cookie 并匹配 UA；仍失败说明官方收紧策略，需人工签到或联系服务方 |
| `please checkin via ...` | 官方要求浏览器人工签到，同上 |
| `code=-2` / `没有权限` | 更新 Secrets 里的 `GLADOS_COOKIE`，用 `diagnose` 验证 |
| 所有域名请求失败 | 检查网络连通性；确认官方域名可达，稍后由重试兜底 |
| 其他未识别 | 看 Actions 日志定位，必要时单独 `diagnose` |

> 💡 另外：遇到 401/403 这类认证拒绝，程序**不会再换域名重放请求**（认证失败时重放到 rocks/network 毫无意义，还可能触发官方风控），日志里会直接说明拒绝原因。

### 🎛 全部运行模式与别名

`RUN_MODE`（或别名 `GLADOS_RUN_MODE`）不区分大小写，`-` 会自动当作 `_`。除主名外还有别名，在 Actions 的 mode 输入框里填别名同样有效：

| 主名 | 可用别名 | 需要 Cookie | 会签到 | 说明 |
| ---- | -------- | ----------- | ------ | ---- |
| `checkin` | `glados`、`glados_checkin` | ✅ | ✅ | 默认模式 |
| `diagnose` | `diagnose_only`、`auth_check` | ✅ | ❌ | 只读诊断 |
| `notify_test` | `push_test`、`test_push` | ❌ | ❌ | 推送渠道自检 |
| `upstream` | `upstream_monitor` | ❌ | ❌ | 上游更新监控 |
| `heartbeat` | `check_heartbeat` | ❌ | ❌ | 签到心跳检查 |
| `morning` | `morning_report`、`daily_report`、`bark_morning` | ❌ | ❌ | Bark 每日早报 |
| `reminder` | `important_day`、`important_days`、`day_reminder` | ❌ | ❌ | 智能重要日提醒 |
| `actions_monitor` | `action_monitor`、`github_actions`、`actions` | ❌ | ❌ | Actions 运行监控 |
| `habit` | `habit_reminder`、`bark_habit` | ❌ | ❌ | 习惯提醒 |

填错名字会直接报 `Unknown RUN_MODE: xxx` 并退出，不会静默跳过。

---

## 🚀 快速部署

<details>
<summary><b>📚 给小白的科普：什么是 Fork、Cookie、Secrets？（新手必看）</b></summary>

> 💡 如果你已经熟悉这些概念，可以跳过这部分直接看 [快速部署步骤](#第一步fork-本仓库)

<details>
<summary><b>🍴 什么是 Fork？</b></summary>

**Fork** = 把别人的项目复制一份到你自己的账号下。

就像复印一份文档，原件还在别人那里，你有一份自己的副本可以随便改。Fork 之后这个项目就属于你了，你可以自己配置和使用。

</details>

<details>
<summary><b>🍪 什么是 Cookie？</b></summary>

**Cookie** = 网站记住你是谁的"通行证"。

当你登录 GLaDOS 后，网站会给你的浏览器一个"通行证"（Cookie），下次访问时浏览器出示这个通行证，网站就知道你是谁了。

我们需要把这个通行证告诉签到程序，这样程序就能"假装"是你去签到。

</details>

<details>
<summary><b>🔐 什么是 Secrets？</b></summary>

**Secrets** = 保险箱，用来存放敏感信息。

你的 Cookie 和 Token 都是隐私信息，不能直接写在代码里（否则别人都能看到）。GitHub Secrets 就像一个保险箱，把这些敏感信息锁起来，只有你的程序运行时才能访问。

</details>

<details>
<summary><b>⚙️ 什么是 GitHub Actions？</b></summary>

**GitHub Actions** = 免费的自动化机器人。

它可以按照你设定的时间表（比如每天 9:30）自动运行程序。你不需要自己的服务器，GitHub 会免费帮你跑代码。

</details>

<details>
<summary><b>▶️ 什么是 Run workflow？</b></summary>

**Run workflow** = 手动测试按钮。

| 按钮             | 作用                                               |
| ---------------- | -------------------------------------------------- |
| **Run workflow** | 立即执行一次（不管现在几点），用于测试配置是否正确 |
| **定时任务**     | 每天 9:30 和 21:30 自动执行，不需要手动操作        |

简单说：点 Run workflow 是**测试**，以后会**自动运行**。

</details>
</details>

---

### 第一步：Fork 本仓库

点击页面右上角的 **Fork** 按钮，将项目复制到你的账号下。

---

### 第二步：获取 Cookie 🍪

> ⚠️ **注意**：GLaDOS 官网已迁移到 **[https://glados.cloud](https://glados.cloud)**，请使用新域名！

#### 2.1 安装 Cookie 扩展

在 **Edge 浏览器** 的扩展商店搜索 cookie，安装 **Cookie-Editor** 或类似的 Cookie 管理扩展：

![Cookie-Editor 扩展](images/cookie-extension.png)

> 💡 **提示**：以下任意一个扩展都可以使用，只要能显示 `gld:sess` 和 `gld:sess.sig` 这两个**新版** Cookie 就行（旧版 `koa:sess` / `koa:sess.sig` 代码仍兼容，但建议更新为新版）！

![可选的 Cookie 扩展](images/cookie-alternative.png)

#### 2.2 登录 GLaDOS 并获取 Cookie

1. 打开 [https://glados.cloud](https://glados.cloud) 并登录
2. 进入 **签到页面**（Console → Checkin）
3. 点击浏览器右上角的 **Cookie-Editor** 扩展图标
4. 找到并复制这两个值（**2026-09 起官方启用新版 `gld:sess` 会话**）：
   - `gld:sess` → 一串很长的字符串
   - `gld:sess.sig` → 一串较短的字符串
   - （旧版 `koa:sess` / `koa:sess.sig` 代码仍兼容，但新版接口建议用 `gld:sess`）

![获取 Cookie](images/glados-cookies.png)

#### 2.3 组合 Cookie（重要！）

**最省事的做法**：直接在 Cookie-Editor 里点 **Export → JSON**，把导出的**整段 JSON 原样粘进 Secret**，程序会自动解析，不用手动拼格式。

如果手动拼两个值，2026-09 起新版接口要求完整的 `gld:sess` + `gld:sess.sig`：

```text
gld:sess=你的长字符串; gld:sess.sig=你的短字符串
```

**正确示例（新版，推荐）**：

```text
gld:sess=eyJ1c2VySWQiOjEyMzQ1Njc4OTB9; gld:sess.sig=abcdef123456
```

> ⚠️ 2026-09 起官方启用了新的 `gld:sess` 会话。如果只包含旧版 `koa:sess`，新版接口会返回「没有权限」，请更新为完整新版 Cookie。旧版 `koa:sess` 仍被代码兼容，但建议尽快切换。

**旧版兼容格式（不推荐）**：

```text
koa:sess=你的长字符串; koa:sess.sig=你的短字符串
```

**常见错误**：

- ❌ 缺少分号 `;`
- ❌ 缺少空格（分号后需要一个空格）
- ❌ 值两边多了引号
- ❌ 复制了多余的空格或换行

#### 2.4 验证你的 Cookie 格式

运行以下 Python 代码验证格式是否正确：

```python
# 将你的 Cookie 粘贴到下面的引号中
cookie = "gld:sess=你的长字符串; gld:sess.sig=你的短字符串"

# 验证（gld:sess 新版优先，koa:sess 旧版兼容）
if "gld:sess=" in cookie and "gld:sess.sig=" in cookie and "; " in cookie:
    print("✅ Cookie 格式正确（新版 gld:sess）！")
elif "koa:sess=" in cookie and "koa:sess.sig=" in cookie and "; " in cookie:
    print("⚠️ Cookie 为旧版 koa:sess，建议更新为 gld:sess 以避免「没有权限」")
else:
    print("❌ Cookie 缺少必要的字段或格式错误")
```

---

### 第三步：配置 GitHub Secrets 🔐

1. 进入你 Fork 的仓库
2. 点击 **Settings**（设置）
3. 左侧菜单找到 **Secrets and variables** → **Actions**
4. 点击右上角 **New repository secret**

![添加 Secret](images/add-secret.png)

添加以下 Secret（至少配置 `GLADOS_COOKIE`，其余为可选推送渠道）：

### 必填配置

| Name            | Value               | 说明     |
| --------------- | ------------------- | -------- |
| `GLADOS_COOKIE` | 第二步组合的 Cookie | 签到凭证 |

### 推送渠道配置（按需选择一个或多个）

| Name                 | Value                | 说明                           |
| -------------------- | -------------------- | ------------------------------ |
| `PUSHPLUS_TOKEN`     | PushPlus Token       | PushPlus 微信推送（推荐）      |
| `SEND_KEY`           | Server酱 SendKey     | Server酱 微信公众号推送        |
| `DINGTALK_TOKEN`     | 钉钉 access_token    | 钉钉群机器人推送               |
| `TELEGRAM_BOT_TOKEN` | Telegram Bot Token   | Telegram 推送                  |
| `TELEGRAM_CHAT_ID`   | Telegram Chat ID     | Telegram 推送                  |
| `BARK_KEY`           | Bark Key             | Bark iOS 推送（iPhone 用户推荐） |

### 可选功能配置

| Name              | Value              | 默认值                | 说明                         |
| ----------------- | ------------------ | --------------------- | ---------------------------- |
| `PUSH_LEVEL`      | `all` 或 `fail_only` | `all`               | 推送级别控制                 |
| `GLADOS_USER_AGENT` | 浏览器 User-Agent（配在 **Variables**） | 内置默认值 | 必须与创建 `gld:sess` 会话的浏览器一致，否则新版接口返回 device-mismatch；粘贴时带引号/带 `User-Agent:` 前缀都能自动容错 |
| `CHECKIN_MAX_ATTEMPTS` | 次数 | `3` | 单次运行内的签到重试次数；认证类失败不会重试，只有网络/验证类异常才重试 |
| `CHECKIN_RETRY_DELAY_SECONDS` | 秒 | `60` | 重试间隔秒数 |
| `EXCHANGE_PLAN` | `plan100`/`plan200`/`plan500`/`off` | `off` | 自动兑换会员天数（上游 #11）。**与上游默认值不同**：上游默认 plan500 自动兑换；本地默认关闭，只提醒不消耗积分，显式配置才会真的兑换 |
| `WEATHER_CITY`    | 城市名称           | `杭州`                | 天气城市                     |
| `CHECKIN_HOURS`   | 时间，逗号分隔     | `09:30,21:30`         | 自定义签到时间               |
| `MONTHLY_GOAL`    | 天数               | `25`                  | 每月签到目标天数             |
| `MOOD_NOTE`       | 文本               | 空                    | 签到日记内容                 |
| `ZODIAC_SIGN`     | 星座名称           | `水瓶座`              | 星座运势                     |
| `COUNTDOWN_EVENTS` | 事件:日期，逗号分隔 | `结婚纪念日:11-18`   | 自定义倒数日；名字包含“生日”会自动计算岁数 |
| `COUNTDOWN_BIRTHDAY_LIMIT` | 数字 | `3` | 倒数日里最多展示几组生日，同一天会先合并 |
| `COUNTDOWN_DATE_LIMIT` | 数字 | `5` | 倒数日里最多展示几组普通日期，同一天会先合并 |
| `BARK_GROUP`      | 分组名             | `GLaDOS`              | Bark 通知分组                |
| `BARK_BADGE_MODE` | `days/success/fail/off` | `days`          | Bark App 角标显示内容        |
| `BARK_LOW_DAYS`   | 天数               | `7`                   | 剩余天数过低时升级提醒       |
| `BARK_CALL_ON_EXPIRE` | `true/false`  | `false`               | Cookie 过期时电话式提醒      |
| `MORNING_TODOS` / `DAILY_TODOS` | 文本，换行或分号分隔 | 空 | Bark 每日早报待办 |
| `MORNING_REMINDER` / `DAILY_REMINDER` | 文本 | 空 | Bark 每日提醒 |

> 💡 **配置说明**：
> - **必填配置**：必须配置，否则无法签到
> - **推送渠道**：至少配置一个，否则签到结果只在 Actions 日志中可见
> - **可选功能**：不配置则使用默认值，按需自定义

> 💡 至少配置一个推送渠道，否则签到结果只在 Actions 日志中可见。

> ⚠️ **别忘了 Variables**：如果签到返回 `device-mismatch`，需要切到 **Variables** 标签新增 `GLADOS_USER_AGENT`（不是 Secret！）。详见 [认证与诊断](#-认证与诊断)。

---

### 第四步：获取推送 Token（可选）📱

<details>
<summary><b>PushPlus 微信推送（推荐）</b></summary>

1. 访问 [https://www.pushplus.plus](https://www.pushplus.plus)
2. 点击右上角 **登录**，使用微信扫码登录

![PushPlus 扫码登录](images/pushplus-checkin.png)

3. 登录后点击 **发送消息** → **一对一消息**
4. 复制页面上显示的 **Token**（类似 `05c3****dd36` 的字符串）

![获取 Token](images/pushplus-token.png)

5. 将 Token 添加到 GitHub Secrets，Name 填 `PUSHPLUS_TOKEN`

</details>

<details>
<summary><b>Telegram 推送</b></summary>

1. 在 Telegram 中搜索 [@BotFather](https://t.me/BotFather)，发送 `/newbot` 创建机器人
2. 获取 Bot Token（格式类似 `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`）
3. 搜索 [@userinfobot](https://t.me/userinfobot) 获取你的 Chat ID
4. 将 Token 和 Chat ID 分别添加到 GitHub Secrets 的 `TELEGRAM_BOT_TOKEN` 和 `TELEGRAM_CHAT_ID`

</details>

<details>
<summary><b>Server酱推送</b></summary>

1. 访问 [https://sct.ftqq.com](https://sct.ftqq.com) 注册登录
2. 在 **Key** 页面复制你的 SendKey
3. 将 SendKey 添加到 GitHub Secrets，Name 填 `SEND_KEY`

</details>

<details>
<summary><b>钉钉机器人推送</b></summary>

1. 在钉钉群中添加自定义机器人（群设置 → 智能群助手 → 添加机器人 → 自定义）
2. 获取 Webhook 地址中的 `access_token` 参数
3. 将 Token 添加到 GitHub Secrets，Name 填 `DINGTALK_TOKEN`

</details>

<details>
<summary><b>Bark 推送（iOS 推荐）</b></summary>

1. 在 App Store 搜索并下载 **Bark** 应用（[App Store 链接](https://apps.apple.com/app/bark/id1403753865)）

2. 打开 Bark 应用，首页最上方会显示你的 **Key**（类似 `abc123def456` 的字符串），长按即可复制
3. 将 Key 添加到 GitHub Secrets，Name 填 `BARK_KEY`

只配置 `BARK_KEY` 就可以使用增强版默认策略：

- 签到成功：安静推送，通知摘要只保留账号、积分、剩余天数等关键信息
- 签到失败：自动升级为时效性提醒，并点击跳转到 GitHub Actions
- Cookie 过期：自动升级提醒，并点击跳转到 GLaDOS 签到页
- App 角标：默认显示所有账号里最少的剩余天数
- 长按通知：默认复制本次签到摘要，避免请求体过大导致 Bark 返回 413

高级玩法可以继续添加这些 Secret：

| Name | 默认值 | 说明 |
| ---- | ------ | ---- |
| `BARK_SERVER` | `https://api.day.app` | Bark 服务地址，自建 Bark Server 时使用 |
| `BARK_GROUP` | `GLaDOS` | Bark 通知分组 |
| `BARK_BADGE_MODE` | `days` | 角标模式：`days` / `success` / `fail` / `off` |
| `BARK_BADGE` | 空 | 固定角标数字，设置后覆盖角标模式 |
| `BARK_ICON` | 空 | 通知图标 URL |
| `BARK_IMAGE` | 空 | 通知配图 URL |
| `BARK_ACTION` | 空 | 点击动作，例如 `none` 可禁用跳转 |
| `BARK_CATEGORY` | 空 | 自定义通知分类，配合 iOS 通知动作 |
| `BARK_LOW_DAYS` | `7` | 剩余天数小于等于该值时升级提醒 |
| `BARK_LEVEL_SUCCESS` | `passive` | 成功签到的通知级别 |
| `BARK_LEVEL_FAIL` | `timeSensitive` | 签到失败的通知级别 |
| `BARK_LEVEL_EXPIRED` | `timeSensitive` | Cookie 过期的通知级别 |
| `BARK_SOUND_SUCCESS` | `birdsong` | 成功签到铃声 |
| `BARK_SOUND_FAIL` | `alarm` | 失败铃声 |
| `BARK_SOUND_EXPIRED` | `alarm` | Cookie 过期铃声 |
| `BARK_URL_SUCCESS` | GLaDOS 签到页 | 成功通知点击跳转地址 |
| `BARK_URL_FAIL` | 当前仓库 Actions 页 | 失败通知点击跳转地址 |
| `BARK_URL_EXPIRED` | GLaDOS 签到页 | Cookie 过期通知点击跳转地址 |
| `BARK_CALL_ON_EXPIRE` | `false` | Cookie 过期时是否启用电话式提醒 |
| `BARK_CRITICAL_ON_EXPIRE` | `false` | Cookie 过期时是否使用 critical 级别 |
| `BARK_AUTO_COPY` | `false` | 是否自动复制摘要（受 iOS 限制，通常需要交互） |
| `BARK_COPY_MODE` | `summary` | 长按复制内容：`summary` / `full` / `off` |
| `BARK_COPY_LIMIT` | `800` | 复制内容最大字符数。若 Bark 返回 413，请降低该值或设为 `off` |
| `BARK_ARCHIVE` | `true` | 是否保存到 Bark 历史记录 |
| `BARK_TTL` | 空 | 推送保留时间（秒） |
| `BARK_VOLUME` | 空 | critical 提醒音量，范围 `0`-`10` |

> 💡 **Bark 优势**：
> - ✅ 完全免费，无任何限制
> - ✅ iOS 原生推送，及时稳定
> - ✅ 不耗电，轻量级
> - ✅ 支持自定义铃声、分组、角标、跳转、复制和分级提醒
>
> 📱 **下载地址**：[App Store - Bark](https://apps.apple.com/app/bark/id1403753865)

</details>

---

### 第五步：启用 Actions ⚡

1. 进入你 Fork 仓库的 **Actions** 标签页
2. 如果看到黄色提示，点击 **I understand my workflows, go ahead and enable them**
3. 点击左侧的 **GLaDOS 2026 Checkin**
4. 点击右侧 **Run workflow** 按钮手动测试一次

> 💡 **建议顺序**：先跑 `mode=notify_test` 确认推送渠道都通，再跑 `mode=diagnose` 确认 Cookie 有效，最后跑默认的 `mode=checkin`。三步各看一眼日志，问题能在 1 分钟内定位。

![启用 Actions](images/workflow.png)

> [!IMPORTANT]
>
> 由于 GitHub Actions 对新仓库的定时任务有限制（[详见说明](#️-为什么-github-actions-定时不可靠)），我们推荐使用 **cron-job.org** 这项免费服务来触发签到。

---

## ⭐ 推荐方案：cron-job.org 配置定时

### 推荐任务总览

建议在 cron-job.org 中创建多个独立任务，每个任务只做一件事，避免 Bark 早报和 GLaDOS 签到重复触发：

| 时间 | 任务 | Raw Body |
|------|------|----------|
| **07:30** | Bark 每日早报 | `{ "ref": "main", "inputs": { "mode": "morning" } }` |
| **08:00** | 上游更新监控（可选） | `{ "ref": "main", "inputs": { "mode": "upstream" } }` |
| **09:30** | GLaDOS 早签到 | `{ "ref": "main", "inputs": { "mode": "checkin" } }` |
| **09:45** | GLaDOS 早签到心跳 | `{ "ref": "main", "inputs": { "mode": "heartbeat" } }` |
| **10:30** | Bark 喝水提醒 | `{ "ref": "main", "inputs": { "mode": "habit", "habit_type": "water" } }` |
| **15:30** | Bark 护眼提醒 | `{ "ref": "main", "inputs": { "mode": "habit", "habit_type": "eye" } }` |
| **20:30** | Bark 智能重要日提醒 | `{ "ref": "main", "inputs": { "mode": "reminder" } }` |
| **21:30** | GLaDOS 晚签到 | `{ "ref": "main", "inputs": { "mode": "checkin" } }` |
| **21:45** | GLaDOS 晚签到心跳 | `{ "ref": "main", "inputs": { "mode": "heartbeat" } }` |
| **22:05** | Bark GitHub Actions 监控 | `{ "ref": "main", "inputs": { "mode": "actions_monitor" } }` |
| **23:20** | Bark 睡觉提醒 | `{ "ref": "main", "inputs": { "mode": "habit", "habit_type": "sleep" } }` |

> 💡 `mode=morning`、`mode=reminder`、`mode=actions_monitor`、`mode=upstream` 和 `mode=habit` 都是独立任务，不会读取 `GLADOS_COOKIE`，也不会执行签到。

### 配置步骤

#### 第一步：获取 GitHub Personal Access Token

1. 访问 [https://github.com/settings/tokens](https://github.com/settings/tokens)
2. 点击 **Generate new token** → **Generate new token (classic)**
3. 按下图配置：

![GitHub Token 设置](images/github_access_tokens.png)

| 选项           | 值                              |
| -------------- | ------------------------------- |
| **Name**       | `glados-cron`（任意名称）       |
| **Expiration** | 选择 90 天或更久                |
| **勾选权限**   | ✅ **workflow**（在 repo 下方） |

4. 点击底部 **Generate token**
5. **立即复制生成的 token**（格式类似 `ghp_1234567890abcdef...`，只显示一次！）

> 💡 Token 示例：`ghp_NXLTUqT51BFfilsaZNlaVstacNnkZc4PYCNa`

#### 第二步：注册 cron-job.org

1. 访问 [https://cron-job.org](https://cron-job.org) 注册账号（免费）
2. 注册后登录，点击 **Create Cronjob** 创建任务

#### 第三步：创建早签到任务（9:30）

![创建 Cron 任务](images/create_corn_job.png)

按照以下配置填写：

**基本信息**：

| 选项      | 填写                                                                                                   |
| --------- | ------------------------------------------------------------------------------------------------------ |
| **Title** | `GLaDOS 早签到`                                                                                        |
| **URL**   | `https://api.github.com/repos/你的用户名/2026-glados-checkin/actions/workflows/checkin.yml/dispatches` |

> ⚠️ **重要**：把 `你的用户名` 改成你的 GitHub 用户名！比如 `lankerr`

**执行时间**：选择每天 **09:30**（Asia/Shanghai 时区）

**高级配置**（点击 Advanced 展开）：

![高级配置](images/cron_advanced.png)

| 选项               | 值            |
| ------------------ | ------------- |
| **Request method** | POST          |
| **Time zone**      | Asia/Shanghai |

**请求头（Headers）**：点击 "+ 添加" 添加三行：

| Key             | Value                            |
| --------------- | -------------------------------- |
| `Accept`        | `application/vnd.github.v3+json` |
| `Authorization` | `token 你复制的GitHub_Token`     |
| `Content-Type`  | `application/json`               |

> ⚠️ **注意**：Authorization 的值是 `token ` + **空格** + 你的 Token，例如：`token ghp_NXLTUqT51BFfilsaZNlaVstacNnkZc4PYCNa`

**请求体（Request body）**：选择 Raw Body，填入：

```json
{ "ref": "main", "inputs": { "mode": "checkin" } }
```

![常用配置预览](images/cron_common.png)

配置完成后点击 **Save** 保存。

#### 第四步：创建晚签到任务（21:30）

复制早签到任务，创建第二个任务：

- Title 改为 `GLaDOS 晚签到`
- 执行时间改为 **21:30**
- 其他配置完全相同

#### 第五步：创建 Bark 每日早报任务（07:30，可选）

每日早报是独立 Bark 通知任务，不会触发 GLaDOS 签到，也不需要 `GLADOS_COOKIE`。你只需要在 GitHub Secrets 中配置 `BARK_KEY`。

复制早签到任务，创建一个新任务：

| 选项 | 值 |
|------|----|
| **Title** | `Bark 每日早报` |
| **执行时间** | **07:30**，Time zone 选择 `Asia/Shanghai` |
| **Request method** | POST |
| **Headers** | 和签到任务完全相同 |
| **Raw Body** | `{ "ref": "main", "inputs": { "mode": "morning" } }` |

早报可选 Secrets：

| Secret | 说明 |
|--------|------|
| `MORNING_TODOS` / `DAILY_TODOS` | 今日待办，支持换行或分号分隔 |
| `MORNING_REMINDER` / `DAILY_REMINDER` | 每日提醒 |
| `MORNING_TITLE` | 早报标题，默认 `每日早报` |
| `MORNING_BARK_URL` | 点击通知打开的 URL，可填网页或 `shortcuts://` |

#### 第六步：测试验证

1. 在任务列表点击 **Test run** 测试
2. 成功会显示 **204 No Content** ✅

![测试成功](images/cron_success.png)

3. 到 GitHub 仓库的 **Actions** 页面查看，应该有新的运行记录

#### 第七步：创建心跳监控任务（可选但推荐）

心跳监控用于解决“cron-job.org 或 GitHub Actions 没触发，但你不知道”的问题。它不会重新签到，只检查本地缓存里是否已有本轮成功签到记录。

复制早签到任务，创建两个心跳任务：

| Title | 执行时间 | Raw Body |
| ----- | -------- | -------- |
| `GLaDOS 早签到心跳` | **09:45** | `{ "ref": "main", "inputs": { "mode": "heartbeat" } }` |
| `GLaDOS 晚签到心跳` | **21:45** | `{ "ref": "main", "inputs": { "mode": "heartbeat" } }` |

> 💡 心跳告警默认在签到时间后 `12` 分钟开始生效。你可以通过 Secret `HEARTBEAT_GRACE_MINUTES` 调整，例如设置为 `15`。

> ⚠️ 心跳任务要晚于签到任务执行。推荐 `09:30` 签到、`09:45` 心跳；`21:30` 签到、`21:45` 心跳。

---

### 🚨 常见陷阱与错误

| 错误                         | 现象         | 原因                   | 解决方法                                       |
| ---------------------------- | ------------ | ---------------------- | ---------------------------------------------- |
| **401 Unauthorized**         | 认证失败     | Authorization 格式错误 | 必须是 `token ghp_xxx`，注意 `token ` 后有空格 |
| **422 Unprocessable Entity** | 请求无法处理 | Body 缺少 ref 参数     | 改为 `{"ref": "main"}`                         |
| Accept 被截断                | 配置错误     | 输入框显示不全         | 完整值：`application/vnd.github.v3+json`       |
| Token 有空格                 | 认证失败     | Token 被意外截断       | Token 是连续字符串，中间不能有空格             |
| 权限不足                     | 403 错误     | Token 无 workflow 权限 | 重新生成 Token，勾选 workflow 权限             |

> 💡 **小贴士**：遇到 401/422 错误时，先检查上面三行 Headers 是否完全正确！

**🎉 完成！** 定时任务会每天自动查积分并推送签到提醒（附官网直达链接），你打开提醒里的链接在官网点一下签到即可入账。提醒触发时间默认为 9:30 / 21:30。

---

## 💻 本地/独立服务器部署教程

如果你有自己的长期运行的电脑（如树莓派、软路由、VPS 等），也可以非常简单地在本地运行：

### 第一步：安装依赖

首先确保你已经安装了 Python 3，然后安装依赖库：

```bash
git clone https://github.com/你的用户名/2026-glados-checkin.git
cd 2026-glados-checkin
pip install -r requirements.txt
```

### 第二步：配置并运行

使用环境变量传递 Cookie 并直接运行 Python 脚本：

```bash
# 必填：配置 Cookie（2026-09 新版用 gld:sess；旧版 koa:sess 亦可兼容）
export GLADOS_COOKIE="gld:sess=xxxxxx; gld:sess.sig=yyyyyy"

# 可选：配置推送渠道（按需选择一个或多个）
export PUSHPLUS_TOKEN="xxx"
export SEND_KEY="xxx"
export DINGTALK_TOKEN="xxx"
export TELEGRAM_BOT_TOKEN="xxx"
export TELEGRAM_CHAT_ID="yyy"
export BARK_KEY="zzz"
export BARK_BADGE_MODE="days"

# 可选：推送级别
export PUSH_LEVEL="all"  # 或 "fail_only"

# 执行签到（兼容入口）
python3 checkin.py

# 也可以使用标准 Python 包入口
python3 -m glados_checkin

# 可选：只运行心跳监控
RUN_MODE=heartbeat python3 checkin.py

# 可选：只读诊断 Cookie（不签到、不兑换、不推送）
RUN_MODE=diagnose python3 checkin.py

# 可选：推送渠道自检（给所有已配置渠道各发一条测试，不需要 GLADOS_COOKIE）
RUN_MODE=notify_test python3 checkin.py

# 可选：上游更新监控（lankerr 仓库有新提交时 Bark 提醒，建议每天一次）
RUN_MODE=upstream python3 checkin.py

# 可选：只发送 Bark 每日早报（不需要 GLADOS_COOKIE）
RUN_MODE=morning python3 checkin.py

# 可选：只发送 Bark 习惯提醒（不需要 GLADOS_COOKIE）
RUN_MODE=habit HABIT_TYPE=water python3 checkin.py
```

### 第三步：设置定时任务 (Cron)

通过 `crontab -e` 配置每天自动执行（例如每天早上 9:30 和晚上 21:30）：

```bash
# 早签到 9:30
30 9 * * * export GLADOS_COOKIE="gld:sess=xxx..."; cd /path/to/2026-glados-checkin && python3 checkin.py >> glados.log 2>&1

# 晚签到 21:30
30 21 * * * export GLADOS_COOKIE="gld:sess=xxx..."; cd /path/to/2026-glados-checkin && python3 checkin.py >> glados.log 2>&1
```

> 💡 **提示**：如果配置了多个环境变量，建议写一个 shell 脚本来管理，避免 crontab 行过长。

---

## 🌅 Bark 独立每日早报

每日早报是独立 Bark 通知任务，不依赖 GLaDOS Cookie。只需要配置 `BARK_KEY`，然后用 `RUN_MODE=morning` 运行。

它和签到完全分开：

| 模式 | 用途 | 是否需要 `GLADOS_COOKIE` | 是否会签到 |
|------|------|--------------------------|------------|
| `checkin` | GLaDOS 签到 | 需要 | 会 |
| `heartbeat` | 签到心跳检查 | 不需要 | 不会 |
| `morning` | Bark 每日早报 | 不需要 | 不会 |
| `reminder` | Bark 智能重要日提醒 | 不需要 | 不会 |
| `actions_monitor` | Bark GitHub Actions 监控 | 不需要 | 不会 |
| `habit` | Bark 习惯提醒 | 不需要 | 不会 |
| `upstream` | 上游仓库更新监控（Bark 提醒） | 不需要 | 不会 |
| `notify_test` | 推送渠道自检 | 不需要 | 不会 |
| `diagnose` | Cookie 只读诊断 | 需要 | 不会 |

推荐在 cron-job.org 里触发 GitHub Actions 时传：

```json
{"ref":"main","inputs":{"mode":"morning"}}
```

推荐时间：每天 **07:30**，Time zone 选择 `Asia/Shanghai`。

早报目前会自动整合：

- 天气、穿衣建议、生活指数
- 农历、节假日、倒数日
- 今日一句、英文名言
- 今日待办、每日提醒

可选配置：

| 变量 | 说明 |
|------|------|
| `MORNING_TITLE` | 早报标题，默认 `每日早报` |
| `MORNING_TODOS` / `DAILY_TODOS` | 今日待办，支持换行或分号分隔 |
| `MORNING_REMINDER` / `DAILY_REMINDER` | 每日提醒 |
| `MORNING_BARK_LEVEL` | Bark 级别，默认 `active` |
| `MORNING_BARK_SOUND` | Bark 声音，默认 `birdsong` |
| `MORNING_BARK_URL` | 点击通知打开的 URL，可填网页或 Shortcuts URL |
| `MORNING_GROUP_SUFFIX` | Bark 分组后缀，默认 `早报` |
| `MORNING_BARK_BODY_LIMIT` | 锁屏正文长度，默认 `1200` |
| `MORNING_BARK_COPY_LIMIT` | 复制内容长度，默认 `1200` |

### Bark 习惯提醒

习惯提醒是独立 Bark 任务，适合做喝水、起身活动、护眼、学习、运动、睡觉等小提醒。不需要 `GLADOS_COOKIE`，只需要 `BARK_KEY`。

cron-job.org 触发 GitHub Actions 时传：

```json
{"ref":"main","inputs":{"mode":"habit","habit_type":"water"}}
```

常用 Raw Body 示例：

| 习惯 | Raw Body |
|------|----------|
| 喝水 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"water"}}` |
| 起身活动 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"stand"}}` |
| 护眼 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"eye"}}` |
| 学习 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"study"}}` |
| 运动 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"exercise"}}` |
| 睡觉 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"sleep"}}` |
| 用药 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"medicine"}}` |
| 随机小任务 | `{"ref":"main","inputs":{"mode":"habit","habit_type":"random"}}` |

自定义标题、正文和点击跳转：

```json
{
  "ref": "main",
  "inputs": {
    "mode": "habit",
    "habit_type": "study",
    "habit_title": "学习提醒",
    "habit_message": "开始 25 分钟专注学习，先完成一个小章节。",
    "habit_url": "shortcuts://run-shortcut?name=学习专注"
  }
}
```

可选配置：

| 变量 / 输入 | 说明 |
|-------------|------|
| `habit_type` / `HABIT_TYPE` | 提醒类型：`water`、`stand`、`study`、`exercise`、`sleep`、`medicine`、`eye`、`random` |
| `habit_title` / `HABIT_TITLE` | 自定义标题 |
| `habit_message` / `HABIT_MESSAGE` | 自定义正文 |
| `habit_url` / `HABIT_BARK_URL` | 点击通知打开的 URL，可填网页或 `shortcuts://`；只想运行快捷指令时也可以用 `shortcut_name` |
| `HABIT_BARK_LEVEL` | Bark 级别，默认按类型决定 |
| `HABIT_BARK_SOUND` | Bark 铃声，默认按类型决定 |
| `HABIT_GROUP_SUFFIX` | Bark 分组后缀，默认 `习惯` |
| `HABIT_DEDUPE_MINUTES` | 同类提醒去重窗口，默认 `20` 分钟 |
| `habit_force` / `HABIT_FORCE` | 手动测试用，填 `true` 会忽略去重直接推送 |
| `HABIT_RANDOM_TASKS` | 随机小任务列表，支持换行或分号分隔 |

> 💡 如果你要在 cron-job.org 配多个习惯提醒，推荐每个任务都在 Raw Body 里写 `habit_type`，不要只靠 GitHub Secrets 里的 `HABIT_TYPE`，这样每个任务可以各发各的提醒。

### iOS 快捷指令联动

Bark 通知可以点击打开 URL。本项目现在支持用 `*_SHORTCUT_NAME` 自动生成 `shortcuts://run-shortcut?...`，不用手写很长的 Shortcuts URL。

优先级规则：

```text
显式 *_BARK_URL > 自动生成 shortcuts:// > 默认 URL
```

也就是说，如果你已经配置了 `HABIT_BARK_URL`、`IMPORTANT_DAY_BARK_URL` 这类 URL，原来的行为不会变；只有没写 URL 时，才会用快捷指令名称自动生成跳转。

cron-job.org Raw Body 示例：

```json
{
  "ref": "main",
  "inputs": {
    "mode": "habit",
    "habit_type": "study",
    "habit_title": "学习提醒",
    "habit_message": "开始 25 分钟专注学习。",
    "shortcut_name": "学习专注",
    "shortcut_input": "text",
    "shortcut_text": "开始 25 分钟专注学习。"
  }
}
```

如果你想在 GitHub Secrets 里长期配置，也可以这样填：

| 场景 | Secret 示例 |
|------|-------------|
| 习惯提醒 | `HABIT_SHORTCUT_NAME=学习专注` |
| 每日早报 | `MORNING_SHORTCUT_NAME=打开今日计划` |
| 重要日提醒 | `IMPORTANT_DAY_SHORTCUT_NAME=打开备忘录` |
| Actions 监控 | `ACTIONS_MONITOR_SHORTCUT_NAME=打开Actions排查` |
| 心跳告警 | `HEARTBEAT_SHORTCUT_NAME=检查自动化` |
| 兑换提醒 | `EXCHANGE_SHORTCUT_NAME=打开GLaDOS积分` |

可选传参：

| 变量 / input | 说明 |
|--------------|------|
| `shortcut_name` / `*_SHORTCUT_NAME` | 快捷指令名称 |
| `shortcut_input` / `*_SHORTCUT_INPUT` | Shortcuts 的 `input` 参数，例如 `text` |
| `shortcut_text` / `*_SHORTCUT_TEXT` | 传给快捷指令的文本 |

生成效果示例：

```text
shortcuts://run-shortcut?name=%E5%AD%A6%E4%B9%A0%E4%B8%93%E6%B3%A8&input=text&text=%E5%BC%80%E5%A7%8B+25+%E5%88%86%E9%92%9F%E4%B8%93%E6%B3%A8%E5%AD%A6%E4%B9%A0%E3%80%82
```

> 💡 不要把私人快捷指令名称写死在代码里。推荐在 cron-job.org 的 Raw Body 或 GitHub Secrets 里配置，这样不同提醒可以打开不同快捷指令。

### 倒数日和生日配置

`COUNTDOWN_EVENTS` 会同时出现在 GLaDOS 签到报告和 Bark 每日早报里。多个事件用英文逗号分隔：

```text
生日:1995-06-09,农历生日:lunar:1995-08-20,结婚纪念日:11-18,域名到期:2026-12-31
```

| 写法 | 说明 |
|------|------|
| `生日:1995-06-09` | 公历生日，每年提醒，并自动显示出生年月、属相和届时几岁 |
| `生日:06-09` | 公历生日，每年提醒，但不计算岁数 |
| `自己农历生日:lunar:1995-08-20` | 农历生日，每年换算到对应阳历日期，并自动显示出生年月、属相和届时几岁 |
| `农历生日:lunar:08-20` | 农历生日，每年提醒，但不计算岁数 |
| `结婚纪念日:11-18` | 每年重复倒数日，只倒计时，不自动算周年 |
| `域名到期:2026-12-31` | 固定公历日期，到期后显示已过去天数 |

> 💡 只有事件名里包含“生日”才会自动计算岁数；带出生年份的生日会自动显示出生年月和属相。其他日期不会误算“几岁”或“周年”。农历日期支持 `1900-2100` 年，闰月可写成 `农历生日:lunar:1995-闰8-20`。

通知示例：

```text
🗓 倒数日:
🎂 生日提醒:
  自己、媳妇生日：出生 1992年02月，属猴；农历2027年02月01日 / 阳历2027年03月08日，35 岁，还有 273 天
  ... 还有 2 组生日已收起，最近一组还有 310 天

📅 重要日期:
  结婚纪念日：11月18日，还有 163 天
```

> 💡 农历生日优先使用 `lunar-python` 计算，依赖已写入 `requirements.txt`；GitHub Actions 会自动安装。本地运行前请执行 `pip install -r requirements.txt`。

> 💡 生日太多时默认只展示最近 3 组，可以用 `COUNTDOWN_BIRTHDAY_LIMIT` 调整；普通日期默认最多展示 5 组，可以用 `COUNTDOWN_DATE_LIMIT` 调整。同一天的生日或普通日期会先合并，再计算展示上限。

### 智能重要日提醒

智能重要日提醒是独立 Bark 任务，只在重要日期命中提醒节点时推送，不会每天刷屏。它复用 `COUNTDOWN_EVENTS`，和每日早报、GLaDOS 签到共用同一份生日/纪念日配置。

cron-job.org 触发 GitHub Actions 时传：

```json
{"ref":"main","inputs":{"mode":"reminder"}}
```

推荐时间：每天 **20:30**，Time zone 选择 `Asia/Shanghai`。

默认提醒节点：

```text
30,7,3,1,0
```

也就是重要日还有 30 天、7 天、3 天、1 天、当天时才单独推送。可在 GitHub Secrets 里配置：

| 变量 | 说明 |
|------|------|
| `IMPORTANT_DAY_REMINDER_DAYS` | 提醒节点，默认 `30,7,3,1,0` |
| `IMPORTANT_DAY_BARK_URL` | 点击通知打开的 URL，可填备忘录、网页或 Shortcuts URL |
| `IMPORTANT_DAY_GROUP_SUFFIX` | Bark 分组后缀，默认 `重要日` |
| `IMPORTANT_DAY_FORCE` | 手动测试用，填 `true` 会忽略节点直接推送，测试后建议删除 |

推送示例：

```text
🎯 智能重要日提醒

自己、媳妇生日：出生 1992年02月，属猴；农历2027年02月01日 / 阳历2027年03月08日，35 岁，还有 273 天
🎁 提前记一下，适合开始想礼物和行程。
```

> 💡 倒数日列表会先把同一天的生日合并，例如 `自己农历生日` 和 `媳妇农历生日` 同一天时，会展示为 `自己、媳妇生日`。`COUNTDOWN_BIRTHDAY_LIMIT` 和 `COUNTDOWN_DATE_LIMIT` 现在按合并后的“组数”计算。

### GitHub Actions 监控

GitHub Actions 监控是独立 Bark 任务，用来查看最近一次 workflow 运行结果。成功会推送最新一次运行摘要；失败会按连续失败次数升级提醒，并且点击通知直达 Actions 运行页面。

项目 workflow 已设置 `run-name: mode=...`，所以通知里会尽量展示最近一次运行的模式，例如 `checkin`、`morning`、`reminder`。监控任务会跳过 `actions_monitor` 自己，避免“监控自己成功”把真正的签到结果挤掉。

cron-job.org 触发 GitHub Actions 时传：

```json
{"ref":"main","inputs":{"mode":"actions_monitor"}}
```

推荐时间：

- 想及时发现失败：每 **1-3 小时** 触发一次，Time zone 选择 `Asia/Shanghai`。
- 只想看当天汇总：每天 **22:05** 触发一次，放在晚签到和心跳之后。

> 💡 如果只每天触发一次，而失败后又有一次成功运行，监控会看到“最新一次成功”。想尽早抓到失败，就把 Actions 监控任务设成每 1-3 小时一次。

成功推送示例：

```text
🤖 GitHub Actions 监控

工作流: GLaDOS 2026 Checkin
状态: 成功
分支: main
模式: checkin
运行号: #123
开始时间: 2026年06月09日 21:00
耗时: 1分23秒

✅ 最新一次 workflow 运行成功。
```

失败策略：

```text
失败 1 次：active + bell
连续失败 2 次：timeSensitive
连续失败 3 次及以上：alarm
```

可选配置：

| 变量 | 说明 |
|------|------|
| `ACTIONS_MONITOR_REPO` | 要监控的仓库，默认当前仓库，例如 `ofobike/2026-glados-checkin` |
| `ACTIONS_MONITOR_WORKFLOW` | 要监控的 workflow 文件名，默认 `checkin.yml` |
| `ACTIONS_MONITOR_TOKEN` | 监控其他私有仓库时使用；监控当前仓库通常不用配置 |
| `ACTIONS_MONITOR_FETCH_LIMIT` | 拉取最近多少条运行记录，默认 `10` |
| `ACTIONS_MONITOR_FORCE` | 手动测试用，填 `true` 会忽略去重直接推送，测试后建议删除 |
| `ACTIONS_MONITOR_BARK_URL` | 自定义点击跳转 URL，不填则打开对应 Actions 运行页 |
| `ACTIONS_MONITOR_GROUP_SUFFIX` | Bark 分组后缀，默认 `Actions` |
| `ACTIONS_MONITOR_LEVEL_SUCCESS` | 成功通知级别，默认 `active` |
| `ACTIONS_MONITOR_LEVEL_FAILURE` | 首次失败通知级别，默认 `active` |
| `ACTIONS_MONITOR_LEVEL_FAILURE_REPEAT` | 连续失败通知级别，默认 `timeSensitive` |
| `ACTIONS_MONITOR_SOUND_SUCCESS` | 成功通知铃声，默认 `birdsong` |
| `ACTIONS_MONITOR_SOUND_FAILURE` | 首次失败铃声，默认 `bell` |
| `ACTIONS_MONITOR_SOUND_FAILURE_REPEAT` | 连续失败 3 次及以上铃声，默认 `alarm` |

> 💡 同一个 run 默认只提醒一次，避免 cron-job.org 高频触发时重复刷屏。

---

## ❄️ NixOS 服务配置

本项目提供了标准的 Nix Flake，你可以直接作为 inputs 引入，系统会自动管理 Python 环境和依赖包。

### 使用方法 (Flakes)

在你的 `flake.nix` 中引入本项目：

```nix
{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    glados-checkin.url = "github:lankerr/2026-glados-checkin"; # 若本地测试可改写为 path:/绝对路径
  };

  outputs = { self, nixpkgs, glados-checkin, ... }: {
    nixosConfigurations.my-server = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        # 引入 glados-checkin 的 NixOS 模块
        glados-checkin.nixosModules.default

        ({ config, pkgs, ... }: {
          # 配置服务
          services.glados-checkin = {
            enable = true;
            cookie = "gld:sess=xxx; gld:sess.sig=yyy"; # 2026-09 新版；旧版 koa:sess 亦可兼容

            # 【可选】消息推送配置（按需配置）
            pushLevel = "all"; # 或 "fail_only"
            pushplusToken = "xxx";
            sendKey = "xxx";          # Server酱
            dingtalkToken = "xxx";    # 钉钉
            telegramBotToken = "yyy";
            telegramChatId = "zzz";
          };
        })
      ];
    };
  };
}
```

部署配置后执行 `sudo nixos-rebuild switch --flake .#my-server`，签到任务即会自动注册为 systemd timers。

---

## 📊 推送效果预览

签到成功后，你会收到类似这样的推送。**Bark** 会把锁屏通知压缩成短摘要，并按签到结果自动设置提醒级别；**Telegram** 使用 HTML 美化格式；**PushPlus** 仍保留 Apple 风格卡片 UI。

```text
🌇 下午好，这是您的资产简报

👤 182****44@163.com

🌍 今日问候: 🇯🇵 こんにちは (日语 - 你好)
🎰 今日运势: 中吉 😊
   稳中有进，坚持签到，好事自然来。
🎲 签到小游戏: 今日幸运数字 7，你猜的 5，差一点！😅

━━━━━━ 📊 核心资产报告 ━━━━━━

💰 当前积分: 146 (+20)
⏳ 可用天数: 353 天  ✅ 储备充足
📅 到期日期: 2027-05-26
🎁 本次获得: +20 积分
✅ 签到结果: Checkin Repeats! Please Try Tomorrow
🔥 连续签到: 15 天 (最佳: 30 天)
💰 积分价值: 约 29 天会员
💵 折合人民币: 约 ¥17.2
🏅 历史最高: 146 积分
🎮 等级: ⚔️ 黄金 · 签到达人 (累计45天)
   [▓▓▓▓░░░░] 距铂金还需 45 天
🏅 成就: 4/13 (30%) 🔰⭐🔥📅
⏰ 签到习惯: 🌅 早鸟型 (67%在该时段签到)

━━━━━━ 🎁 资产增值路径 ━━━━━━

████████ [✅ 可兑换 10天]
██████░░ 30天 [积攒中 还差54分]
██░░░░░░ 100天 [积攒中 还差354分]

🎯 最优方案: 200分兑换30天 (性价比0.15)
   预计 2026-06-15 达成 (还需54分, 日均+20分)
🔮 积分预测 (基于日均+20分):
  📍 200分→30天: 预计 06月15日 达成

📅 本月签到: 6/7 天 [▓▓▓▓▓▓▓▓░░] 85%

🗓 近30天签到日历:
    一  二  三  四  五  六  日
⬜ ⬜ ⬜ ⬜ ⬜ 🟢 ⬜
🟢 🟢 🟢 🟢 🟢 🟢 ⬜
🟢 🟢 🟢 🟢 🟢 🟢 🟢
🟢 🟢 🟢 🟢 🟢 🟢 🟢
🟢 🟢 🟢 🟢
近30天签到: 25/30 天 (83%)

📉 签到率趋势: 71% → 85% → 86% → 100% 📈📈📈

🎯 月度目标: 6/25 天 [▓▓░░░░░░░░] 还需19天

━━━━━━ 📝 积分变化明细 ━━━━━━

   +20 | checkin            | 06-07 09:30
   +20 | checkin            | 06-06 21:30
   +18 | checkin            | 06-06 09:30
   +20 | checkin            | 06-05 21:30
   +15 | checkin            | 06-05 09:30

📈 近7天趋势: +10 +20 +18 +20 +15 +20 (共+103)
█           █
█     █     █
█ █   █ █   █
06-01 06-02 06-03 06-04 06-05 06-06

━━━━━━ 🌈 生活提醒 ━━━━━━

🏮 丙午年 · 马年
🏖 距端午还有 12 天
👔 早晚温差大，建议带件薄外套
📊 生活指数:
  ☀️ 紫外线: 较强 🌤 涂防晒霜
  🏃 运动: 适宜 ✅ 户外运动好时机
  🚗 洗车: 适宜 ✅ 适合洗车
  👔 穿衣: 薄外套+T恤 🧥
  😌 舒适度: 舒适 😊
🗓 倒数日:
  📅 距【结婚纪念日】还有 5个月12天

━━━━━━ 🎭 今日彩蛋 ━━━━━━

♈ 水瓶座 今日运势 (中吉 😊)
  💕 爱情: 感情平稳，适合与伴侣共度温馨时光
  💼 事业: 工作顺利，有贵人相助 💼
  💰 财运: 理性消费，避免冲动购物
  💪 健康: 身体状态良好，精力充沛 💪
  🍀 幸运数字: 7 | 幸运颜色: 蓝色 🔵
💕 你知道你和星星的区别吗？星星点亮了黑夜，而你点亮了我的心 ✨
🌈 你今天也辛苦了，记得对自己好一点哦 💖
😂 为什么程序员总是分不清万圣节和圣诞节？因为 Oct 31 == Dec 25 🎃
🧩 脑筋急转弯: 什么东西越洗越脏？
   答案: 水 💧
📖 每日成语: 【画龙点睛】
   比喻写文章或说话时，在关键处加上精辟的话使内容更加生动。
🍚 今天吃什么: 🍜 麻辣烫
   想吃辣的时候来一碗

⏰ 下次签到: 今天 21:30
🕒 更新于: 15:30:00

━━━━━━ 🌤 生活资讯 ━━━━━━

🌅 早安: 每一个清晨都是一个新的开始，今天也要加油哦 ☀️
🌤 杭州: Clear +28°C
📖 "世界上只有一种英雄主义，就是看清生活的真相之后依然热爱生活。" —— 罗曼·罗兰《米开朗基罗传》
💬 "Talk is cheap. Show me the code."
   —— Linus Torvalds
🌅 日出 05:12 | 🌇 日落 19:05 | ☀️ 日照 13h53m
📰 今日头条:
  • 今日热点新闻标题1
  • 今日热点新闻标题2
  • 今日热点新闻标题3
💰 行情速报:
  ₿ BTC: $104,523 📈+2.1%
  Ξ ETH: $2,580 📉-0.5%
  💵 USD/CNY: 7.18
🎬 今日推荐: 《肖申克的救赎》 ⭐9.7
📅 历史上的今天 (06月07日):
  • 重要历史事件1
🔋 运行环境: 🐍 Python 3.11 | 💻 Linux x86_64
```

> 💡 **Bark 用户**会看到原生 iOS 通知：成功签到默认安静提醒，失败或 Cookie 过期会自动升级提醒，App 角标默认显示最少剩余天数，长按通知可复制摘要。
>
> 如果 Bark 日志里出现 `HTTP 413 Request Entity Too Large`，通常是请求体太大。默认配置已避免复制完整报告；如果你手动开启了 `BARK_COPY_MODE=full`，请改回 `summary`，或降低 `BARK_COPY_LIMIT`，也可以设置 `BARK_COPY_MODE=off`。
>
> 💡 **PushPlus 用户**会看到 Apple 风格的卡片式 HTML 界面（渐变背景、圆角卡片、进度条动画）。
>
> 实际推送内容会根据你的积分、会员状态和历史数据自动调整。签到热力图和积分明细需要积累几天数据后才会显示。

---

## ⏰ 自动运行时间

| 时间（北京时间） | 说明     |
| ---------------- | -------- |
| **09:30**        | 早间签到 |
| **21:30**        | 晚间签到 |

> 💡 **重要**：请使用 [cron-job.org](#-推荐方案cron-joborg-配置定时) 配置定时任务。GitHub Actions 的 schedule 功能对新仓库不可靠，可能不会自动触发！

---

## ❓ 常见问题

<details>
<summary><b>Q: 为什么推荐 cron-job.org 而不是直接用 GitHub Actions 定时？</b></summary>

**GitHub Actions 的定时任务（schedule trigger）对新仓库有严格限制**：

| 仓库类型   | 定时任务状态 | 说明                        |
| ---------- | ------------ | --------------------------- |
| 新仓库     | ❌ 不触发    | GitHub 会暂停定时任务执行   |
| 不活跃仓库 | ❌ 不触发    | 长时间没有新活动的仓库      |
| 活跃仓库   | ✅ 正常触发  | 需要持续活跃 1-2 周后才恢复 |

**现象**：

- 手动点击 "Run workflow" 可以正常运行 ✅
- 定时任务不会自动执行 ❌
- Actions 页面没有定时运行记录

**解决方案**：

- **推荐**：使用 cron-job.org（免费、稳定、立即生效）
- **备选**：连续 1-2 周每天手动触发一次 + keep-alive.yml 维护活跃度

相关 GitHub Discussions：

- [Discussion #185355](https://github.com/orgs/community/discussions/185355) - 新仓库定时任务不运行
- [Discussion #185212](https://github.com/orgs/community/discussions/185212) - scheduled workflow 从不触发

[🔝 回到开头了解推荐方案](#-推荐方案cron-joborg-配置定时)

</details>

<details>
<summary><b>Q: cron-job.org 测试返回 401/422 错误怎么办？</b></summary>

请对照以下检查：

**401 Unauthorized（认证失败）**：

```text
❌ Authorization: ghp_abc123...
✅ Authorization: token ghp_abc123...
```

注意：`token ` 前缀后面必须有一个**空格**！

**422 Unprocessable Entity（请求无法处理）**：

```text
❌ Body: {}
✅ Body: {"ref": "main"}
```

GitHub API 要求必须指定分支名。

**其他检查**：

- Accept 头是否完整：`application/vnd.github.v3+json`
- Token 是否有 `workflow` 权限
- Token 是否过期（检查 Expiration 设置）

[🔝 查看完整陷阱列表](#-常见陷阱与错误)

</details>

<details>
<summary><b>Q: 显示 "please checkin via https://glados.cloud" 怎么办？</b></summary>

这表示你使用的签到脚本已过期！GLaDOS 在 2026 年更新了 API，旧脚本的 token 值 `glados.one` 已失效。

**解决方案**：使用本项目，我们已经修复了这个问题（token 改为 `glados.cloud`）。

</details>

<details>
<summary><b>Q: 显示 "Checkin Repeats! Please Try Tomorrow" 是什么意思？</b></summary>

这表示**今天已经成功签到过了**！这是正常的成功响应，说明签到功能正常工作。

</details>

<details>
<summary><b>Q: Cookie 多久过期？</b></summary>

大约 30 天。过期后重新按第二步获取新 Cookie，更新 Secret 即可。

> 💡 本项目支持 **Cookie 过期自动告警**：如果检测到 Cookie 失效，会通过已配置的推送渠道发送告警通知。

</details>

<details>
<summary><b>Q: 支持多个账号吗？</b></summary>

支持！用**换行**或英文符号 `&` 分隔多个 Cookie：

```text
cookie1&cookie2&cookie3
```

```text
# 或者每行一个，更清晰
gld:sess=AAA; gld:sess.sig=aaa
gld:sess=BBB; gld:sess.sig=bbb
```

签到后会收到多账号汇总报告，方便一目了然。

> ⚠️ 注意：如果你用的是 Cookie-Editor 的 **JSON 导出**，一段 JSON 只代表一个账号，不能拼接多个（详见 [Cookie 怎么获取最稳](#-cookie-怎么获取最稳三种格式都支持)）。多账号请改用上面的 `gld:sess=...; gld:sess.sig=...` 写法。

</details>

<details>
<summary><b>Q: 没有收到推送通知怎么办？</b></summary>

1. 检查对应的 Secret 是否配置正确（`PUSHPLUS_TOKEN` / `SEND_KEY` / `DINGTALK_TOKEN` / `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`）
2. 在对应平台测试推送功能是否正常
3. 查看 Actions 运行日志是否有推送错误信息
4. 检查 `PUSH_LEVEL` 设置：如果是 `fail_only`，签到成功时不会推送

</details>

<details>
<summary><b>Q: Actions 运行失败怎么办？</b></summary>

1. 点击失败的运行记录查看详细日志
2. 检查 Cookie 格式是否正确
3. 如果还是不行，欢迎提 Issue！

</details>

<details>
<summary><b>Q: 签到返回 device-mismatch / 「设备校验失败」怎么办？</b></summary>

新版 GLaDOS 会核对「Cookie 是在哪个浏览器创建的」和「签到请求带的 User-Agent」是否一致，不一致就拒绝，**重试也无法修复**。

解决：把**复制 Cookie 的那个浏览器**的 User-Agent 配到 GitHub **Variables**（注意是 Variables 标签，不是 Secrets），名字叫 `GLADOS_USER_AGENT`。

获取 UA：浏览器打开 whatismybrowser.com/detect/what-is-my-user-agent，或按 F12 在 Console 输入 `navigator.userAgent`。

完整图解步骤见 [认证与诊断 → 设备校验怎么办](#-设备校验失败怎么办)。

</details>

<details>
<summary><b>Q: 收到 401 / 403 拒绝，为什么不再自动换域名重试了？</b></summary>

这是**故意的**。认证被拒绝时，把同一个 Cookie 重放到 rocks / network 等备用域名毫无意义（账号在任何域名都一样被拒），反而会短时间内发出多次被拒请求、可能触发官方风控。所以现在遇到 401/403 直接停手并在日志里告诉你原因。

正确动作：重新登录 [glados.cloud](https://glados.cloud) 导出新 Cookie（推荐 Cookie-Editor 的 JSON 导出整段粘贴），用 `mode=diagnose` 验证通过后再跑签到。

</details>

<details>
<summary><b>Q: 推送一条都没收到，怎么快速排查？</b></summary>

1. Actions → Run workflow → mode 选 `notify_test` 跑一次，日志会逐渠道告诉你成功还是失败
2. 没配任何渠道时它会直接报错，提示至少配一个
3. 检查 `PUSH_LEVEL` 是否被设成了 `fail_only`（签到成功时就不推送了）

详见 [认证与诊断 → 推送渠道自检](#-推送渠道自检notify_test)。

</details>

<details>
<summary><b>Q: Cookie-Editor 导出的 JSON 能直接粘进 Secret 吗？</b></summary>

可以，而且是**最推荐**的方式。整段 JSON（`[` 或 `{` 开头）会被自动识别并解析成 `gld:sess=...; gld:sess.sig=...`，JSON 里的换行和 `&` 不会被误当成多账号分隔符。

只有非 JSON 格式才按换行 / `&` 切分多账号。

详见 [认证与诊断 → Cookie 怎么获取最稳](#-cookie-怎么获取最稳三种格式都支持)。

</details>

<details>
<summary><b>Q: Telegram 推送配好了却不发消息？</b></summary>

按顺序检查：

1. **Bot Token** 格式形如 `123456:ABC-DEF...`，来自 [@BotFather](https://t.me/BotFather)，注意别把别人的 token 或带空格换行的复制进来
2. **Chat ID** 必须是**你自己的数字 ID**（如 `8943519063`），不是机器人 ID；可用 [@userinfobot](https://t.me/userinfobot) 查询，或访问 `https://api.telegram.org/bot<你的Token>/getUpdates` 从返回里看 `chat.id`
3. **必须先主动给机器人发过一条消息**（点 Start 也行），否则机器人无法向你推送
4. GitHub Actions 的服务器在境外，直连 `api.telegram.org` 通常没问题；如果是本地/自建服务器跑，请确认能访问 Telegram API
5. 跑一次 `mode=notify_test`，日志会明确告诉你 Telegram 这一步是成功还是失败

</details>

<details>
<summary><b>Q: 怎么知道上游修了新问题、我该怎么跟进？</b></summary>

在 cron-job.org 加一个每天一次的 `mode=upstream` 任务（推荐 08:00，Raw Body `{"ref":"main","inputs":{"mode":"upstream"}}`）。上游 `lankerr/2026-glados-checkin` 有新提交时，Bark 会提醒你，附 commit 链接和标题。

跟进方式：按 [UPSTREAM_SYNC_RUNBOOK.md](UPSTREAM_SYNC_RUNBOOK.md) 评估并移植改动，**不要直接 `git merge` 上游**（本项目是包结构 + 大量自定义功能，merge 会覆盖掉你的 Bark/早报等逻辑）。

详见 [认证与诊断 → 上游更新监控](#-上游更新监控upstream)。

</details>

<details>
<summary><b>Q: 天气显示的城市不对，怎么改？</b></summary>

默认天气城市为杭州。如需修改，在环境变量中配置 `WEATHER_CITY`，例如 `WEATHER_CITY=北京`。

</details>

---

## ⚠️ 为什么 GitHub Actions 定时不可靠？

### 问题背景

从 2025 年底开始，GitHub 对 **Actions 的定时任务（schedule trigger）** 实施了更严格的限制，影响了大量新仓库和不活跃仓库。

### 根本原因

这是 GitHub 的**资源管理策略**，用于减少闲置资源消耗：

1. **新仓库限制**：刚创建的仓库，定时任务默认不会自动运行
2. **活跃度要求**：仓库需要有持续的活动（commit、issue、PR 等）
3. **恢复周期**：通常需要 1-2 周的活跃期才会恢复定时任务

### 解决方案对比

| 方案                        | 优点                 | 缺点                | 推荐度     |
| --------------------------- | -------------------- | ------------------- | ---------- |
| **cron-job.org**            | 免费、稳定、立即生效 | 需要注册第三方服务  | ⭐⭐⭐⭐⭐ |
| GitHub Actions + keep-alive | 完全在 GitHub 内     | 需等待 1-2 周恢复期 | ⭐⭐       |
| 每天手动触发                | 简单直接             | 无法自动化          | ⭐         |

**因此强烈推荐使用 cron-job.org！** [🔝 查看配置教程](#-推荐方案cron-joborg-配置定时)

---

## 📂 项目文件

| 文件                    | 说明                                        |
| ----------------------- | ------------------------------------------- |
| `checkin.py`            | 兼容入口，仍支持 `python checkin.py`        |
| `glados_checkin/app.py` | 核心业务流程（签到、统计、心跳、兑换提醒、诊断、上游监控） |
| `glados_checkin/cli.py` | 命令行入口和 `RUN_MODE` 分发                |
| `glados_checkin/notify_test.py` | `RUN_MODE=notify_test` 推送渠道自检 |
| `glados_checkin/morning.py` | Bark 独立每日早报                       |
| `glados_checkin/habit.py` | Bark 独立习惯提醒                       |
| `glados_checkin/shortcuts.py` | iOS 快捷指令 URL 模板工具             |
| `glados_checkin/bark.py` | Bark 推送 payload、分级、角标、跳转、复制 |
| `glados_checkin/notifiers.py` | PushPlus / Server酱 / 钉钉 / Telegram 发送 |
| `glados_checkin/renderers.py` | PushPlus / Telegram 消息渲染模块    |
| `glados_checkin/config.py` | 环境变量读取工具                         |
| `glados_checkin/lunar.py` | 农历转公历工具，优先使用 `lunar-python`，用于农历生日倒数日 |
| `glados_checkin/paths.py` | 数据文件、导出文件路径                    |
| `glados_checkin/utils.py` | 日志、北京时间、邮箱脱敏等通用工具        |
| `pyproject.toml`        | 标准 Python 项目元数据和命令入口            |
| `.github/workflows/checkin.yml` | GitHub Actions 工作流配置          |
| `requirements.txt`      | Python 依赖（requests、lunar-python）        |
| `flake.nix`             | Nix Flake 配置                              |
| `flake.lock`            | Nix Flake 锁定文件                          |
| `glados-checkin.nix`    | NixOS 服务模块定义                          |
| `SYNC_GUIDE.md`         | Fork 用户同步上游更新指南（策略与决策）     |
| `UPSTREAM_SYNC_RUNBOOK.md` | Fork 上游同步实战操作手册（fetch/合并/移植/推送） |
| `images/`               | 教程截图                                    |

---

## 🤝 需要帮助？

- 📝 **提 Issue**：遇到问题请提 Issue，作者很乐意帮助技术新手！
- ⭐ **Star**：如果对你有帮助，请点个 Star 支持一下
- 🍴 **Fork**：欢迎 Fork 并贡献代码
- 🔄 **同步更新**：Fork 用户可参考 [SYNC_GUIDE.md](SYNC_GUIDE.md) 同步上游最新代码

---

## 📝 更新日志

### v1.13.0 (2026-11-30) ⚠️ Turnstile 时期定位调整：只读提醒 + 手动签到

- 🧍 **Turnstile 检测**：识别官方 `reason=turnstile` / `cloudflare verification failed` 拦截，停止无效自动重试，明确提示「服务端要求人机验证，请先核对官网流水再按页面提示签到」
- 🔍 **新增 `notify_only` 只读提醒模式**：云端定时不再发起签到请求，仅只读查询积分/天数、查官方流水判断今日是否已签到，推送提醒并附 **官网签到直达链接**（`https://glados.cloud/console/checkin`），人工点一下过验证即可入账
- 🎯 **判定修复**：判断「今日是否已签到」由本地 `checkin_dates` 改为读取**官方积分流水**，手动签到也能正确识别（含 UTC→北京时间换算、多账号任一未签即提醒）
- 🔄 **默认值**：workflow 默认 `mode` 改为 `notify_only`，外部触发不传参也默认只读，不再撞 Turnstile

> ⚠️ 背景：2026-11 起 GLaDOS 用 Cloudflare Turnstile 拦截云端自动签到（机房 IP 无法通过），上游仓库已官方放弃云端自动签到。本项目对齐上游定位。

### v1.12.0 (2026-11-09) 🎯 移植上游 2026-11 签到协议（#28/#33）——修复无法签到

- ✅ **签到挑战协议**：先 GET `/api/user/checkin/challenge` 获取 nonce+ttl，等待最短时长后提交 `proof=SHA-256(nonce + ".glados-observe-v1")`；nonce 不跨域名重放（旧版裸 POST 已无法通过官方新版验证，这是本次签到失败的根因）
- ✅ **进程内重试** `checkin_with_retry`：默认 3 次、间隔 60s，可由 `CHECKIN_MAX_ATTEMPTS`/`CHECKIN_RETRY_DELAY_SECONDS` 调整；认证类失败立即止损不重试
- ✅ **UA 容错** `normalize_user_agent`：自动去除外层引号、`User-Agent:` 前缀等复制粘贴问题；非法 UA 启动即报错且不回显原值
- ✅ **结构化失败分类**：请求层失败（网络/格式/超时）与服务端拒绝彻底区分，`request_failed/invalid_headers/invalid_response/timed_out` 元数据，不再返回 None；「网络抖动」不再被误报为 Cookie 过期
- ✅ 自动兑换（上游 #11）完整移植（表单提交、兑换后刷新），但**默认关闭**，`EXCHANGE_PLAN` 显式配置才启用；可兑换提醒保持不变
- ✅ 兑换接口表单提交 `form=True`；HEADERS 补齐浏览器指纹（Accept-Language/Sec-Fetch-*）
- ✅ 修复本地重构版遗漏的邮箱脱敏：运行日志中的账号邮箱现在统一 `mask_email` 处理
- ✅ 测试对齐上游：移植 challenge/UA 容错/瞬时失败/认证止损测试，并按本地包结构重写 main 集成测试（76 项全绿）

### v1.11.0 (2026-10-30) 🧰 运维三连：渠道自检 / 上游更新提醒 / 失败原因速查

- ✅ 新增 `RUN_MODE=notify_test`：给所有已配置渠道（PushPlus/Server酱/Telegram/钉钉/Bark）各发一条测试消息并汇总成败，配好新渠道后立即验证，不需要 GLADOS_COOKIE
- ✅ 新增 `RUN_MODE=upstream`：监控上游 `lankerr/2026-glados-checkin` 新提交，发现后 Bark 提醒并附移植指引；首次运行只记录基线不刷屏，同一 commit 不重复提醒；可用 `UPSTREAM_MONITOR_REPO` 换跟踪目标
- ✅ Cookie 过期告警新增「失败原因速查」：按账号的具体错误类型（device-mismatch / 401/403 / automated check-in / 网络）附一行针对性的修复指引
- ✅ workflow `mode` 输入说明同步新模式
- ✅ workflow 补齐新变量接线：`UPSTREAM_*`（10 项）、`CHECKIN_DIAGNOSTIC_ONLY`、`HEARTBEAT_FORCE`、`BARK_EVENT_BODY_LIMIT`（此前 README 可配置但 Actions 环境读不到）
- ✅ README 新增「🔐 认证与诊断」章节：device-mismatch 原理与 `GLADOS_USER_AGENT` 配置图解、Cookie 三种获取方式、`diagnose`/`notify_test`/`upstream` 用法、失败原因速查表、全模式别名表
- ✅ 修正原文档 5 个失效的目录内部链接

### v1.10.0 (2026-10-30) 🔐 移植上游 2026-10 认证诊断修复（#19 / #23）

- ✅ 同步上游 `lankerr/2026-glados-checkin` 至 `60e9d42`（仅移植逻辑，保留包结构）
- ✅ `get_cookies()` 支持 Cookie-Editor JSON 导出：换行/`&` 不再把单个 JSON 文档误切成多账号
- ✅ HTTP 401/403 视为认证被拒：立即停止、不再换备用域名重放，避免坏 Cookie 冲击服务端
- ✅ 认证被拒后跳过该账号的状态/积分查询与兑换等全部后续请求（上游 issue #22）
- ✅ 新增安全失败摘要 `summarize_checkin_failure()`：只输出白名单元数据（code/http_status/reason），不回显可能含邮箱等隐私的响应体
- ✅ 请求异常日志只打异常类名，防止 `InvalidHeader` 等异常文本泄漏 Cookie
- ✅ 补上 `GLADOS_USER_AGENT` 支持：UA 与 `Sec-CH-UA*` 客户端提示按登录浏览器动态生成（v1.9.0 同步时遗漏）
- ✅ 新增只读诊断：`RUN_MODE=diagnose` 或 `CHECKIN_DIAGNOSTIC_ONLY=true`，仅验证 Cookie 可查询账号状态，不签到、不兑换、不推送
- ✅ 失败判定新增 `automated check-in detected` / `permission` / HTTP 401/403；保留原有 `please checkin via` 判定

### v1.9.0 (2026-09-30) 🔐 适配 GLaDOS 2026-09 新版会话

- ✅ 同步上游 `lankerr/2026-glados-checkin` 核心签到逻辑更新
- ✅ 新增 `gld:sess` / `gld:sess.sig` 新版会话 Cookie 支持（`extract_cookie` / `validate_cookie` / `GLaDOS.__init__` 告警），兼容旧版 `koa:sess`
- ✅ 新增 device-mismatch / 认证失败检测（`code==-2`、设备不匹配、`没有权限` 直接提示重新登录，停止无效重试）
- ✅ 采用「保留包结构 + 移植关键补丁」策略同步上游，不丢失自定义功能

### v1.8.0 (2026-06-09) 📲 iOS 快捷指令联动

- ✅ 新增 `*_SHORTCUT_NAME`，自动生成 `shortcuts://run-shortcut?...`
- ✅ 支持 `shortcut_name`、`shortcut_input`、`shortcut_text` workflow inputs
- ✅ 习惯提醒、每日早报、重要日提醒、Actions 监控、心跳告警、兑换提醒均支持快捷指令跳转
- ✅ 保持 `*_BARK_URL` 优先，不影响已有点击跳转配置

### v1.7.0 (2026-06-09) 🌱 Bark 习惯提醒

- ✅ 新增 `RUN_MODE=habit`，Bark 习惯提醒与 GLaDOS 签到完全分开
- ✅ 支持喝水、起身活动、学习、运动、睡觉、用药、护眼、随机小任务
- ✅ cron-job.org 支持通过 `habit_type`、`habit_title`、`habit_message`、`habit_url` 为每个习惯任务单独传参
- ✅ 支持 `HABIT_DEDUPE_MINUTES` 去重和 `HABIT_FORCE` 手动测试

### v1.6.0 (2026-06-08) 🌅 Bark 独立早报与标准包结构

- ✅ 拆分为标准 Python 包结构，`checkin.py` 保留兼容入口
- ✅ 新增 `RUN_MODE=morning`，Bark 每日早报与 GLaDOS 签到完全分开
- ✅ 新增 `RUN_MODE=reminder`，Bark 智能重要日提醒支持 30/7/3/1/0 天节点提醒
- ✅ 新增 `RUN_MODE=actions_monitor`，成功/失败都会推送最近一次 GitHub Actions 摘要
- ✅ cron-job.org 支持独立触发 `checkin`、`heartbeat`、`morning`、`reminder`、`actions_monitor`
- ✅ README 补充 07:30 早报、09:45/21:45 心跳任务配置
- ✅ 倒数日支持生日自动计算岁数，农历生日使用 `lunar-python` 自动换算公历日期，同一天生日会合并展示

### v1.5.0 (2026-06-07) 💓 Bark 心跳与兑换提醒

- ✅ 新增签到心跳监控：到点后仍未检测到成功签到记录，会通过 Bark 告警
- ✅ 新增积分可兑换提醒：积分达到兑换档位时单独发送 Bark 通知
- ✅ GitHub Actions 支持 `mode=checkin/heartbeat`，cron-job.org 可分别触发签到和心跳

### v1.4.0 (2026-06-07) 📱 Bark 增强版

- ✅ Bark 支持短摘要、subtitle、分组、角标、点击跳转、长按复制
- ✅ Bark 根据签到结果自动分级：成功安静、失败时效性提醒、Cookie 过期重点提醒
- ✅ 支持自建 Bark Server、多设备 Key、自定义铃声、图标、配图和到期阈值
- ✅ 修复重复签到 `Repeats` 被误判为失败的问题

### v1.3.0 (2026-06-07) 📱 Bark 推送支持

- ✅ 新增 Bark 推送渠道（iOS 原生推送）
- ✅ 完全免费，无任何限制
- ✅ 轻量级，不耗电

### v1.2.1 (2026-06-07) 📋 同步策略更新

- ✅ 更新 SYNC_GUIDE.md，添加同步决策规则
- ✅ 明确只同步核心逻辑更新，跳过代码清理和文档更新
- ✅ 添加同步历史记录

### v1.2.0 (2026-06-06) ✨ 功能增强

- ✅ 新增 Server酱推送支持（免费推送到微信公众号）
- ✅ 新增钉钉机器人推送支持
- ✅ 移除 GitHub Actions 自带 schedule，改用 cron-job.org 触发
- ✅ 新增 SYNC_GUIDE.md 同步上游更新指南

### v1.1.0 (2026-01-25) 🔥 重大修复

**问题**：签到始终返回 "please checkin via https://glados.cloud"，导致机器人无法签到。

**原因**：GLaDOS 官方更新了 API，签到 token 必须从 `glados.one` 改为 `glados.cloud`。

**修复**：更新 `checkin.py` 中的 token 参数。

**排查过程**：

1. 使用浏览器 DevTools 抓包分析真实签到请求
2. 对比 Python 脚本与浏览器请求的差异
3. 尝试添加 Headers、模拟 TLS 指纹等方案（均无效）
4. 最终通过测试不同 token 值发现问题根源

> 💡 如果你在使用其他签到项目遇到同样问题，可以参考本项目的修复方案！

### v1.0.0 (2026-01-20)

- 初始版本发布
- 支持 glados.cloud 域名
- PushPlus 微信推送
- GitHub Actions 自动签到

---

## 📝 License

MIT

---

<div align="center">

**Made with ❤️ for GLaDOS users in 2026**

**🔧 本项目经过 2026-04-20 验证，确认可用！**

**⭐ Star 一下，支持作者持续更新！⭐**

</div>
