#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2026 GLaDOS 自动签到 (积分增强版)

功能：
- 全自动签到
- 精准获取当前积分 (Points)
- Server酱/钉钉/Telegram/Bark 多渠道推送
- 积分趋势、连续签到、价值估算
- 签到热力图、本月统计、积分变化明细
- 会员到期预警、本次签到积分
- 签到成就系统、每日签到运势
- 积分预测、周报/月报
- 天气穿衣建议、假期倒计时、日出日落
- Cookie 过期自动告警
- 智能多域名切换 (优先 glados.cloud)
"""

import csv
import hashlib
import json
import math
import os
import random
import re
import sys
import time
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

import requests

from glados_checkin.bark import bark_event_push, bark_push
from glados_checkin.config import env_flag, env_int, env_text, github_actions_url
from glados_checkin.lunar import (
    BirthdayCalculator,
    LUNAR_END_YEAR,
    LUNAR_START_YEAR,
)
from glados_checkin.notifiers import dingtalk, pushplus_push, serverchan, telegram_push
from glados_checkin.paths import DATA_FILE, EXPORT_FILE
from glados_checkin.shortcuts import bark_url_or_shortcut
from glados_checkin.utils import BJT, log, mask_email, now_bjt, parse_int

# ================= 配置 =================

# 域名优先级：Cloud 第一
DOMAINS = [
    "https://glados.cloud",
    "https://glados.rocks", 
    "https://glados.network",
]

# 默认 User-Agent：与上游同步（2026-10 #19）。
# 2026-09 起新版 gld:sess 会校验登录设备；如果 Cookie 是在别的浏览器里复制的，
# 需要通过 GitHub Vars 配置 GLADOS_USER_AGENT 为“创建该会话的浏览器”的 UA，
# 否则会触发 device-mismatch（服务端拒绝设备校验）。
DEFAULT_USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/120.0.0.0 Safari/537.36'
)

# 注意：User-Agent 不再写死在 HEADERS 里，改由 get_browser_headers()
# 根据 GLADOS_USER_AGENT 动态生成（含配套 Sec-CH-UA* 头）。
HEADERS = {
    'Content-Type': 'application/json;charset=UTF-8',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-origin',
}

# 官方控制台现行流程（上游 2026-11 #28/#33）：先 GET challenge 拿 nonce，
# 等待至少 2.5s，再提交 SHA-256(nonce + ".glados-observe-v1") 作为 proof。
# 保留一点余量，与上游参考脚本一致。
CHECKIN_CHALLENGE_DELAY = 2.7

# 视为"正常签到/无害重复"的响应消息（上游 #28）
NORMAL_CHECKIN_MESSAGES = (
    "checkin! got",
    "checkin repeats! please try tomorrow",
    "today's observation logged",
)

# 积分兑换计划（上游 #11）：消耗 points 积分兑换 days 天会员。
# 本地默认关闭（EXCHANGE_PLAN 不配置即 off）；显式配置 plan100/plan200/plan500 启用。
EXCHANGE_PLANS = {
    "plan100": {"points": 100, "days": 10},
    "plan200": {"points": 200, "days": 30},
    "plan500": {"points": 500, "days": 100},
}

EXCHANGE_DISABLED_VALUES = ("", "off", "no", "none", "false", "0", "disabled")

# ================= 工具函数 =================

def progress_bar(current, target, width=8):
    """生成进度条: █████░░░ 62%"""
    if target <= 0:
        return '█' * width + ' 100%'
    ratio = min(current / target, 1.0)
    filled = round(ratio * width)
    empty = width - filled
    percent = round(ratio * 100)
    return '█' * filled + '░' * empty + f' {percent}%'

def get_greeting():
    """根据时间返回问候语"""
    hour = now_bjt().hour
    if hour < 6:
        return "🌙 深夜好"
    elif hour < 9:
        return "🌅 早上好"
    elif hour < 12:
        return "☀️ 上午好"
    elif hour < 14:
        return "🌤 中午好"
    elif hour < 18:
        return "🌇 下午好"
    elif hour < 22:
        return "🌆 晚上好"
    else:
        return "🌙 夜深了"

# ================= 数据持久化 =================

def load_data():
    """加载历史数据"""
    if DATA_FILE.exists():
        try:
            d = json.loads(DATA_FILE.read_text(encoding='utf-8'))
            # 兼容旧数据格式
            for key, default in [
                ("checkin_dates", {}),
                ("achievements", {}),
                ("checkin_times", {}),
                ("checkin_runs", {}),
                ("heartbeat_alerts", {}),
                ("exchange_alerts", {}),
                ("important_day_alerts", {}),
                ("actions_monitor", {}),
            ]:
                if key not in d:
                    d[key] = default
            return d
        except:
            pass
    return {
        "points_history": {},
        "checkin_streak": {},
        "checkin_dates": {},
        "achievements": {},
        "checkin_times": {},
        "checkin_runs": {},
        "heartbeat_alerts": {},
        "exchange_alerts": {},
        "important_day_alerts": {},
        "actions_monitor": {},
    }

def save_data(data):
    """保存历史数据"""
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

def cleanup_old_data(data, keep_days=10):
    """清理超过 N 天的历史数据，防止文件过大"""
    cutoff = (now_bjt() - timedelta(days=keep_days)).strftime('%Y-%m-%d')
    cleaned = 0

    # 清理 points_history
    for email in data.get("points_history", {}):
        before = len(data["points_history"][email])
        data["points_history"][email] = [
            r for r in data["points_history"][email] if r.get("date", "") >= cutoff
        ]
        cleaned += before - len(data["points_history"][email])

    # 清理 checkin_dates
    for email in data.get("checkin_dates", {}):
        before = len(data["checkin_dates"][email])
        data["checkin_dates"][email] = [
            d for d in data["checkin_dates"][email] if d >= cutoff
        ]
        cleaned += before - len(data["checkin_dates"][email])

    # 清理 checkin_times
    for email in data.get("checkin_times", {}):
        before = len(data["checkin_times"][email])
        data["checkin_times"][email] = [
            r for r in data["checkin_times"][email] if r.get("date", "") >= cutoff
        ]
        cleaned += before - len(data["checkin_times"][email])

    # 清理 checkin_runs
    for email in data.get("checkin_runs", {}):
        before = len(data["checkin_runs"][email])
        data["checkin_runs"][email] = [
            r for r in data["checkin_runs"][email] if r.get("date", "") >= cutoff
        ]
        cleaned += before - len(data["checkin_runs"][email])

    if cleaned > 0:
        log(f"🧹 已清理 {cleaned} 条超过 {keep_days} 天的历史数据")
    return cleaned

# ================= 积分趋势 =================

def record_points(data, email, points):
    """记录当天积分"""
    today = now_bjt().strftime('%Y-%m-%d')
    if email not in data["points_history"]:
        data["points_history"][email] = []
    history = data["points_history"][email]
    # 更新或添加今天的记录
    if history and history[-1]["date"] == today:
        history[-1]["points"] = points
    else:
        history.append({"date": today, "points": points})
    # 只保留最近30天
    data["points_history"][email] = history[-30:]

def format_trend(data, email):
    """格式化积分趋势（近7天 + ASCII 图表）"""
    history = data.get("points_history", {}).get(email, [])
    if len(history) < 2:
        return "📊 趋势: 数据积累中 (至少需要2天数据)"
    recent = history[-7:]
    if len(recent) < 2:
        return "📊 趋势: 数据积累中"
    changes = []
    for i in range(1, len(recent)):
        diff = recent[i]["points"] - recent[i-1]["points"]
        if diff > 0:
            changes.append(f"+{diff}")
        else:
            changes.append(str(diff))
    total_change = recent[-1]["points"] - recent[0]["points"]
    trend_icon = "📈" if total_change > 0 else "📉" if total_change < 0 else "➡️"

    # ASCII 趋势图
    points_list = [r["points"] for r in recent]
    min_pts = min(points_list)
    max_pts = max(points_list)
    chart_height = 3
    chart_width = len(points_list)
    if max_pts > min_pts:
        chart_lines = []
        for row in range(chart_height, 0, -1):
            threshold = min_pts + (max_pts - min_pts) * (row - 0.5) / chart_height
            line = ""
            for pts in points_list:
                if pts >= threshold:
                    line += "█ "
                else:
                    line += "  "
            chart_lines.append(line)
        dates = [r["date"][5:] for r in recent]  # MM-DD
        date_line = " ".join(d[:2] for d in dates)
        chart = "\n".join(chart_lines) + "\n" + date_line
        return f"{trend_icon} 近{len(recent)}天趋势: {' '.join(changes)} (共{'+' if total_change>=0 else ''}{total_change})\n{chart}"
    else:
        return f"{trend_icon} 近{len(recent)}天趋势: {' '.join(changes)} (共{'+' if total_change>=0 else ''}{total_change})"

# ================= 连续签到 =================

def update_streak(data, email, checkin_ok):
    """更新连续签到天数"""
    today = now_bjt().strftime('%Y-%m-%d')
    if email not in data["checkin_streak"]:
        data["checkin_streak"][email] = {"count": 0, "last_date": "", "best": 0}
    streak = data["checkin_streak"][email]
    if checkin_ok:
        yesterday = (now_bjt() - timedelta(days=1)).strftime('%Y-%m-%d')
        if streak["last_date"] == yesterday:
            streak["count"] += 1
        elif streak["last_date"] != today:
            streak["count"] = 1
        streak["last_date"] = today
        streak["best"] = max(streak["best"], streak["count"])
    else:
        streak["count"] = 0
    return streak

def format_streak(streak):
    """格式化连续签到信息"""
    count = streak.get("count", 0)
    best = streak.get("best", 0)
    if count >= 7:
        icon = "🔥"
    elif count >= 3:
        icon = "⭐"
    else:
        icon = "📅"
    return f"{icon} 连续签到: {count} 天 (最佳: {best} 天)"

# ================= 签到价值估算 =================

def calc_value(points):
    """估算签到价值（基于 GLaDOS 定价）"""
    # GLaDOS 定价: 100分=10天, 200分=30天, 500分=100天
    # 按最优比例: 500分=100天 → 1分=0.2天
    if not isinstance(points, int) or points <= 0:
        return "💰 价值: 暂无数据"
    days_equivalent = points * 0.2
    return f"💰 积分价值: 约 {days_equivalent:.0f} 天会员"

# ================= 智能推荐 =================

def get_recommendation(data, email, points, plans_list):
    """根据积分增速推荐最优兑换方案"""
    history = data.get("points_history", {}).get(email, [])
    if len(history) < 2 or not plans_list:
        return None

    # 计算日均积分增速
    recent = history[-7:]
    if len(recent) < 2:
        return None
    total_change = recent[-1]["points"] - recent[0]["points"]
    days_span = len(recent) - 1
    daily_rate = total_change / days_span if days_span > 0 else 0

    if daily_rate <= 0:
        return "🎯 推荐: 积分增长较慢，建议坚持签到"

    # 找到最优兑换方案（性价比最高）
    best_plan = None
    best_ratio = 0
    for p in plans_list:
        if p['ready']:
            continue
        # 性价比 = 天数 / 所需积分
        ratio = p['days'] / p['need'] if p['need'] > 0 else 0
        if ratio > best_ratio:
            best_ratio = ratio
            best_plan = p

    if not best_plan:
        return "🎯 推荐: 所有方案均可兑换！"

    days_needed = best_plan['diff'] / daily_rate
    target_date = (now_bjt() + timedelta(days=days_needed)).strftime('%Y-%m-%d')
    return f"🎯 最优方案: {best_plan['need']}分兑换{best_plan['days']}天 (性价比{best_ratio:.2f})\n   预计 {target_date} 达成 (还需{best_plan['diff']}分, 日均+{daily_rate:.0f}分)"

# ================= 下次签到提醒 =================

def get_next_checkin():
    """获取下次签到时间（支持自定义签到时间）"""
    # 从环境变量读取自定义签到时间，格式 "09:30,21:30"
    custom = os.environ.get("CHECKIN_HOURS") or "09:30,21:30"
    try:
        times = []
        for t in custom.split(","):
            h, m = t.strip().split(":")
            times.append((int(h), int(m)))
        times.sort()
    except:
        times = [(9, 30), (21, 30)]

    now = now_bjt()
    for h, m in times:
        if now.hour < h or (now.hour == h and now.minute < m):
            return f"⏰ 下次签到: 今天 {h:02d}:{m:02d}"
    # 所有时间都过了，显示明天第一个
    h, m = times[0]
    return f"⏰ 下次签到: 明天 {h:02d}:{m:02d}"


def _parse_time_hhmm(value):
    try:
        return datetime.strptime(str(value).strip(), "%H:%M").time()
    except:
        return None


def _configured_checkin_times():
    raw = os.environ.get("CHECKIN_HOURS") or "09:30,21:30"
    times = []
    for part in raw.split(','):
        t = _parse_time_hhmm(part)
        if t:
            times.append(t)
    return sorted(times) or [_parse_time_hhmm("09:30"), _parse_time_hhmm("21:30")]


def _previous_checkin_slot_dt(dt=None):
    """返回当前时间之前最近的签到 slot 日期时间，供心跳核对使用。"""
    dt = dt or now_bjt()
    times = _configured_checkin_times()
    today_slots = [
        datetime.combine(dt.date(), t, tzinfo=BJT)
        for t in times
    ]
    past = [s for s in today_slots if s <= dt]
    if past:
        return past[-1]
    return datetime.combine(dt.date() - timedelta(days=1), times[-1], tzinfo=BJT)


def _record_checkin_slot_dt(dt=None):
    """返回签到运行应归属的 slot，避免早于首个 slot 时误归到晚签。"""
    dt = dt or now_bjt()
    times = _configured_checkin_times()
    today_slots = [
        datetime.combine(dt.date(), t, tzinfo=BJT)
        for t in times
    ]
    past = [s for s in today_slots if s <= dt]
    if past:
        return past[-1]
    return today_slots[0]


def _slot_key(dt=None, slot_time=None):
    dt = dt or now_bjt()
    slot_time = slot_time or dt.time()
    return f"{dt.strftime('%Y-%m-%d')} {slot_time.strftime('%H:%M')}"


def record_checkin_run(data, email, checkin_ok, message, points=None, days=None):
    """记录每个账号每次 slot 的签到结果，供心跳监控使用。"""
    if "checkin_runs" not in data:
        data["checkin_runs"] = {}
    if email not in data["checkin_runs"]:
        data["checkin_runs"][email] = []

    now = now_bjt()
    slot_dt = _record_checkin_slot_dt(now)
    slot = _slot_key(slot_dt, slot_dt.time())
    record = {
        "date": now.strftime('%Y-%m-%d'),
        "slot": slot,
        "time": now.strftime('%Y-%m-%d %H:%M:%S'),
        "ok": bool(checkin_ok),
        "message": str(message or "")[:120],
        "points": str(points if points is not None else "?"),
        "days": str(days if days is not None else "?"),
    }
    runs = data["checkin_runs"][email]
    replaced = False
    for idx, old in enumerate(runs):
        if old.get("slot") == slot:
            runs[idx] = record
            replaced = True
            break
    if not replaced:
        runs.append(record)
    data["checkin_runs"][email] = runs[-80:]
    log(f"🧾 已记录签到运行: slot={slot} ok={bool(checkin_ok)} account={mask_email(email)}")


def _heartbeat_grace_minutes():
    value = env_int("HEARTBEAT_GRACE_MINUTES", 12)
    if value is None:
        return 12
    return max(1, value)


def _heartbeat_slot_due(now=None):
    now = now or now_bjt()
    slot_dt = _previous_checkin_slot_dt(now)
    slot_time = slot_dt.time()
    due_dt = slot_dt + timedelta(minutes=_heartbeat_grace_minutes())
    return slot_time, slot_dt, due_dt, now >= due_dt


def _parse_record_time(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S").replace(tzinfo=BJT)
    except:
        return None


def _record_time_matches_slot(record, slot):
    record_time = _parse_record_time(record.get("time"))
    try:
        slot_dt = datetime.strptime(slot, "%Y-%m-%d %H:%M").replace(tzinfo=BJT)
    except:
        return True
    if not record_time:
        return True
    early_limit = slot_dt - timedelta(minutes=60)
    return record_time >= early_limit


def _slot_has_success(data, slot):
    for runs in data.get("checkin_runs", {}).values():
        for r in runs:
            if r.get("slot") == slot and r.get("ok") and _record_time_matches_slot(r, slot):
                return True
    return False


def _heartbeat_already_alerted(data, slot):
    return data.get("heartbeat_alerts", {}).get(slot) == now_bjt().strftime('%Y-%m-%d')


def _mark_heartbeat_alerted(data, slot):
    if "heartbeat_alerts" not in data:
        data["heartbeat_alerts"] = {}
    data["heartbeat_alerts"][slot] = now_bjt().strftime('%Y-%m-%d')


def _recent_run_summary(data, limit=5):
    rows = []
    for email, runs in data.get("checkin_runs", {}).items():
        for r in runs[-limit:]:
            rows.append((r.get("time", ""), email, r))
    rows.sort(reverse=True)
    lines = []
    for _, email, r in rows[:limit]:
        icon = "✅" if r.get("ok") else "❌"
        lines.append(f"{icon} {mask_email(email)} | {r.get('slot', '?')} | {r.get('message', '')}")
    return "\n".join(lines)


def _heartbeat_debug_records(data, limit=8):
    rows = []
    for email, runs in data.get("checkin_runs", {}).items():
        for r in runs[-limit:]:
            rows.append((r.get("time", ""), email, r))
    rows.sort(reverse=True)
    if not rows:
        return "暂无 checkin_runs 记录"

    lines = []
    for _, email, r in rows[:limit]:
        icon = "✅" if r.get("ok") else "❌"
        lines.append(
            f"{icon} {mask_email(email)} | slot={r.get('slot', '?')} | "
            f"time={r.get('time', '?')} | msg={r.get('message', '')}"
        )
    return "\n".join(lines)

# ================= 签到热力图 =================

def record_checkin_date(data, email):
    """记录今日签到（日期+时间）"""
    today = now_bjt().strftime('%Y-%m-%d')
    if email not in data["checkin_dates"]:
        data["checkin_dates"][email] = []
    dates = data["checkin_dates"][email]
    if today not in dates:
        dates.append(today)
    # 只保留最近60天
    data["checkin_dates"][email] = dates[-60:]
    # 记录签到时间
    record_checkin_time(data, email)

def format_heatmap(data, email):
    """生成近30天签到热力图（ASCII）"""
    dates_set = set(data.get("checkin_dates", {}).get(email, []))
    if not dates_set:
        return "🗓 签到日历: 数据积累中"

    today = now_bjt().date()
    # 最近30天
    days = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        days.append(d)

    # 按周排列（周一开始）
    # 找到30天前的周一
    first_day = days[0]
    start_monday = first_day - timedelta(days=first_day.weekday())

    # 构建日历网格
    week_labels = ["一", "二", "三", "四", "五", "六", "日"]
    grid = {}  # (week, weekday) -> date

    current = start_monday
    week_num = 0
    while current <= today:
        wd = current.weekday()
        grid[(week_num, wd)] = current
        if wd == 6:  # 周日，换下一周
            week_num += 1
        current += timedelta(days=1)

    total_weeks = week_num + 1

    # 绘制热力图
    lines = ["🗓 近30天签到日历:"]
    lines.append("    " + "  ".join(week_labels))

    for w in range(total_weeks):
        row = ""
        for wd in range(7):
            d = grid.get((w, wd))
            if d is None:
                row += "  "
            elif d > today:
                row += "  "
            elif d.strftime('%Y-%m-%d') in dates_set:
                row += "🟢"
            else:
                row += "⬜"
            if wd < 6:
                row += " "
        # 显示该周的月份（如果是该月第一周）
        lines.append(row)

    # 统计
    checked = sum(1 for d in dates_set if (today - timedelta(days=29)) <= datetime.strptime(d, '%Y-%m-%d').date() <= today)
    lines.append(f"近30天签到: {checked}/30 天 ({checked*100//30}%)")
    return "\n".join(lines)

# ================= 本月签到统计 =================

def format_monthly_stats(data, email):
    """本月签到统计"""
    dates_list = data.get("checkin_dates", {}).get(email, [])
    if not dates_list:
        return "📅 本月签到: 数据积累中"

    today = now_bjt().date()
    month_start = today.replace(day=1)
    month_prefix = today.strftime('%Y-%m')

    month_dates = [d for d in dates_list if d.startswith(month_prefix)]
    month_days = (today - month_start).days + 1
    checked = len(month_dates)
    rate = checked * 100 // month_days if month_days > 0 else 0

    # 签到率条形图
    bar_width = 10
    filled = round(rate / 100 * bar_width)
    bar = "▓" * filled + "░" * (bar_width - filled)

    return f"📅 本月签到: {checked}/{month_days} 天 [{bar}] {rate}%"

# ================= 历史最高积分 =================

def get_max_points(data, email):
    """获取历史最高积分"""
    history = data.get("points_history", {}).get(email, [])
    if not history:
        return None
    return max(r["points"] for r in history)

# ================= 会员续期预警 =================

def format_renewal_alert(days):
    """会员续期倒计时预警"""
    if not isinstance(days, int):
        return ""
    if days <= 3:
        return f"🚨 紧急！仅剩 {days} 天到期，请立即续期！\n   👉 打开 https://glados.cloud → Console → Renew"
    elif days <= 7:
        return f"⚠️ 警告！{days} 天后到期，建议尽快续期\n   👉 打开 https://glados.cloud → Console → Renew"
    elif days <= 14:
        return f"💡 提醒：{days} 天后到期，可提前规划续期"
    return ""

# ================= 天气 =================

WEATHER_CITY = os.environ.get("WEATHER_CITY") or "杭州"

def get_weather():
    """获取天气信息"""
    try:
        resp = requests.get(f"https://wttr.in/{WEATHER_CITY}?format=%C+%t&lang=zh&m", timeout=10)
        if resp.status_code == 200:
            weather = resp.text.strip()
            if weather and '?' not in weather:
                return f"🌤 {WEATHER_CITY}: {weather}"
        else:
            log(f"⚠️ 天气 API 返回: {resp.status_code}")
    except Exception as e:
        log(f"⚠️ 天气 API 请求失败: {e}")
    return None

# ================= 每日一句 =================

def get_quote():
    """获取每日一句（调用免费 API）"""
    try:
        resp = requests.get("https://v1.hitokoto.cn/?c=d&c=i&c=k&encode=json", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            content = data.get('hitokoto', '')
            source = data.get('from', '')
            author = data.get('from_who', '')
            if not content:
                return None
            if author and source:
                return f'📖 "{content}" —— {author}《{source}》'
            elif source:
                return f'📖 "{content}" —— 《{source}》'
            else:
                return f'📖 "{content}"'
        else:
            log(f"⚠️ 一言 API 返回: {resp.status_code}")
    except Exception as e:
        log(f"⚠️ 一言 API 请求失败: {e}")
    return None

# ================= 每日签到运势 =================

FORTUNE_LIST = [
    ("大吉 🎉", "今日签到如有神助，积分翻倍不是梦！"),
    ("大吉 🌟", "紫气东来，签到顺利，会员指日可待！"),
    ("中吉 😊", "稳中有进，坚持签到，好事自然来。"),
    ("中吉 🍀", "运气不错，签到顺畅，今天适合摸鱼。"),
    ("小吉 🙂", "平淡是真，签到打卡，日积月累见成效。"),
    ("小吉 ☕", "签到顺利，适合喝杯咖啡犒劳自己。"),
    ("吉 😌", "签到完成，运势平稳，保持节奏即可。"),
    ("末吉 😅", "签到虽迟但到，明天记得早点签！"),
]

def get_daily_fortune():
    """根据日期生成每日运势（同一天结果相同）"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(today.encode()).hexdigest()[:8], 16)
    idx = seed % len(FORTUNE_LIST)
    rank, msg = FORTUNE_LIST[idx]
    return f"🎰 今日运势: {rank}\n   {msg}"

# ================= 签到等级系统 =================

LEVELS = [
    (0,    "🌱 青铜", "萌新签到者"),
    (7,    "🌿 白银", "签到新手"),
    (30,   "⚔️ 黄金", "签到达人"),
    (90,   "💎 铂金", "签到精英"),
    (180,  "👑 钻石", "签到大师"),
    (365,  "🏆 王者", "签到传说"),
    (500,  "🌟 超凡", "签到之神"),
    (1000, "🔮 永恒", "签到不朽"),
]

def get_level(data, email):
    """根据累计签到天数获取等级"""
    total_days = len(data.get("checkin_dates", {}).get(email, []))
    current_level = LEVELS[0]
    next_level = None
    for i, (threshold, name, title) in enumerate(LEVELS):
        if total_days >= threshold:
            current_level = (threshold, name, title)
            if i + 1 < len(LEVELS):
                next_level = LEVELS[i + 1]
        else:
            if next_level is None:
                next_level = (threshold, name, title)
            break

    _, name, title = current_level
    result = f"🎮 等级: {name} · {title} (累计{total_days}天)"

    if next_level:
        next_threshold, next_name, _ = next_level
        remaining = next_threshold - total_days
        progress = total_days - current_level[0]
        span = next_threshold - current_level[0]
        bar_width = 8
        filled = round(progress / span * bar_width) if span > 0 else bar_width
        bar = "▓" * filled + "░" * (bar_width - filled)
        result += f"\n   [{bar}] 距{next_name}还需 {remaining} 天"

    return result

# ================= ASCII Art 签到庆祝 =================

def get_ascii_celebration(checkin_ok, earned_points):
    """签到成功时显示庆祝 ASCII Art"""
    if not checkin_ok:
        return ""

    arts = [
        # 大吉大利
        "  ╔══════════════════════════╗\n"
        "  ║   🎉  签 到 成 功  🎉    ║\n"
        "  ║                          ║\n"
        "  ║    ★  +1 +1 +1 +1  ★    ║\n"
        "  ║                          ║\n"
        "  ╚══════════════════════════╝",

        # 荣耀
        "  ┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        "  ┃   🏆  今 日 荣 耀  🏆   ┃\n"
        "  ┃                          ┃\n"
        "  ┃   ⚡ 签到成功 ⚡         ┃\n"
        "  ┃   积分 +1 +1 +1         ┃\n"
        "  ┗━━━━━━━━━━━━━━━━━━━━━━━━┛",

        # 胜利
        "  ╭──────────────────────────╮\n"
        "  │   🌟  V I C T O R Y  🌟  │\n"
        "  │                          │\n"
        "  │   ✨ 每日签到完成 ✨      │\n"
        "  │   坚持就是胜利！         │\n"
        "  ╰──────────────────────────╯",
    ]

    # 根据日期选择不同的 Art
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(today.encode()).hexdigest()[:8], 16)
    art = arts[seed % len(arts)]

    if earned_points and earned_points > 0:
        art += f"\n   💰 本次获得 +{earned_points} 积分！"

    return art

# ================= 农历日期 =================

# 2026-2027 农历数据（压缩格式：月份|日|农历月|农历日|节气）
# 简化版：只提供节气和重要农历节日
LUNAR_SOLAR_TERMS_2026 = [
    ("01-05", "小寒"), ("01-20", "大寒"),
    ("02-04", "立春"), ("02-18", "雨水"),
    ("03-05", "惊蛰"), ("03-20", "春分"),
    ("04-04", "清明"), ("04-20", "谷雨"),
    ("05-05", "立夏"), ("05-21", "小满"),
    ("06-05", "芒种"), ("06-21", "夏至"),
    ("07-07", "小暑"), ("07-22", "大暑"),
    ("08-07", "立秋"), ("08-23", "处暑"),
    ("09-07", "白露"), ("09-23", "秋分"),
    ("10-08", "寒露"), ("10-23", "霜降"),
    ("11-07", "立冬"), ("11-22", "小雪"),
    ("12-07", "大雪"), ("12-22", "冬至"),
]

LUNAR_FESTIVALS = [
    ("01-01", "元旦"),
    ("02-17", "除夕"),
    ("02-18", "春节"),
    ("03-08", "妇女节"),
    ("04-05", "清明节"),
    ("05-01", "劳动节"),
    ("05-31", "端午节"),
    ("06-01", "儿童节"),
    ("08-25", "七夕"),
    ("09-27", "中秋节"),
    ("10-01", "国庆节"),
    ("10-18", "重阳节"),
    ("12-25", "圣诞节"),
]

def get_lunar_info():
    """获取今日农历/节气/节日信息"""
    today = now_bjt().date()
    mm_dd = today.strftime('%m-%d')

    parts = []

    # 检查节气
    for date_str, term in LUNAR_SOLAR_TERMS_2026:
        if date_str == mm_dd:
            parts.append(f"🌿 今日节气: {term}")

    # 检查节日
    for date_str, festival in LUNAR_FESTIVALS:
        if date_str == mm_dd:
            parts.append(f"🎊 今日节日: {festival}")

    # 检查临近节气（前后1天）
    if not parts:
        for date_str, term in LUNAR_SOLAR_TERMS_2026:
            term_date = datetime.strptime(f"2026-{date_str}", '%Y-%m-%d').date()
            diff = (term_date - today).days
            if diff == 1:
                parts.append(f"🌿 明日节气: {term}")
                break
            elif diff == -1:
                parts.append(f"🌿 昨日节气: {term}")
                break

    # 农历日期（简化：使用天干地支纪日）
    # 用日期偏移计算一个简化的农历日
    heavenly_stems = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
    earthly_branches = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
    animals = ["鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪"]

    # 2026年是丙午年（马年）
    year_idx = (2026 - 4) % 12  # 以公元4年为甲子年
    stem = heavenly_stems[(2026 - 4) % 10]
    branch = earthly_branches[year_idx]
    animal = animals[year_idx]
    parts.append(f"🏮 {stem}{branch}年 · {animal}年")

    return "\n".join(parts) if parts else ""

# ================= 每日英语名言 =================

# 备用名言（API 失败时使用）
FALLBACK_QUOTES = [
    ("Talk is cheap. Show me the code.", "Linus Torvalds"),
    ("First, solve the problem. Then, write the code.", "John Johnson"),
    ("Stay hungry, stay foolish.", "Steve Jobs"),
    ("The journey of a thousand miles begins with a single step.", "Lao Tzu"),
    ("In the middle of difficulty lies opportunity.", "Albert Einstein"),
]

def get_daily_quote_en():
    """获取每日英语名言（调用 Quotable 免费 API）"""
    # 1. 尝试 Quotable API
    try:
        resp = requests.get("https://api.quotable.io/random", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            content = data.get('content', '')
            author = data.get('author', 'Unknown')
            if content:
                return f'💬 "{content}"\n   —— {author}'
    except Exception as e:
        log(f"⚠️ Quotable API 请求失败: {e}")

    # 2. 备用：硬编码名言（根据日期选择，同一天结果相同）
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("en" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(FALLBACK_QUOTES)
    quote, author = FALLBACK_QUOTES[idx]
    return f'💬 "{quote}"\n   —— {author}'

# ================= 今日头条新闻 =================

def get_daily_news():
    """获取今日热点新闻（调用免费 API）"""
    apis = [
        ("https://api.03c3.cn/api/zb", "03c3"),
        ("https://tenapi.cn/v2/toutiao", "tenapi"),
    ]
    for url, name in apis:
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                # 适配不同 API 格式
                items = data.get("data", data.get("list", []))
                if isinstance(items, list) and len(items) > 0:
                    lines = ["📰 今日头条:"]
                    for item in items[:3]:
                        title = item.get("title", item.get("name", ""))
                        if title:
                            lines.append(f"  • {title[:40]}")
                    if len(lines) > 1:
                        return "\n".join(lines)
        except Exception as e:
            log(f"⚠️ 新闻 API ({name}) 请求失败: {e}")
            continue
    return ""

# ================= 加密货币/汇率 =================

def get_crypto_forex():
    """获取加密货币价格和美元汇率"""
    parts = []

    # 加密货币（CoinGecko 免费 API）
    try:
        resp = requests.get(
            "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd&include_24hr_change=true",
            timeout=10
        )
        if resp.status_code == 200:
            data = resp.json()
            btc = data.get("bitcoin", {})
            eth = data.get("ethereum", {})
            if btc:
                btc_price = btc.get("usd", 0)
                btc_change = btc.get("usd_24h_change", 0)
                btc_icon = "📈" if btc_change >= 0 else "📉"
                parts.append(f"₿ BTC: ${btc_price:,.0f} {btc_icon}{btc_change:+.1f}%")
            if eth:
                eth_price = eth.get("usd", 0)
                eth_change = eth.get("usd_24h_change", 0)
                eth_icon = "📈" if eth_change >= 0 else "📉"
                parts.append(f"Ξ ETH: ${eth_price:,.0f} {eth_icon}{eth_change:+.1f}%")
    except Exception as e:
        log(f"⚠️ CoinGecko API 请求失败: {e}")

    # 美元汇率
    try:
        resp = requests.get("https://api.exchangerate-api.com/v4/latest/USD", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            cny = data.get("rates", {}).get("CNY", 0)
            if cny:
                parts.append(f"💵 USD/CNY: {cny:.2f}")
    except Exception as e:
        log(f"⚠️ 汇率 API 请求失败: {e}")

    if parts:
        return "💰 行情速报:\n  " + "\n  ".join(parts)
    return ""

# ================= 每日健康提示 =================

HEALTH_TIPS = {
    "hot": [
        "🌡️ 高温天气，记得多喝水，避免中暑",
        "☀️ 紫外线强，出门记得涂防晒霜",
        "🍉 多吃西瓜、黄瓜等含水量高的水果",
    ],
    "warm": [
        "🌿 天气舒适，适合户外运动",
        "💧 每天保持 8 杯水的饮水量",
        "🏃 下午 4-6 点是最佳运动时间",
    ],
    "cool": [
        "🧣 天气转凉，注意保暖防感冒",
        "🍵 适合喝杯热茶暖暖身子",
        "😴 早睡早起，保持充足睡眠",
    ],
    "cold": [
        "❄️ 寒冷天气，注意防寒保暖",
        "🧤 外出记得戴手套围巾",
        "🍲 多喝热汤，增强免疫力",
    ],
}

def get_health_tip(weather_text):
    """根据天气和季节推送健康提示"""
    # 根据温度分类
    category = "warm"
    if weather_text:
        match = re.search(r'([+-]?\d+)\s*°?[CcFf]', weather_text)
        if match:
            temp = int(match.group(1))
            if '°F' in weather_text or '°f' in weather_text:
                temp = (temp - 32) * 5 // 9
            if temp >= 30:
                category = "hot"
            elif temp >= 20:
                category = "warm"
            elif temp >= 10:
                category = "cool"
            else:
                category = "cold"

    # 根据日期选择（同一天结果相同）
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("health" + today).encode()).hexdigest()[:8], 16)
    tips = HEALTH_TIPS[category]
    tip = tips[seed % len(tips)]
    return f"🏋️ 健康提示: {tip}"

# ================= 每日电影推荐 =================

def get_movie_recommendation():
    """获取每日电影推荐（调用免费 API）"""
    try:
        resp = requests.get("https://movie.douban.com/j/search_subjects?type=movie&tag=%E7%83%AD%E9%97%A8&page_limit=20&page_start=0", timeout=10,
                           headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code == 200:
            data = resp.json()
            subjects = data.get("subjects", [])
            if subjects:
                today = now_bjt().strftime('%Y-%m-%d')
                seed = int(hashlib.md5(("movie" + today).encode()).hexdigest()[:8], 16)
                movie = subjects[seed % len(subjects)]
                title = movie.get("title", "")
                rate = movie.get("rate", "")
                return f"🎬 今日推荐: 《{title}》 ⭐{rate}"
    except Exception as e:
        log(f"⚠️ 电影 API 请求失败: {e}")
    return ""

# ================= 签到时间分布 =================

def record_checkin_time(data, email):
    """记录签到时间（小时）"""
    hour = now_bjt().hour
    if email not in data.get("checkin_times", {}):
        if "checkin_times" not in data:
            data["checkin_times"] = {}
        data["checkin_times"][email] = []
    data["checkin_times"][email].append({
        "date": now_bjt().strftime('%Y-%m-%d'),
        "hour": hour
    })

def format_time_distribution(data, email):
    """统计签到时间分布"""
    times = data.get("checkin_times", {}).get(email, [])
    if len(times) < 3:
        return ""

    # 统计各时段
    morning = sum(1 for t in times if 5 <= t["hour"] < 12)
    afternoon = sum(1 for t in times if 12 <= t["hour"] < 18)
    evening = sum(1 for t in times if 18 <= t["hour"] < 23)
    night = sum(1 for t in times if t["hour"] >= 23 or t["hour"] < 5)
    total = len(times)

    # 找出最常签到的时段
    periods = [("🌅 早鸟", morning), ("☀️ 午间", afternoon), ("🌆 傍晚", evening), ("🌙 夜猫", night)]
    best = max(periods, key=lambda x: x[1])

    if best[1] == 0:
        return ""

    pct = best[1] * 100 // total
    return f"⏰ 签到习惯: {best[0]}型 ({pct}%在该时段签到)"

# ================= 签到率趋势 =================

def format_checkin_rate_trend(data, email):
    """近4周签到率趋势"""
    dates_set = set(data.get("checkin_dates", {}).get(email, []))
    if not dates_set:
        return ""

    today = now_bjt().date()
    weeks = []
    for w in range(3, -1, -1):
        week_start = today - timedelta(days=today.weekday() + 7 * w)
        week_checked = 0
        for d in range(7):
            day = week_start + timedelta(days=d)
            if day > today:
                break
            if day.strftime('%Y-%m-%d') in dates_set:
                week_checked += 1
            week_days = d + 1
        if w == 0:
            rate = week_checked * 100 // week_days if week_days > 0 else 0
        else:
            rate = week_checked * 100 // 7
        weeks.append(rate)

    # ASCII 趋势
    icons = []
    for i in range(1, len(weeks)):
        if weeks[i] > weeks[i-1]:
            icons.append("📈")
        elif weeks[i] < weeks[i-1]:
            icons.append("📉")
        else:
            icons.append("➡️")

    trend_str = " ".join(icons) if icons else ""
    return f"📉 签到率趋势: {' → '.join(f'{r}%' for r in weeks)} {trend_str}"

# ================= 月度目标 =================

MONTHLY_GOAL = int(os.environ.get("MONTHLY_GOAL") or "25")  # 默认目标：每月签到25天

def format_monthly_goal(data, email):
    """月度签到目标进度"""
    dates_list = data.get("checkin_dates", {}).get(email, [])
    today = now_bjt().date()
    month_prefix = today.strftime('%Y-%m')
    month_start = today.replace(day=1)
    month_days = (today - month_start).days + 1

    month_dates = [d for d in dates_list if d.startswith(month_prefix)]
    checked = len(month_dates)

    # 计算需要在剩余天数内完成
    remaining_days = 30 - month_days  # 大约剩余天数
    needed = MONTHLY_GOAL - checked
    if needed <= 0:
        bar = "▓" * 10
        return f"🎯 月度目标: {checked}/{MONTHLY_GOAL} 天 [{bar}] 🎉 已达成！"
    elif needed > remaining_days and remaining_days > 0:
        bar_filled = round(checked / MONTHLY_GOAL * 10)
        bar = "▓" * bar_filled + "░" * (10 - bar_filled)
        return f"🎯 月度目标: {checked}/{MONTHLY_GOAL} 天 [{bar}] ⚠️ 需每天签到"
    else:
        bar_filled = round(checked / MONTHLY_GOAL * 10)
        bar = "▓" * bar_filled + "░" * (10 - bar_filled)
        return f"🎯 月度目标: {checked}/{MONTHLY_GOAL} 天 [{bar}] 还需{needed}天"

# ================= 签到小游戏 =================

def get_mini_game():
    """签到小游戏：猜数字"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("game" + today).encode()).hexdigest()[:8], 16)
    lucky_num = (seed % 10) + 1  # 1-10

    # 根据小时生成"猜测"
    hour = now_bjt().hour
    guess = (hour % 10) + 1

    if guess == lucky_num:
        return f"🎲 签到小游戏: 今日幸运数字 {lucky_num}，你猜的 {guess} 命中了！🎉 大吉大利！"
    else:
        diff = abs(guess - lucky_num)
        if diff <= 2:
            return f"🎲 签到小游戏: 今日幸运数字 {lucky_num}，你猜的 {guess}，差一点！😅"
        else:
            return f"🎲 签到小游戏: 今日幸运数字 {lucky_num}，你猜的 {guess}，明天再试试！"

# ================= 签到日记 =================

MOOD_NOTE = os.environ.get("MOOD_NOTE", "")

def get_mood_note():
    """获取签到日记（通过环境变量配置）"""
    if MOOD_NOTE:
        return f"📝 今日心情: {MOOD_NOTE}"
    return ""

# ================= 世界问候语 =================

WORLD_GREETINGS = [
    ("🇯🇵 こんにちは", "日语 - 你好"),
    ("🇰🇷 안녕하세요", "韩语 - 你好"),
    ("🇫🇷 Bonjour", "法语 - 你好"),
    ("🇩🇪 Guten Tag", "德语 - 你好"),
    ("🇪🇸 ¡Hola!", "西班牙语 - 你好"),
    ("🇮🇹 Ciao", "意大利语 - 你好"),
    ("🇷🇺 Привет", "俄语 - 你好"),
    ("🇧🇷 Olá", "葡萄牙语 - 你好"),
    ("🇸🇦 مرحبا", "阿拉伯语 - 你好"),
    ("🇮🇳 नमस्ते", "印地语 - 你好"),
    ("🇹🇭 สวัสดี", "泰语 - 你好"),
    ("🇻🇳 Xin chào", "越南语 - 你好"),
]

def get_world_greeting():
    """每日世界问候语"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("greet" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(WORLD_GREETINGS)
    greeting, lang = WORLD_GREETINGS[idx]
    return f"🌍 今日问候: {greeting} ({lang})"

# ================= 服务器状态 =================

def get_server_status():
    """获取运行环境信息"""
    import platform
    parts = [
        f"🐍 Python {platform.python_version()}",
        f"💻 {platform.system()} {platform.machine()}",
    ]
    return "🔋 运行环境: " + " | ".join(parts)

# ================= 历史上的今天 =================

def get_today_in_history():
    """获取历史上的今天（调用免费 API）"""
    try:
        resp = requests.get("https://api.oick.cn/lishi/api.php", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("data", data.get("result", []))
            if isinstance(items, list) and len(items) > 0:
                today = now_bjt().strftime('%m月%d日')
                lines = [f"📅 历史上的今天 ({today}):"]
                for item in items[:3]:
                    title = item.get("title", item.get("event", ""))
                    if title:
                        lines.append(f"  • {title[:50]}")
                if len(lines) > 1:
                    return "\n".join(lines)
    except Exception as e:
        log(f"⚠️ 历史上的今天 API 请求失败: {e}")
    return ""

# ================= 土味情话 =================

SWEET_NOTHINGS = [
    "你知道你和星星的区别吗？星星点亮了黑夜，而你点亮了我的心 ✨",
    "我这个人没什么出息，就想花你的钱，睡你的床，做你的老婆 💕",
    "你猜我的心在哪边？左边？不对，在你那边 💗",
    "我觉得你好像一款游戏——我的世界 🎮",
    "你知道我最大的缺点是什么吗？是缺点你 💫",
    "我想在你那里买一块地——你的死心塌地 🏠",
    "你闻到空气中有什么味道吗？没有？那就是我对你的爱意弥漫在空气中 🌸",
    "你累不累啊？你都在我心里跑了一天了 🏃",
    "我怀疑你的本质是一本书，不然为什么让我越看越想睡（想和你一起睡）📖",
    "你知道你和猴子的区别吗？猴子住在山洞里，而你住在我心里 🐵",
    "你是哪里人？你是我的心上人 💝",
    "我有超能力——超级喜欢你 🦸",
    "你猜我想喝什么？我想呵护你 🥤",
    "我对你的爱就像拖拉机上山——轰轰烈烈 🚜",
    "你知道我的缺点是什么吗？缺点你 😘",
]

def get_sweet_nothing():
    """获取每日土味情话"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("sweet" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(SWEET_NOTHINGS)
    return f"💕 {SWEET_NOTHINGS[idx]}"

# ================= 彩虹屁 =================

RAINBOW_FARTS = [
    "你今天的气色真好，是不是偷偷变好看了？🌈",
    "你笑起来的样子，比今天的天气还晴朗 ☀️",
    "你就是那种让人一看就觉得世界美好的人 🌟",
    "你今天穿的衣服真好看，是你自己选的吗？太有品味了 👗",
    "你的存在本身就是一种治愈 🌻",
    "你认真做事的样子真的好帅/好美 💪",
    "你就是行走的正能量，走到哪里亮到哪里 ✨",
    "和你说话心情就会变好，你是不是有什么魔法？🪄",
    "你的眼光真好，不然怎么会选择关注我呢？😏",
    "你今天也辛苦了，记得对自己好一点哦 💖",
    "你的审美真的很在线，每次都很有品位 🎨",
    "你这么优秀，一定很累吧？今天也要好好休息哦 🌙",
    "你是我见过的最努力的人，未来一定可期 🚀",
    "你说话真好听，应该去做播客 🎙️",
    "你今天的状态看起来很棒，继续保持！💪",
]

def get_rainbow_fart():
    """获取每日彩虹屁"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("rainbow" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(RAINBOW_FARTS)
    return f"🌈 {RAINBOW_FARTS[idx]}"

# ================= 星座运势 =================

ZODIAC_SIGNS = [
    ("摩羯座", 1, 19), ("水瓶座", 2, 18), ("双鱼座", 3, 20),
    ("白羊座", 4, 19), ("金牛座", 5, 20), ("双子座", 6, 21),
    ("巨蟹座", 7, 22), ("狮子座", 8, 22), ("处女座", 9, 22),
    ("天秤座", 10, 23), ("天蝎座", 11, 21), ("射手座", 12, 21),
]

HOROSCOPE_TEXT = {
    "love": ["桃花运旺盛，单身者有机会遇到心仪对象 💕", "感情平稳，适合与伴侣共度温馨时光", "感情上需要多沟通，避免误会", "魅力四射，异性缘不错哦 💗", "适合表白或制造浪漫惊喜 🌹"],
    "work": ["工作顺利，有贵人相助 💼", "适合处理重要事务，效率很高", "注意细节，避免粗心大意", "有新的机会出现，要主动把握 🚀", "团队合作顺利，得到同事认可"],
    "money": ["财运不错，可能有意外收入 💰", "理性消费，避免冲动购物", "适合做理财规划", "偏财运一般，不宜投机", "正财运稳定，收支平衡"],
    "health": ["身体状态良好，精力充沛 💪", "注意休息，避免熬夜", "适合运动锻炼，增强体质", "注意饮食健康，少吃油腻", "心情舒畅，保持乐观心态 😊"],
}

ZODIAC_LUCKY = ["大吉 🎉", "中吉 😊", "小吉 🙂", "吉 😌", "末吉 😅"]
ZODIAC_LUCKY_NUM = list(range(1, 10))
ZODIAC_COLORS = ["红色 🔴", "蓝色 🔵", "绿色 🟢", "黄色 🟡", "紫色 🟣", "白色 ⚪", "橙色 🟠"]

def get_zodiac_horoscope(birthday=None):
    """获取星座运势（通过 ZODIAC_SIGN 环境变量配置星座）"""
    sign_name = os.environ.get("ZODIAC_SIGN") or "水瓶座"
    if not sign_name and birthday:
        # 从生日推算星座
        try:
            month, day = int(birthday[:2]), int(birthday[2:])
            for name, m, d in ZODIAC_SIGNS:
                if (month == m and day <= d) or (month == m - 1 and day > d):
                    sign_name = name
                    break
        except:
            pass
    if not sign_name:
        return ""

    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5((sign_name + today).encode()).hexdigest()[:8], 16)

    love = HOROSCOPE_TEXT["love"][seed % len(HOROSCOPE_TEXT["love"])]
    work = HOROSCOPE_TEXT["work"][(seed + 1) % len(HOROSCOPE_TEXT["work"])]
    money = HOROSCOPE_TEXT["money"][(seed + 2) % len(HOROSCOPE_TEXT["money"])]
    health = HOROSCOPE_TEXT["health"][(seed + 3) % len(HOROSCOPE_TEXT["health"])]
    lucky = ZODIAC_LUCKY[(seed + 4) % len(ZODIAC_LUCKY)]
    lucky_num = ZODIAC_LUCKY_NUM[(seed + 5) % len(ZODIAC_LUCKY_NUM)]
    color = ZODIAC_COLORS[(seed + 6) % len(ZODIAC_COLORS)]

    lines = [
        f"♈ {sign_name} 今日运势 ({lucky})",
        f"  💕 爱情: {love}",
        f"  💼 事业: {work}",
        f"  💰 财运: {money}",
        f"  💪 健康: {health}",
        f"  🍀 幸运数字: {lucky_num} | 幸运颜色: {color}",
    ]
    return "\n".join(lines)

# ================= 每日段子 =================

DAILY_JOKES = [
    "为什么程序员总是分不清万圣节和圣诞节？因为 Oct 31 == Dec 25 🎃",
    "老婆给当程序员的老公打电话：下班顺路买一斤包子，如果看到卖西瓜的，就买一个。晚上老公手捧一个包子进了家门... 🍞",
    "医生：你的病很严重。病人：我想看看其他医生。医生：你没机会了，其他医生都说你没救了 😂",
    "问：如何让一只猫喵喵叫？答：在它面前放一个黄瓜 🥒",
    "面试官：你最大的缺点是什么？我：太诚实了。面试官：我不觉得这是缺点。我：我不在乎你怎么想 😏",
    "我问风扇我丑吗，它摇了一晚上的头 🌬️",
    "今天去买菜，老板说一斤10块，我说便宜点，老板说：那就两斤20吧 🥬",
    "朋友说带我去蹦极，我说我恐高，他说没事，掉下去就不恐了 🪂",
    "我妈说我不是亲生的，是从垃圾桶捡来的。我说难怪我这么能装 🗑️",
    "我曾经也有过梦想，只是后来睡着了 💤",
    "别人都是笑起来很好看，而你是看起来很好笑 😄",
    "我的钱包就像洋葱，每次打开都让我泪流满面 😭",
    "减肥就是：今天开始，明天继续，后天再说 🍔",
    "人生就像愤怒的小鸟，当你失败时，总有几头猪在笑 🐷",
    "早起的鸟儿有虫吃，早起的虫儿被鸟吃 🐛",
]

def get_daily_joke():
    """获取每日段子"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("joke" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(DAILY_JOKES)
    return f"😂 {DAILY_JOKES[idx]}"

# ================= 脑筋急转弯 =================

RIDDLES = [
    {"q": "什么东西越洗越脏？", "a": "水 💧"},
    {"q": "什么东西有头没有脚？", "a": "砖头 🧱"},
    {"q": "什么东西有嘴不说话？", "a": "茶壶 🫖"},
    {"q": "什么房子没人住？", "a": "蜂房 🐝"},
    {"q": "什么门关不上？", "a": "球门 ⚽"},
    {"q": "什么书买不到？", "a": "遗书 📜"},
    {"q": "什么水不能喝？", "a": "薪水 💸"},
    {"q": "什么桥不能走？", "a": "鼻梁桥 👃"},
    {"q": "什么蛋不能吃？", "a": "笨蛋 🤪"},
    {"q": "什么鱼不能吃？", "a": "木鱼 🪵"},
    {"q": "什么海没有水？", "a": "辞海 📖"},
    {"q": "什么花不能摸？", "a": "火花 🔥"},
    {"q": "什么路最窄？", "a": "冤家路窄 🛤️"},
    {"q": "什么锁没有孔？", "a": "密码锁 🔐"},
    {"q": "什么帽不能戴？", "a": "螺帽 🔩"},
]

def get_riddle():
    """获取每日脑筋急转弯"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("riddle" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(RIDDLES)
    r = RIDDLES[idx]
    return f"🧩 脑筋急转弯: {r['q']}\n   答案: {r['a']}"

# ================= 每日成语 =================

DAILY_IDIOMS = [
    ("画龙点睛", "比喻写文章或说话时，在关键处加上精辟的话使内容更加生动。"),
    ("守株待兔", "比喻不主动努力，而存万一的侥幸心理，希望得到意外的收获。"),
    ("破釜沉舟", "比喻下定决心，不留退路，非达目的决不罢休。"),
    ("卧薪尝胆", "形容人刻苦自励，发愤图强。"),
    ("望梅止渴", "比喻用空想或空话来安慰自己。"),
    ("掩耳盗铃", "比喻自己欺骗自己，明明掩盖不了的事偏要设法掩盖。"),
    ("刻舟求剑", "比喻不懂事物已发展变化而仍静止地看问题。"),
    ("叶公好龙", "比喻表面上爱好某事物，实际上并不真正爱好。"),
    ("亡羊补牢", "比喻出了问题以后想办法补救，防止继续受损失。"),
    ("对牛弹琴", "比喻对不懂道理的人讲道理，白费口舌。"),
    ("杯弓蛇影", "比喻因疑神疑鬼而引起恐惧。"),
    ("塞翁失马", "比喻坏事在一定条件下可以变为好事。"),
    ("愚公移山", "比喻坚持不懈地改造自然和坚定不移地进行斗争。"),
    ("纸上谈兵", "比喻空谈理论，不能解决实际问题。"),
    ("完璧归赵", "比喻把原物完好地归还本人。"),
]

def get_daily_idiom():
    """获取每日成语"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("idiom" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(DAILY_IDIOMS)
    name, meaning = DAILY_IDIOMS[idx]
    return f"📖 每日成语: 【{name}】\n   {meaning}"

# ================= 今天吃什么 =================

FOOD_SUGGESTIONS = [
    ("🍜 麻辣烫", "想吃辣的时候来一碗"),
    ("🍣 寿司", "清淡健康的选择"),
    ("🍕 披萨", "偶尔放纵一下"),
    ("🥗 沙拉", "减肥日的好选择"),
    ("🍲 火锅", "和朋友聚餐首选"),
    ("🍛 咖喱饭", "简单又好吃"),
    ("🥟 饺子", "北方人的最爱"),
    ("🍝 意面", "换个西式口味"),
    ("🍱 便当", "自己带饭最健康"),
    ("🥘 煲仔饭", "冬天暖胃首选"),
    ("🌮 墨西哥卷饼", "来点异国风味"),
    ("🍔 汉堡", "快餐解馋"),
    ("🍜 拉面", "汤鲜味美"),
    ("🍛 盖浇饭", "经济实惠"),
    ("🥪 三明治", "快手午餐"),
]

def get_food_suggestion():
    """获取今天吃什么推荐"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("food" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(FOOD_SUGGESTIONS)
    food, note = FOOD_SUGGESTIONS[idx]
    return f"🍚 今天吃什么: {food}\n   {note}"

# ================= 早安问候 =================

MORNING_GREETINGS = [
    "每一个清晨都是一个新的开始，今天也要加油哦 ☀️",
    "早安！今天的你比昨天更优秀 🌟",
    "新的一天，新的希望，愿你一切顺利 🌈",
    "早起的鸟儿有虫吃，今天也要元气满满 🐦",
    "早安！记得吃早餐，照顾好自己 🥐",
    "今天也是美好的一天，微笑面对 😊",
    "早安！你的努力终将不被辜负 💪",
    "清晨的阳光正好，你也正好 🌅",
    "新的一天，愿你被世界温柔以待 🌸",
    "早安！今天要比昨天更快乐 🎉",
    "起床啦！今天的任务：开心 😄",
    "早安！生命不息，奋斗不止 🔥",
    "每一个早晨都是一份礼物，拆开看看 🎁",
    "早安！愿你眼中有光，心中有爱 ✨",
    "今天也要做一个温暖的人哦 🌻",
]

def get_morning_greeting():
    """获取早安问候"""
    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("morning" + today).encode()).hexdigest()[:8], 16)
    idx = seed % len(MORNING_GREETINGS)
    return f"🌅 早安: {MORNING_GREETINGS[idx]}"

# ================= 自定义倒数日 =================

COUNTDOWN_EVENTS = []


def _is_birthday_event(name):
    return "生日" in str(name or "")


def _is_lunar_event(name, date_str):
    text = f"{name} {date_str}".lower()
    return "农历" in text or "lunar" in text


def _strip_lunar_prefix(date_str):
    value = str(date_str or "").strip()
    for prefix in ("lunar:", "lunar-", "农历:", "农历-"):
        if value.lower().startswith(prefix):
            return value[len(prefix):].strip(), True
    if value.startswith("农历"):
        return value[2:].strip(" :-"), True
    return value, False


def _safe_annual_date(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        if month == 2 and day == 29:
            return date(year, 2, 28)
        raise


def _parse_lunar_date_parts(date_str):
    value, has_lunar_prefix = _strip_lunar_prefix(date_str)
    value = value.replace("/", "-").strip()
    parts = value.split("-")
    if len(parts) == 3:
        year_text, month_text, day_text = parts
        birth_year = int(year_text)
    elif len(parts) == 2:
        month_text, day_text = parts
        birth_year = None
    else:
        raise ValueError("unsupported lunar date format")

    leap = False
    month_text = month_text.strip()
    if month_text.startswith("闰"):
        leap = True
        month_text = month_text[1:]
    elif month_text.lower().startswith("leap"):
        leap = True
        month_text = month_text[4:].strip(" :-")

    return {
        "birth_year": birth_year,
        "month": int(month_text),
        "day": int(day_text),
        "leap": leap,
        "has_lunar_prefix": has_lunar_prefix,
    }


def _next_lunar_annual_date(calculator, today=None):
    today = today or now_bjt().date()
    for lunar_year in range(today.year - 1, min(today.year + 4, LUNAR_END_YEAR) + 1):
        if lunar_year < LUNAR_START_YEAR:
            continue
        try:
            event_date = calculator.get_solar_date(lunar_year)
        except Exception:
            continue
        if event_date >= today:
            return event_date, lunar_year
    raise ValueError("lunar event is outside supported year range")


def _parse_countdown_event(name, date_str):
    today = now_bjt().date()
    name = str(name or "").strip()
    date_str = str(date_str or "").strip()
    if not name or not date_str:
        return None

    birthday = _is_birthday_event(name)
    lunar = _is_lunar_event(name, date_str)

    if lunar:
        parts = _parse_lunar_date_parts(date_str)
        calculator = BirthdayCalculator(
            parts["birth_year"] or today.year,
            parts["month"],
            parts["day"],
            is_leap=parts["leap"],
        )
        event_date, lunar_year = _next_lunar_annual_date(
            calculator,
            today=today,
        )
        return {
            "name": name,
            "event_date": event_date,
            "yearly": True,
            "birthday": birthday,
            "birth_year": parts["birth_year"] if birthday else None,
            "birth_month": parts["month"] if birthday and parts["birth_year"] else None,
            "lunar": True,
            "lunar_year": lunar_year,
            "lunar_month": parts["month"],
            "lunar_day": parts["day"],
            "lunar_leap": parts["leap"],
        }

    if re.match(r"^\d{1,2}-\d{1,2}$", date_str):
        month, day = [int(part) for part in date_str.split("-")]
        event_date = _safe_annual_date(today.year, month, day)
        if event_date < today:
            event_date = _safe_annual_date(today.year + 1, month, day)
        return {
            "name": name,
            "event_date": event_date,
            "yearly": True,
            "birthday": birthday,
            "birth_year": None,
            "birth_month": None,
            "lunar": False,
        }

    event_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    if birthday:
        target_date = _safe_annual_date(today.year, event_date.month, event_date.day)
        if target_date < today:
            target_date = _safe_annual_date(today.year + 1, event_date.month, event_date.day)
        return {
            "name": name,
            "event_date": target_date,
            "yearly": True,
            "birthday": True,
            "birth_year": event_date.year,
            "birth_month": event_date.month,
            "lunar": False,
        }

    return {
        "name": name,
        "event_date": event_date,
        "yearly": False,
        "birthday": False,
        "birth_year": None,
        "birth_month": None,
        "lunar": False,
    }


def _parse_countdown_events(raw=None):
    events = []
    raw = os.environ.get("COUNTDOWN_EVENTS") if raw is None else raw
    raw = raw or "结婚纪念日:11-18"
    if not raw:
        return events
    for item in raw.split(","):
        item = item.strip()
        if ":" not in item:
            continue
        name, date_str = item.split(":", 1)
        try:
            event = _parse_countdown_event(name, date_str)
            if event:
                events.append(event)
        except Exception as e:
            log(f"⚠️ 倒数日配置解析失败: {item} ({e})")
    return events


def _load_countdown_events():
    """从环境变量加载倒数日事件，格式: 纪念日:11-18,生日:1995-03-15,农历生日:lunar:1995-08-20"""
    global COUNTDOWN_EVENTS
    COUNTDOWN_EVENTS = _parse_countdown_events()


def _countdown_distance_text(diff):
    if diff <= 7:
        return f"还有 {diff} 天，快到了！"
    if diff <= 30:
        return f"还有 {diff} 天"
    months = diff // 30
    days = diff % 30
    if months > 0:
        return f"还有 {months}个月{days}天"
    return f"还有 {diff} 天"


def _birthday_age(event):
    birth_year = event.get("birth_year")
    if not birth_year:
        return None
    event_year = event.get("lunar_year") if event.get("lunar") else event["event_date"].year
    return max(0, int(event_year) - int(birth_year))


def _zodiac_animal(year):
    if not year:
        return None
    animals = ["鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪"]
    return animals[(int(year) - 4) % 12]


def _birth_info_text(event, include_age=False):
    birth_year = event.get("birth_year")
    birth_month = event.get("birth_month")
    if not birth_year or not birth_month:
        return ""

    parts = [f"出生 {int(birth_year)}年{int(birth_month):02d}月"]
    animal = _zodiac_animal(birth_year)
    if animal:
        parts.append(f"属{animal}")
    if include_age:
        age = _birthday_age(event)
        if age is not None:
            parts.append(f"{age}岁")
    return "，".join(parts)


def _birthday_tail(event, diff):
    age = _birthday_age(event)
    age_text = f"，{age} 岁" if age is not None else ""
    return f"{_date_label(event)}{age_text}，{_short_distance_text(diff)}"


def _lunar_suffix(event):
    if not event.get("lunar"):
        return ""
    leap_text = "闰" if event.get("lunar_leap") else ""
    solar_text = _format_full_cn_date(event["event_date"])
    return (
        f"（农历{event.get('lunar_year')}年{leap_text}"
        f"{int(event.get('lunar_month')):02d}月{int(event.get('lunar_day')):02d}日 / 阳历{solar_text}）"
    )


def _format_full_cn_date(value):
    return value.strftime("%Y年%m月%d日")


def _format_month_day(value):
    return value.strftime("%m月%d日")


def _date_label(event):
    if event.get("lunar"):
        leap_text = "闰" if event.get("lunar_leap") else ""
        return (
            f"农历{event.get('lunar_year')}年{leap_text}"
            f"{int(event.get('lunar_month')):02d}月{int(event.get('lunar_day')):02d}日 / "
            f"阳历{_format_full_cn_date(event['event_date'])}"
        )
    if event.get("yearly"):
        return _format_month_day(event["event_date"])
    return _format_full_cn_date(event["event_date"])


def _short_distance_text(diff):
    if diff == 0:
        return "今天"
    if diff == 1:
        return "明天"
    return f"还有 {diff} 天"


def _display_event_name(event):
    name = str(event.get("name", "")).strip()
    if event.get("birthday") and event.get("lunar"):
        name = name.replace("农历生日", "生日").replace("农历", "")
        name = re.sub(r"\s+", " ", name).strip()
    return name or str(event.get("name", "")).strip()


def _birthday_person_name(event):
    name = _display_event_name(event)
    if name.endswith("生日") and len(name) > 2:
        return name[:-2].strip() or name
    return name


def _join_display_names(names):
    cleaned = [str(name).strip() for name in names if str(name).strip()]
    return "、".join(cleaned)


def _countdown_group_key(event):
    return (
        bool(event.get("birthday")),
        event["event_date"].isoformat(),
        _date_label(event),
    )


def _group_countdown_rows(rows):
    groups = {}
    for diff, event_date, event in rows:
        key = _countdown_group_key(event)
        if key not in groups:
            groups[key] = {
                "diff": diff,
                "event_date": event_date,
                "birthday": bool(event.get("birthday")),
                "events": [],
            }
        groups[key]["events"].append(event)
    return sorted(
        groups.values(),
        key=lambda item: (item["diff"] < 0, item["diff"], item["event_date"]),
    )


def _all_countdown_groups(events=None):
    events = events if events is not None else _parse_countdown_events()
    birthday_rows = []
    date_rows = []
    today = now_bjt().date()
    for event in events:
        event_date = event["event_date"]
        diff = (event_date - today).days
        row = (diff, event_date, event)
        if event.get("birthday"):
            birthday_rows.append(row)
        else:
            date_rows.append(row)
    return _group_countdown_rows(birthday_rows) + _group_countdown_rows(date_rows)


def _format_birthday_group(events, diff):
    if len(events) == 1:
        return _format_birthday_line(events[0], diff)

    ages = [_birthday_age(event) for event in events]
    birth_infos = [_birth_info_text(event) for event in events]
    same_birth_info = bool(birth_infos[0]) and all(info == birth_infos[0] for info in birth_infos)
    if same_birth_info and ages and all(age is not None and age == ages[0] for age in ages):
        title = f"{_join_display_names(_birthday_person_name(event) for event in events)}生日"
        age_text = f"，{ages[0]} 岁"
        birth_text = f"{birth_infos[0]}；"
    else:
        name_parts = []
        for event, age in zip(events, ages):
            person = _birthday_person_name(event)
            details = _birth_info_text(event, include_age=True)
            if not details and age is not None:
                details = f"{age}岁"
            name_parts.append(f"{person}({details})" if details else person)
        title = f"{_join_display_names(name_parts)}生日"
        age_text = ""
        birth_text = ""

    return f"{title}：{birth_text}{_date_label(events[0])}{age_text}，{_short_distance_text(diff)}"


def _format_date_group(events, diff):
    if len(events) == 1:
        return _format_date_line(events[0], diff)

    title = _join_display_names(_display_event_name(event) for event in events)
    if diff < 0:
        return f"{title}：{_date_label(events[0])}，已过去 {abs(diff)} 天"
    return f"{title}：{_date_label(events[0])}，{_short_distance_text(diff)}"


def _format_countdown_group(group):
    if group.get("birthday"):
        return _format_birthday_group(group["events"], group["diff"])
    return _format_date_group(group["events"], group["diff"])


def _important_day_milestones():
    raw = (
        env_text("IMPORTANT_DAY_REMINDER_DAYS")
        or env_text("IMPORTANT_DAY_DAYS")
        or "30,7,3,1,0"
    )
    days = []
    for part in re.split(r"[,，;；\s]+", raw):
        if not part:
            continue
        try:
            days.append(int(part))
        except Exception:
            log(f"⚠️ 忽略无效重要日提醒节点: {part}")
    return set(days or [30, 7, 3, 1, 0])


def _important_day_group_key(group):
    parts = [
        str(group["diff"]),
        group["event_date"].isoformat(),
        _date_label(group["events"][0]),
    ]
    parts.extend(_display_event_name(event) for event in group["events"])
    raw = "|".join(parts)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def _important_day_already_alerted(data, group):
    key = _important_day_group_key(group)
    return data.get("important_day_alerts", {}).get(key) == now_bjt().strftime("%Y-%m-%d")


def _mark_important_day_alerted(data, group):
    if "important_day_alerts" not in data:
        data["important_day_alerts"] = {}
    data["important_day_alerts"][_important_day_group_key(group)] = now_bjt().strftime("%Y-%m-%d")


def _important_day_action(group):
    diff = group["diff"]
    if group.get("birthday"):
        if diff == 0:
            return "🎁 今天记得送祝福，能见面就安排一个小仪式。"
        if diff == 1:
            return "🎁 明天就是，礼物、订餐、祝福文案今天准备好。"
        if diff <= 7:
            return "🎁 这周快到了，可以开始准备礼物或安排时间。"
        return "🎁 提前记一下，适合开始想礼物和行程。"

    if diff == 0:
        return "✅ 今天处理，别拖到晚上。"
    if diff == 1:
        return "✅ 明天就到，今天先确认材料和入口。"
    if diff <= 7:
        return "✅ 这周快到了，提前安排更稳。"
    return "✅ 先放进计划里，临近前再确认一次。"


def _important_day_level(min_diff):
    if min_diff <= 1:
        return env_text("IMPORTANT_DAY_BARK_LEVEL_URGENT", "timeSensitive")
    if min_diff <= 7:
        return env_text("IMPORTANT_DAY_BARK_LEVEL_SOON", "active")
    return env_text("IMPORTANT_DAY_BARK_LEVEL_EARLY", "passive")


def _important_day_sound(min_diff):
    if min_diff <= 1:
        return env_text("IMPORTANT_DAY_BARK_SOUND_URGENT", "alarm")
    if min_diff <= 7:
        return env_text("IMPORTANT_DAY_BARK_SOUND_SOON", "bell")
    return env_text("IMPORTANT_DAY_BARK_SOUND_EARLY", "birdsong")


def _build_important_day_message(groups):
    groups = sorted(groups, key=lambda item: (item["diff"], item["event_date"]))
    lines = ["🎯 智能重要日提醒"]
    for group in groups:
        lines.append("")
        lines.append(_format_countdown_group(group))
        lines.append(_important_day_action(group))
    return "\n".join(lines)


def _important_day_title(groups):
    min_diff = min(group["diff"] for group in groups)
    if min_diff == 0:
        return "重要日提醒: 今天"
    if min_diff == 1:
        return "重要日提醒: 明天"
    return f"重要日提醒: 还有 {min_diff} 天"


def _format_birthday_line(event, diff):
    birth_text = _birth_info_text(event)
    prefix = f"{birth_text}；" if birth_text else ""
    return f"{_display_event_name(event)}：{prefix}{_birthday_tail(event, diff)}"


def _format_date_line(event, diff):
    if diff < 0:
        return f"{_display_event_name(event)}：{_date_label(event)}，已过去 {abs(diff)} 天"
    return f"{_display_event_name(event)}：{_date_label(event)}，{_short_distance_text(diff)}"


def get_countdown():
    """获取自定义倒数日（生日分组展示，普通事件只倒计时）"""
    if not COUNTDOWN_EVENTS:
        _load_countdown_events()
    if not COUNTDOWN_EVENTS:
        return ""

    today = now_bjt().date()
    birthday_rows = []
    date_rows = []
    for event in COUNTDOWN_EVENTS:
        event_date = event["event_date"]
        diff = (event_date - today).days

        if event.get("birthday"):
            birthday_rows.append((diff, event["event_date"], event))
            continue

        date_rows.append((diff, event["event_date"], event))

    lines = []
    birthday_groups = _group_countdown_rows(birthday_rows)
    date_groups = _group_countdown_rows(date_rows)

    if birthday_groups:
        lines.append("🎂 生日提醒:")
        birthday_limit = env_int("COUNTDOWN_BIRTHDAY_LIMIT", 3) or 3
        birthday_limit = max(1, birthday_limit)
        for group in birthday_groups[:birthday_limit]:
            lines.append(f"  {_format_birthday_group(group['events'], group['diff'])}")
        hidden = len(birthday_groups) - birthday_limit
        if hidden > 0:
            nearest_diff = birthday_groups[birthday_limit]["diff"]
            lines.append(f"  ... 还有 {hidden} 组生日已收起，最近一组{_short_distance_text(nearest_diff)}")

    if date_groups:
        if lines:
            lines.append("")
        lines.append("📅 重要日期:")
        date_limit = env_int("COUNTDOWN_DATE_LIMIT", 5) or 5
        date_limit = max(1, date_limit)
        for group in date_groups[:date_limit]:
            lines.append(f"  {_format_date_group(group['events'], group['diff'])}")
        hidden = len(date_groups) - date_limit
        if hidden > 0:
            lines.append(f"  ... 还有 {hidden} 组日期已收起")

    if lines:
        return "🗓 倒数日:\n" + "\n".join(lines)
    return ""

# ================= 生活指数 =================

def get_life_index(weather_text):
    """根据天气生成生活指数（本地计算）"""
    if not weather_text:
        return ""

    match = re.search(r'([+-]?\d+)\s*°?[CcFf]', weather_text)
    if not match:
        return ""
    temp = int(match.group(1))
    if '°F' in weather_text or '°f' in weather_text:
        temp = (temp - 32) * 5 // 9

    today = now_bjt().strftime('%Y-%m-%d')
    seed = int(hashlib.md5(("index" + today).encode()).hexdigest()[:8], 16)

    # 紫外线指数
    if temp >= 30:
        uv = "很强 ☀️ 注意防晒"
    elif temp >= 25:
        uv = "较强 🌤 涂防晒霜"
    elif temp >= 20:
        uv = "中等 ⛅ 适当防护"
    else:
        uv = "较弱 ☁️ 无需特别防护"

    # 运动指数
    if temp >= 35 or temp <= 0:
        sport = "不宜 🚫 避免户外运动"
    elif temp >= 28:
        sport = "较不宜 🌡 选择室内运动"
    elif temp >= 15:
        sport = "适宜 ✅ 户外运动好时机"
    else:
        sport = "较适宜 🧥 注意保暖"

    # 洗车指数
    weather_lower = weather_text.lower()
    if any(k in weather_lower for k in ['rain', '雨', 'snow', '雪', 'shower']):
        wash = "不宜 🚫 明天再洗"
    elif any(k in weather_lower for k in ['cloud', '阴', 'overcast']):
        wash = "较不宜 ☁️ 建议等等"
    else:
        wash = "适宜 ✅ 适合洗车"

    # 穿衣指数
    if temp >= 33:
        dress = "短袖短裤 👕"
    elif temp >= 26:
        dress = "薄衬衫/T恤 👔"
    elif temp >= 20:
        dress = "薄外套+T恤 🧥"
    elif temp >= 15:
        dress = "外套+长袖 🧥"
    elif temp >= 10:
        dress = "厚外套+毛衣 🧣"
    elif temp >= 0:
        dress = "棉衣+保暖内衣 🧤"
    else:
        dress = "羽绒服+围巾 🧣"

    # 舒适度
    if 18 <= temp <= 26:
        comfort = "舒适 😊"
    elif 10 <= temp <= 32:
        comfort = "较舒适 🙂"
    else:
        comfort = "不舒适 😣"

    lines = [
        f"☀️ 紫外线: {uv}",
        f"🏃 运动: {sport}",
        f"🚗 洗车: {wash}",
        f"👔 穿衣: {dress}",
        f"😌 舒适度: {comfort}",
    ]
    return "📊 生活指数:\n  " + "\n  ".join(lines)

# ================= 天气穿衣建议 =================

def get_clothing_advice(weather_text):
    """根据天气文本提供建议"""
    if not weather_text:
        return ""
    # 提取温度
    match = re.search(r'([+-]?\d+)\s*°?[CcFf]', weather_text)
    if not match:
        return ""
    temp_str = match.group(1)
    try:
        temp = int(temp_str)
    except:
        return ""

    # 如果是华氏度，转换为摄氏度（备用逻辑）
    if '°F' in weather_text or '°f' in weather_text:
        temp = (temp - 32) * 5 // 9

    if temp >= 35:
        return "🔥 高温预警！注意防暑降温，多喝水"
    elif temp >= 28:
        return "👕 适合穿短袖短裤，注意防晒"
    elif temp >= 20:
        return "👔 早晚温差大，建议带件薄外套"
    elif temp >= 10:
        return "🧥 天气转凉，记得穿外套"
    elif temp >= 0:
        return "🧣 注意保暖，围巾手套安排上"
    else:
        return "🧤 严寒天气，羽绒服必备，注意防滑"

# ================= 假期倒计时 =================

# 2026年中国法定节假日（按时间顺序）
HOLIDAYS_2026 = [
    ("元旦", date(2026, 1, 1)),
    ("春节", date(2026, 2, 17)),
    ("清明", date(2026, 4, 5)),
    ("劳动节", date(2026, 5, 1)),
    ("端午", date(2026, 6, 19)),
    ("中秋", date(2026, 9, 27)),
    ("国庆", date(2026, 10, 1)),
    # 2027
    ("元旦", date(2027, 1, 1)),
    ("春节", date(2027, 2, 6)),
]

def get_holiday_countdown():
    """获取最近的假期倒计时"""
    today = now_bjt().date()
    for name, h_date in HOLIDAYS_2026:
        diff = (h_date - today).days
        if diff > 0:
            if diff == 1:
                return f"🏖 明天就是{name}啦！🎉"
            elif diff <= 3:
                return f"🏖 距{name}还有 {diff} 天，马上到了！"
            elif diff <= 7:
                return f"🏖 距{name}还有 {diff} 天，倒计时中~"
            else:
                return f"🏖 距{name}还有 {diff} 天"
        elif diff == 0:
            return f"🏖 今天是{name}！节日快乐！🎉"
    return ""

# ================= 日出日落 =================

def get_sun_info():
    """获取日出日落时间（使用免费 API）"""
    try:
        resp = requests.get(f"https://api.sunrise-sunset.org/json?formatted=0&date=today", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get('status') == 'OK':
                results = data['results']
                # 转换为北京时间 (UTC+8)
                sunrise_utc = datetime.fromisoformat(results['sunrise'].replace('Z', '+00:00'))
                sunset_utc = datetime.fromisoformat(results['sunset'].replace('Z', '+00:00'))
                sunrise_bjt = sunrise_utc.astimezone(BJT).strftime('%H:%M')
                sunset_bjt = sunset_utc.astimezone(BJT).strftime('%H:%M')
                # 计算日照时长
                day_length = int(results.get('day_length', 0))
                hours = day_length // 3600
                minutes = (day_length % 3600) // 60
                return f"🌅 日出 {sunrise_bjt} | 🌇 日落 {sunset_bjt} | ☀️ 日照 {hours}h{minutes}m"
    except Exception as e:
        log(f"⚠️ 日出日落 API 请求失败: {e}")
    return ""

# ================= 积分预测 =================

def get_points_prediction(data, email, points, plans_list):
    """根据积分增速预测达成目标的日期"""
    history = data.get("points_history", {}).get(email, [])
    if len(history) < 2 or not plans_list:
        return None

    recent = history[-7:]
    if len(recent) < 2:
        return None
    total_change = recent[-1]["points"] - recent[0]["points"]
    days_span = len(recent) - 1
    daily_rate = total_change / days_span if days_span > 0 else 0

    if daily_rate <= 0:
        return None

    pts = int(points)
    predictions = []
    for p in plans_list:
        if not p['ready'] and p['diff'] > 0:
            days_needed = p['diff'] / daily_rate
            target_date = (now_bjt() + timedelta(days=days_needed)).strftime('%m月%d日')
            predictions.append(f"  📍 {p['need']}分→{p['days']}天: 预计 {target_date} 达成")

    if not predictions:
        return None
    return "🔮 积分预测 (基于日均+" + f"{daily_rate:.0f}分):\n" + "\n".join(predictions)

# ================= 签到成就系统 =================

ACHIEVEMENTS = [
    ("first_checkin", "🔰 初来乍到", "完成第一次签到"),
    ("streak_3", "⭐ 三日之约", "连续签到 3 天"),
    ("streak_7", "🔥 一周不断", "连续签到 7 天"),
    ("streak_30", "💎 月度达人", "连续签到 30 天"),
    ("streak_100", "👑 百日王者", "连续签到 100 天"),
    ("streak_365", "🏆 年度传说", "连续签到 365 天"),
    ("points_100", "💰 小有积蓄", "积分达到 100"),
    ("points_500", "💰 积分富翁", "积分达到 500"),
    ("points_1000", "💰 千分大佬", "积分达到 1000"),
    ("total_7", "📅 签到新手", "累计签到 7 天"),
    ("total_30", "📅 签到常客", "累计签到 30 天"),
    ("total_100", "📅 签到元老", "累计签到 100 天"),
    ("total_365", "📅 签到传说", "累计签到 365 天"),
]

def check_achievements(data, email, points, streak_count, checkin_ok):
    """检查并解锁新成就，返回新解锁的成就列表"""
    if email not in data.get("achievements", {}):
        if "achievements" not in data:
            data["achievements"] = {}
        data["achievements"][email] = []

    unlocked = set(data["achievements"][email])
    new_achievements = []

    # 累计签到天数
    total_days = len(data.get("checkin_dates", {}).get(email, []))

    checks = {
        "first_checkin": checkin_ok,
        "streak_3": streak_count >= 3,
        "streak_7": streak_count >= 7,
        "streak_30": streak_count >= 30,
        "streak_100": streak_count >= 100,
        "streak_365": streak_count >= 365,
        "points_100": points >= 100,
        "points_500": points >= 500,
        "points_1000": points >= 1000,
        "total_7": total_days >= 7,
        "total_30": total_days >= 30,
        "total_100": total_days >= 100,
        "total_365": total_days >= 365,
    }

    for ach_id, condition in checks.items():
        if condition and ach_id not in unlocked:
            unlocked.add(ach_id)
            for aid, icon_desc, desc in ACHIEVEMENTS:
                if aid == ach_id:
                    new_achievements.append(f"{icon_desc} — {desc}")
                    break

    data["achievements"][email] = list(unlocked)
    return new_achievements

def format_achievements(data, email):
    """格式化已解锁成就"""
    unlocked = data.get("achievements", {}).get(email, [])
    if not unlocked:
        return ""
    total = len(ACHIEVEMENTS)
    count = len(unlocked)
    icons = []
    for ach_id, icon_desc, desc in ACHIEVEMENTS:
        if ach_id in unlocked:
            icons.append(icon_desc.split(" ")[0])  # 只取 emoji
    progress = round(count / total * 100)
    return f"🏅 成就: {count}/{total} ({progress}%) {''.join(icons)}"

def format_new_achievements(new_list):
    """格式化新解锁成就通知"""
    if not new_list:
        return ""
    lines = ["", "🎊 🎊 🎊 新成就解锁！🎊 🎊 🎊"]
    for ach in new_list:
        lines.append(f"  ✨ {ach}")
    return "\n".join(lines)

# ================= 周报/月报 =================

def is_weekly_report_day():
    """判断今天是否是周报日（周日）"""
    return now_bjt().weekday() == 6  # 周日

def is_monthly_report_day():
    """判断今天是否是月报日（月末最后一天）"""
    today = now_bjt().date()
    tomorrow = today + timedelta(days=1)
    return tomorrow.month != today.month

def format_weekly_report(data, email, points):
    """生成周报"""
    dates_list = data.get("checkin_dates", {}).get(email, [])
    today = now_bjt().date()
    week_start = today - timedelta(days=today.weekday())  # 本周一
    week_prefix = [str(week_start + timedelta(days=i)) for i in range(7)]
    week_checked = sum(1 for d in dates_list if d in week_prefix)

    history = data.get("points_history", {}).get(email, [])
    week_points_change = 0
    if len(history) >= 2:
        week_ago = today - timedelta(days=7)
        pts_before = None
        pts_now = None
        for r in history:
            d = datetime.strptime(r["date"], '%Y-%m-%d').date()
            if d <= week_ago:
                pts_before = r["points"]
            pts_now = r["points"]
        if pts_before and pts_now:
            week_points_change = pts_now - pts_before

    lines = [
        "",
        "━━━━━━ 📊 本周签到周报 ━━━━━━",
        "",
        f"📅 本周签到: {week_checked}/7 天",
        f"💰 本周积分: {'+' if week_points_change >= 0 else ''}{week_points_change}",
    ]

    streak = data.get("checkin_streak", {}).get(email, {})
    if streak.get("count", 0) >= 7:
        lines.append(f"🔥 连续签到: {streak['count']} 天，保持住！")
    elif week_checked == 7:
        lines.append("🌟 本周全勤！完美签到！")

    return "\n".join(lines)

def format_monthly_report(data, email, points):
    """生成月报"""
    dates_list = data.get("checkin_dates", {}).get(email, [])
    today = now_bjt().date()
    month_start = today.replace(day=1)
    month_prefix = today.strftime('%Y-%m')
    month_dates = [d for d in dates_list if d.startswith(month_prefix)]
    month_days = (today - month_start).days + 1
    checked = len(month_dates)
    rate = checked * 100 // month_days if month_days > 0 else 0

    history = data.get("points_history", {}).get(email, [])
    month_points_change = 0
    if len(history) >= 2:
        pts_start = None
        pts_end = None
        for r in history:
            if r["date"].startswith(month_prefix):
                if pts_start is None:
                    pts_start = r["points"]
                pts_end = r["points"]
        if pts_start and pts_end:
            month_points_change = pts_end - pts_start

    lines = [
        "",
        "━━━━━━ 📊 本月签到月报 ━━━━━━",
        "",
        f"📅 本月签到: {checked}/{month_days} 天 ({rate}%)",
        f"💰 本月积分: {'+' if month_points_change >= 0 else ''}{month_points_change}",
    ]

    if rate >= 90:
        lines.append("🌟 本月签到率优秀！继续保持！")
    elif rate >= 70:
        lines.append("👍 本月签到率不错，加油！")
    else:
        lines.append("💪 本月签到率有待提升，加油！")

    return "\n".join(lines)

# ================= 积分换算人民币 =================

def calc_rmb_value(points):
    """将积分换算为人民币价值（基于 GLaDOS 定价）"""
    # GLaDOS 官方定价参考：年费约 $30 USD ≈ 216 RMB
    # 500分 = 100天 → 约 59 RMB (100天年费比例)
    # 所以 1分 ≈ 0.118 RMB
    if not isinstance(points, int) or points <= 0:
        return ""
    rmb = points * 0.118
    return f"💵 折合人民币: 约 ¥{rmb:.1f}"

# ================= 签到日志导出 =================

def export_checkin_log(data, email):
    """导出签到日志为 CSV"""
    dates_list = data.get("checkin_dates", {}).get(email, [])
    history = data.get("points_history", {}).get(email, [])
    if not dates_list:
        return ""

    # 合并数据
    points_map = {r["date"]: r["points"] for r in history}
    rows = []
    for d in sorted(dates_list):
        rows.append({
            "日期": d,
            "签到": "✅",
            "积分": points_map.get(d, ""),
        })

    try:
        with open(EXPORT_FILE, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=["日期", "签到", "积分"])
            writer.writeheader()
            writer.writerows(rows)
        return f"📋 日志已导出: {EXPORT_FILE.name} ({len(rows)} 条记录)"
    except Exception as e:
        log(f"⚠️ 导出日志失败: {e}")
        return ""

# ================= 签到周年纪念 =================

def get_anniversary(data, email):
    """检查签到周年纪念"""
    dates_list = data.get("checkin_dates", {}).get(email, [])
    if not dates_list:
        return ""
    first_date = min(dates_list)
    first = datetime.strptime(first_date, '%Y-%m-%d').date()
    today = now_bjt().date()
    total_days = (today - first).days

    # 里程碑
    milestones = [100, 200, 365, 500, 730, 1000]
    for m in milestones:
        if total_days == m:
            if m >= 365:
                years = m // 365
                return f"🎂 恭喜！今天是您签到第 {m} 天！已坚持 {years} 年，非凡毅力！"
            else:
                return f"🎂 里程碑！今天是您签到第 {m} 天！继续加油！"

    # 周年
    if today.month == first.month and today.day == first.day and total_days >= 365:
        years = total_days // 365
        return f"🎂 签到 {years} 周年纪念日！感谢一路坚持！"

    return ""

def is_checkin_success(message):
    """判断 GLaDOS 签到是否成功，兼容重复签到响应。"""
    text = str(message or "").lower()
    if 'please checkin via' in text or 'unauthorized' in text or 'failure' in text:
        return False
    return any(k in text for k in ['checkin', 'repeat', 'repeats', 'already', '已签到', '签到成功'])


# ---- 认证/会话诊断工具（同步自上游 2026-10 #19 / #23，2026-11 #28 UA 容错）----

class UserAgentConfigurationError(ValueError):
    """本地 User-Agent 输入非法；错误信息绝不回显用户提供的原值。"""


def normalize_user_agent(raw):
    """容错处理常见的复制粘贴问题，但不改动真实浏览器 UA 本体（上游 #28）。"""
    if any((ord(char) < 32 and char not in (chr(9), chr(13), chr(10))) or ord(char) == 127 for char in raw):
        raise UserAgentConfigurationError('含有无效控制字符，请重新复制浏览器的 User-Agent')
    value = raw.strip()
    if not value:
        return '', False
    if chr(13) in value or chr(10) in value:
        raise UserAgentConfigurationError('含有换行，请粘贴完整单行 User-Agent')
    try:
        value.encode('latin-1')
    except UnicodeEncodeError:
        raise UserAgentConfigurationError(
            '含有不支持的字符，请重新复制浏览器的 User-Agent，不要加入说明文字或中文引号'
        ) from None

    original = value
    prefix_removed = False
    if value.lower().startswith('user-agent:'):
        value = value[len('user-agent:'):].strip()
        prefix_removed = True
    if len(value) >= 2 and value[0] == value[-1]:
        inner = value[1:-1]
        # 撇号是合法的 product-token 字符：只有包裹整条含空格的浏览器字符串、
        # 或复制了请求头名称时才剥外层单引号；双引号不是 token 字符。
        single_quote_wrapper = value[0] == "'" and (
            not inner or any(char in ' \t' for char in inner)
            or inner.lower().startswith('user-agent:')
        )
        if value[0] == '"' or single_quote_wrapper:
            value = inner.strip()
    if not prefix_removed and value.lower().startswith('user-agent:'):
        value = value[len('user-agent:'):].strip()
    if not value:
        raise UserAgentConfigurationError('只有请求头名称或引号，没有 User-Agent 值')
    if value[0] == '"' or value[-1] == '"':
        raise UserAgentConfigurationError('外层双引号不成对或重复，请只保留 User-Agent 值')
    if len(value) >= 2 and value[0] == value[-1] == "'" and any(char in ' \t' for char in value):
        raise UserAgentConfigurationError('包裹 User-Agent 的单引号重复，请只保留 User-Agent 值')
    if value.lower().startswith('user-agent:'):
        raise UserAgentConfigurationError('请求头名称重复，请只保留 User-Agent 值')
    return value, value != original


def get_browser_headers():
    """按创建会话的浏览器 UA 构造请求头（上游 #19 + #28 容错）。

    新版 GLaDOS 会校验 User-Agent 与 Sec-CH-UA* 客户端提示是否和登录会话
    匹配；只改 UA 字符串而不改 Sec-CH-UA 头，仍会被判定为设备不匹配。
    UA 中的复制粘贴问题（引号、"User-Agent:" 前缀）由 normalize 容错，
    非法输入抛 UserAgentConfigurationError（不回显原值）。
    """
    user_agent, _ = normalize_user_agent(os.environ.get("GLADOS_USER_AGENT", ""))
    user_agent = user_agent or DEFAULT_USER_AGENT
    headers = {'User-Agent': user_agent}

    # Chrome/Chromium 浏览器会随请求附带 Sec-CH-UA 系列头，这里按 UA 重建，
    # 保持与真实浏览器一致。非 Chromium UA（如 Firefox/Safari）不附带。
    chrome = re.search(r'(?:Chrome|Chromium)/(\d+)', user_agent)
    if chrome:
        major = chrome.group(1)
        if 'Macintosh' in user_agent:
            platform = 'macOS'
        elif 'Windows' in user_agent:
            platform = 'Windows'
        elif 'Android' in user_agent:
            platform = 'Android'
        elif 'Linux' in user_agent:
            platform = 'Linux'
        else:
            platform = 'Unknown'

        headers.update({
            'Sec-CH-UA': (
                f'"Chromium";v="{major}", '
                f'"Google Chrome";v="{major}", '
                '"Not_A Brand";v="99"'
            ),
            'Sec-CH-UA-Mobile': '?1' if 'Mobile' in user_agent else '?0',
            'Sec-CH-UA-Platform': f'"{platform}"',
        })

    return headers


def log_user_agent_configuration():
    """校验并提示当前 UA 配置（上游 #28：容错解析）；配置非法返回 False。"""
    try:
        user_agent, normalized = normalize_user_agent(os.environ.get('GLADOS_USER_AGENT', ''))
    except UserAgentConfigurationError as error:
        log(f'❌ User-Agent 配置错误: {error}')
        return False
    status = '已配置' if user_agent else '未配置，使用默认值'
    if normalized:
        status += '（已自动去除外层引号或请求头名称）'
    log('浏览器 User-Agent: ' + status)
    return True


def is_non_retryable_checkin_result(result):
    """认证/设备类失败：重试无法修复，必须停止请求（上游 #19/#23）。

    覆盖：code=-2、HTTP 401/403（req() 返回 http-auth-rejected）、
    device-mismatch、没有权限/permission/unauthorized、
    automated check-in detected（服务端明确拒绝自动化签到）、
    please checkin via（要求走浏览器人工签到，本项目原有的失效判定）。
    """
    if not isinstance(result, dict):
        return False
    code = result.get('code')
    reason = str(result.get('reason', '')).strip().lower()
    message = str(result.get('message', '')).strip().lower()
    return (
        code == -2
        or result.get('http_status') in (401, 403)
        or reason == 'device-mismatch'
        or '没有权限' in message
        or 'permission' in message
        or 'unauthorized' in message
        or 'automated check-in detected' in message
        or 'please checkin via' in message
    )


def is_missing_api_response(result):
    """请求层面就没拿到 API 响应（网络/格式异常），与"服务端拒绝"区分开。"""
    return not isinstance(result, dict) or result.get('request_failed') is True


def is_turnstile_checkin_result(result):
    """服务端是否挡自动化签到、要求 Cloudflare Turnstile 人机验证。

    上游 2026-11 起新增：服务端会对自动化签到返回 turnstile 栅栏。
    这类失败靠重试永远过不了，必须人工去官网完成验证，所以单独识别、停止无效重试。
    """
    if not isinstance(result, dict):
        return False
    reason = str(result.get('reason', '')).strip().lower()
    message = str(result.get('message', '')).strip().lower()
    return reason == 'turnstile' or 'cloudflare verification failed' in message


def summarize_checkin_failure(result):
    """安全失败摘要（上游 #23 + #28）：固定标签 + 白名单元数据。

    服务端原始响应可能包含邮箱等隐私内容或 HTML 错误页，绝不回显；
    只输出确定非敏感的 code / http_status / reason。
    """
    if not isinstance(result, dict):
        return '未收到有效 API 响应；本次请求失败，今日签到状态未知'

    reason = str(result.get('reason', '')).strip().lower()
    message = str(result.get('message', '')).strip().lower()
    if reason == 'checkin-challenge-unavailable':
        label = '未获取有效签到验证，本次未提交签到，请稍后重试'
    elif reason == 'checkin-challenge-expired':
        label = '签到验证已过期，本次未提交签到，请稍后重试'
    elif result.get('request_failed') is True:
        if result.get('invalid_headers') is True:
            label = '请求头格式无效，请检查 Cookie 和 User-Agent 格式'
        elif result.get('invalid_response') is True:
            label = '服务响应格式异常，未收到有效 API 响应'
        else:
            label = '网络或服务暂时异常，未收到有效 API 响应'
        label += '；本次请求失败，今日签到状态未知'
    elif is_turnstile_checkin_result(result):
        label = '服务端要求 Cloudflare Turnstile 人机验证。请先核对官网流水，再按页面提示完成签到'
    elif reason == 'device-mismatch':
        label = '服务端拒绝设备校验；请核对会话和 User-Agent 配置'
    elif 'automated check-in detected' in message:
        label = '服务端拒绝自动签到；请核对会话配置，仍失败时联系服务方'
    elif is_non_retryable_checkin_result(result):
        label = '服务端拒绝会话认证或访问'
    else:
        label = '签到失败'
    details = []
    code = result.get('code')
    if type(code) is int and -999 <= code <= 999:
        details.append(f'code={code}')
    status = result.get('http_status')
    if type(status) is int and 100 <= status <= 599:
        details.append(f'http_status={status}')
    if result.get('request_failed') is True and result.get('timed_out') is True:
        details.append('timeout=true')
    if reason in ('device-mismatch', 'http-auth-rejected', 'turnstile'):
        details.append(f'reason={reason}')
    return label + (f" [{', '.join(details)}]" if details else '')


def is_normal_checkin_result(result):
    """返回 True 表示新签到成功或"已签过"这类无害响应。"""
    if is_missing_api_response(result):
        return False
    if is_non_retryable_checkin_result(result):
        return False
    if is_turnstile_checkin_result(result):
        return False
    message = str(result.get('message', '')).strip().lower()
    if any(marker in message for marker in NORMAL_CHECKIN_MESSAGES):
        return True
    # GLaDOS 历史上用 code=0 表示成功；重复/观察类新响应用 code=1，已由上面覆盖。
    if result.get('code') == 0:
        return True
    # 兼容本地历史关键词判定（已签到/签到成功 等中文消息）
    return is_checkin_success(message)


def checkin_with_retry(client, attempts=3, delay_seconds=60):
    """重试瞬时/未知失败，不重复发送告警（上游 #28）。返回 (result, success)。"""
    attempts = max(1, attempts)
    last_result = None

    for attempt in range(1, attempts + 1):
        last_result = client.checkin()
        if is_normal_checkin_result(last_result):
            return last_result, True

        if is_non_retryable_checkin_result(last_result):
            log(f"❌ 签到认证失败，不再重试: {summarize_checkin_failure(last_result)}")
            return last_result, False

        if is_turnstile_checkin_result(last_result):
            log(f"🧍 服务端要求 Cloudflare Turnstile 人机验证，停止自动重试（重试也无法通过验证）: {summarize_checkin_failure(last_result)}")
            return last_result, False

        if attempt < attempts:
            log(f"⚠️ 签到第 {attempt}/{attempts} 次失败，{delay_seconds} 秒后重试")
            time.sleep(max(0, delay_seconds))

    return last_result, False


def failure_repair_hint(result):
    """按失败类型给出一行可执行的修复指引（v1.11.0 新增）。

    与 summarize_checkin_failure 分工：后者说"发生了什么"，
    这个函数说"下一步该做什么"；两者配套 diagnose 模式形成排查闭环。
    """
    if not isinstance(result, dict):
        return "🌐 所有域名请求失败：检查网络连通性；持续失败时确认官方域名可达，或稍后由重试兜底"
    reason = str(result.get('reason', '')).strip().lower()
    message = str(result.get('message', '')).strip().lower()
    status = result.get('http_status')
    if reason == 'device-mismatch':
        return "📱 设备校验失败：把复制该 Cookie 的浏览器 User-Agent 配到 GitHub Variables 的 GLADOS_USER_AGENT，重跑签到"
    if is_turnstile_checkin_result(result):
        return "🧍 服务端要求 Cloudflare Turnstile 人机验证：请登录 glados.cloud 的 console/签到页按提示完成一次人工验证，之后观察下次自动签到是否恢复"
    if 'automated check-in detected' in message:
        return "🤖 官方拒绝自动化签到：先更新 Cookie 并匹配浏览器 UA；仍失败说明官方收紧策略，需人工签到或联系服务方"
    if status in (401, 403) or reason == 'http-auth-rejected':
        return "🔑 会话被拒绝(401/403)：重新登录 glados.cloud，用 Cookie-Editor 导出完整 gld:sess + gld:sess.sig 更新 GLADOS_COOKIE，先用 mode=diagnose 验证"
    if 'please checkin via' in message:
        return "🖐️ 官方要求浏览器人工签到：同上，先更新 Cookie 与 UA；仍失败需改人工签到"
    code = result.get('code')
    if code == -2 or '没有权限' in message or 'permission' in message or 'unauthorized' in message:
        return "🔑 认证失效：更新 Secrets 里的 GLADOS_COOKIE（gld:sess + gld:sess.sig），并用 mode=diagnose 验证"
    return "ℹ️ 未识别的失败：查看 Actions 日志定位原因，必要时用 mode=diagnose 单独验证 Cookie"

# GLaDOS 2026-09 起的会话使用 gld:sess / gld:sess.sig；旧版仍使用 koa:sess / koa:sess.sig
CURRENT_SESSION_COOKIES = ('gld:sess', 'gld:sess.sig')
LEGACY_SESSION_COOKIES = ('koa:sess', 'koa:sess.sig')


def get_cookie_names(cookie_header):
    """只返回 Cookie 名集合；值绝不参与日志/返回。"""
    names = set()
    for item in cookie_header.split(';'):
        name, separator, _ = item.strip().partition('=')
        if separator and name:
            names.add(name)
    return names


def get_session_cookie_kind(cookie_header):
    """识别完整的现行会话（gld）或旧版（koa）签名 Cookie 对；无则 None。"""
    names = get_cookie_names(cookie_header)
    if set(CURRENT_SESSION_COOKIES).issubset(names):
        return 'gld'
    if set(LEGACY_SESSION_COOKIES).issubset(names):
        return 'koa'
    return None


def extract_cookie(raw: str):
    """提取 Cookie，支持请求头格式、Cookie-Editor JSON 导出与 JWT Token。"""
    if not raw:
        return None
    raw = raw.strip()
    # 兼容 "Cookie: gld:sess=..." 这类带前缀的复制
    if raw.lower().startswith('cookie:'):
        raw = raw[7:].strip()

    # 1. 直接是 gld/koa 会话 Cookie 请求头格式
    if any(f'{name}=' in raw for name in CURRENT_SESSION_COOKIES + LEGACY_SESSION_COOKIES):
        return raw

    # 2. Cookie-Editor 的 JSON 数组导出，或旧版 {"token": "..."} 格式
    if raw.startswith(('{', '[')):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                pairs = []
                for item in parsed:
                    if not isinstance(item, dict):
                        continue
                    name = item.get('name')
                    value = item.get('value')
                    if name and value is not None:
                        pairs.append(f'{name}={value}')
                cookie = '; '.join(pairs)
                # 必须含完整会话 Cookie 对（gld 或 koa），否则视为无效导出（上游 #19）
                return cookie if cookie and get_session_cookie_kind(cookie) else None
            token = parsed.get('token') if isinstance(parsed, dict) else None
            return f'koa:sess={token}' if token else None
        except (json.JSONDecodeError, AttributeError, TypeError):
            return None

    # 3. JWT Token
    if raw.count('.') == 2 and '=' not in raw and len(raw) > 50:
        return 'koa:sess=' + raw

    # 4. Standard
    return raw

def validate_cookie(raw: str, index: int = 1) -> list:
    """检测 Cookie 格式是否异常，返回警告列表（同时支持 gld:sess 与 koa:sess）"""
    warnings = []
    if not raw:
        return [f"账号 {index}: Cookie 为空"]

    raw = raw.strip()

    # 1. 检查是否包含多余换行
    if '\n' in raw.replace('\\n', ''):
        warnings.append(f"账号 {index}: Cookie 包含换行符，可能导致解析失败")
        warnings.append(f"  👉 修复: 删除 Cookie 中的换行，确保是单行文本")

    # 2. 检查首尾引号
    if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
        warnings.append(f"账号 {index}: Cookie 首尾有多余引号")
        warnings.append(f"  👉 修复: 去掉首尾的 \" 或 ' 引号")

    # 3. 检查是否包含必要字段（gld:sess 或 koa:sess 任一即可）
    has_sess = ('gld:sess=' in raw or 'gld.sess=' in raw
                or 'koa:sess=' in raw or 'koa.sess=' in raw)
    has_sig = 'gld:sess.sig=' in raw or 'koa:sess.sig=' in raw

    if not has_sess:
        # 可能是纯 JWT Token 或其他格式，不算错误
        if raw.count('.') == 2 and len(raw) > 50:
            pass  # JWT Token 格式，extract_cookie 会处理
        elif raw.startswith('{'):
            pass  # JSON 格式
        else:
            warnings.append(f"账号 {index}: 缺少 gld:sess/koa:sess 字段，格式可能不正确")
            warnings.append(f"  👉 正确格式: gld:sess=长字符串; gld:sess.sig=短字符串 (旧版为 koa:sess=...; koa:sess.sig=...)")

    # 4. 检查分号和空格
    if has_sess and ';' in raw:
        parts = raw.split(';')
        for part in parts:
            if part and not part.strip():
                warnings.append(f"账号 {index}: Cookie 包含空的分段（多余分号）")
                warnings.append(f"  👉 修复: 删除多余的分号和空格")
                break

    # 5. 检查是否缺少签名字段
    if has_sess and not has_sig and ('gld:sess.sig' not in raw and 'koa:sess.sig' not in raw):
        warnings.append(f"账号 {index}: 缺少 gld:sess.sig/koa:sess.sig 字段")
        warnings.append(f"  👉 确保同时复制 gld:sess 和 gld:sess.sig 两个 Cookie (旧版为 koa:sess)")

    # 6. 检查长度异常
    if len(raw) < 20:
        warnings.append(f"账号 {index}: Cookie 长度过短 ({len(raw)} 字符)，可能不完整")
    elif len(raw) > 2000:
        warnings.append(f"账号 {index}: Cookie 长度异常 ({len(raw)} 字符)，可能复制了多余内容")

    # 7. 检查 URL 编码问题
    if '%3D' in raw or '%3B' in raw:
        warnings.append(f"账号 {index}: Cookie 包含 URL 编码字符，可能需要解码")
        warnings.append(f"  👉 修复: 使用 Cookie-Editor 扩展直接复制原始值")

    # 8. 检查空格问题（非分隔符位置的空格）
    if '  ' in raw:  # 连续空格
        warnings.append(f"账号 {index}: Cookie 包含连续空格，可能有复制错误")

    return warnings

def get_cookies():
    raw = os.environ.get("GLADOS_COOKIE", "")
    if not raw:
        log("❌ 未配置 GLADOS_COOKIE")
        return []

    # Cookie-Editor 的 JSON 导出是一个完整文档（上游 #19）：
    # 格式化产生的换行、以及 Cookie 值里的 & 都不是“多账号分隔符”，
    # 必须先整体识别，否则 JSON 会被下面的切分逻辑切碎。
    if raw.lstrip().startswith(('{', '[')):
        cookie = extract_cookie(raw)
        if not cookie:
            log("❌ Cookie 看起来是 JSON 导出，但解析失败；请检查格式")
            return []
        parts = [cookie]
    else:
        # 多账号：按换行或 & 切分
        sep = '\n' if '\n' in raw else '&'
        parts = [c for c in raw.split(sep) if c.strip()]

    # 启动时执行 Cookie 格式检测
    all_warnings = []
    for i, part in enumerate(parts, 1):
        warnings = validate_cookie(part, i)
        all_warnings.extend(warnings)

    if all_warnings:
        log("🔒 Cookie 格式检测:")
        for w in all_warnings:
            log(f"   {w}")
        # 如果有严重问题（为空、缺字段），发送告警
        severe = [w for w in all_warnings if '为空' in w or ('缺少' in w and 'sess' in w) or '长度过短' in w]
        if severe:
            send_alert("🔒 Cookie 格式异常", "\n".join(all_warnings))
    else:
        log("🔒 Cookie 格式检测: ✅ 全部正常")

    return [extract_cookie(c) for c in parts]

# ================= 核心逻辑 =================

class GLaDOS:
    def __init__(self, cookie):
        self.cookie = cookie
        self.domain = DOMAINS[0]
        self.email = "?"
        self.left_days = "?"
        self.points = "?"
        self.points_change = "?"
        self.exchange_info = ""
        self.exchange_result = ""  # 自动兑换结果说明（上游 #11）
        self.plan = "?"

        # 2026-09 起新版 GLaDOS 使用 gld:sess 会话；缺少完整的 gld:sess + gld:sess.sig 时
        # 新版接口可能返回"没有权限"。旧版 koa:sess 仍可工作，但建议更新为完整 Cookie。
        self.session_cookie_kind = get_session_cookie_kind(cookie)
        if self.session_cookie_kind != 'gld':
            log("⚠️ Cookie 未包含完整的 gld:sess 与 gld:sess.sig；2026-09 新版接口可能返回“没有权限”，建议更新为完整 Cookie")
        self.plans_list = []  # 存储兑换计划列表
        self.checkin_result = None  # 签到原始响应
        self.earned_points = None  # 本次签到获得积分
        self.points_history_detail = []  # 积分变化明细
        
    def req(self, method, path, data=None, form=False, domains=None):
        """带自动域名切换的请求（上游 #23 + #28/#33）。

        - 认证被拒（401/403）立即停止，绝不换备用域名重放（只会加深风控）
        - 失败返回结构化元数据字典（只含确定非敏感字段），不再返回 None
        - form=True 时以表单提交（兑换接口要求；预设 JSON 头会被拒绝）
        - domains 可锁定单个域名（challenge 的 nonce 只在签发域名有效）
        """
        # 在任何网络请求前校验本地配置，非法 UA 直接报错
        browser_headers = get_browser_headers()
        # 所有域名都失败后，只保留固定、非敏感的失败元数据
        failure = {'request_failed': True, 'reason': 'request-failed'}
        for d in DOMAINS if domains is None else domains:
            try:
                url = f"{d}{path}"
                h = HEADERS.copy()
                # 动态 UA + Sec-CH-UA*：必须与创建 gld:sess 会话的浏览器一致
                h.update(browser_headers)
                h['Cookie'] = self.cookie
                h['Origin'] = d
                h['Referer'] = f"{d}/console/checkin"

                if form:
                    # 表单提交交给 requests 自动设置 Content-Type
                    h.pop('Content-Type', None)
                    resp = requests.post(url, headers=h, data=data, timeout=10)
                elif method == 'GET':
                    resp = requests.get(url, headers=h, timeout=10)
                else:
                    resp = requests.post(url, headers=h, json=data, timeout=10)

                if resp.status_code == 200:
                    payload = resp.json()
                    if isinstance(payload, dict):
                        self.domain = d  # Remember working domain
                        return payload
                    failure['invalid_response'] = True
                    log(f"⚠️ {d} 响应格式异常")
                    continue
                if resp.status_code in (401, 403):
                    # 响应体可能是 HTML 或含隐私内容，不回显
                    return {
                        'http_status': resp.status_code,
                        'reason': 'http-auth-rejected',
                    }
                failure['http_status'] = resp.status_code
                log(f"⚠️ {d} 返回 HTTP {resp.status_code}")
            except (requests.RequestException, ValueError) as e:
                # InvalidHeader 等异常文本可能内嵌 Cookie 值，只打异常类名。
                if isinstance(e, requests.Timeout):
                    failure['timed_out'] = True
                elif isinstance(e, requests.exceptions.InvalidHeader):
                    failure['invalid_headers'] = True
                elif isinstance(e, ValueError):
                    failure['invalid_response'] = True
                log(f"⚠️ {d} 请求失败: {type(e).__name__}")
                continue
        return failure

    def get_status(self):
        """获取状态：天数、邮箱"""
        res = self.req('GET', '/api/user/status')
        if res and 'data' in res:
            d = res['data']
            self.email = d.get('email', 'Unknown')
            self.left_days = str(d.get('leftDays', '?')).split('.')[0]
            return True
        return False

    def get_points(self):
        """获取积分、变化历史、兑换计划"""
        res = self.req('GET', '/api/user/points')
        if res and 'points' in res:
            # 当前积分
            self.points = str(res.get('points', '0')).split('.')[0]

            # 积分变化历史（存储用于展示明细）
            self.points_history_detail = res.get('history', [])

            # 最近一次积分变化
            history = self.points_history_detail
            if history:
                last = history[0]
                change = str(last.get('change', '0')).split('.')[0]
                if not change.startswith('-'):
                    change = '+' + change
                self.points_change = change

            # 兑换计划
            plans = res.get('plans', {})
            pts = int(self.points)
            exchange_lines = []
            self.plans_list = []
            for plan_id, plan_data in plans.items():
                need = plan_data['points']
                days = plan_data['days']
                diff = need - pts
                if diff <= 0:
                    exchange_lines.append(f"✅ {need}分→{days}天 (可兑换)")
                    self.plans_list.append({'need': need, 'days': days, 'diff': 0, 'ready': True})
                else:
                    exchange_lines.append(f"❌ {need}分→{days}天 (差{diff}分)")
                    self.plans_list.append({'need': need, 'days': days, 'diff': diff, 'ready': False})
            self.exchange_info = "<br>".join(exchange_lines)
            return True
        return False

    def checkin(self):
        """执行签到（上游 2026-11 #28/#33 官方 challenge 协议）。

        先 GET /api/user/checkin/challenge 拿 nonce+ttl，等待最短时长后
        以 token/nonce/proof 提交；proof=SHA-256(nonce + ".glados-observe-v1")。
        """
        challenge = self.req('GET', '/api/user/checkin/challenge')
        if is_non_retryable_checkin_result(challenge) or is_missing_api_response(challenge):
            self.checkin_result = challenge
            return challenge
        nonce = challenge.get('nonce')
        ttl = challenge.get('ttl', 300000)
        if (
            challenge.get('code') != 0
            or not isinstance(nonce, str) or not 0 < len(nonce) <= 4096
            or type(ttl) not in (int, float)
            or (type(ttl) is float and not math.isfinite(ttl))
            or ttl <= CHECKIN_CHALLENGE_DELAY * 1000
        ):
            result = {'request_failed': True, 'reason': 'checkin-challenge-unavailable'}
            self.checkin_result = result
            return result

        # nonce 只在签发它的域名有效：POST 绝不换域名重放，外层重试会取新 challenge。
        domain = self.domain
        received_at = time.monotonic()
        proof = hashlib.sha256((nonce + '.glados-observe-v1').encode('utf-8')).hexdigest()
        time.sleep(CHECKIN_CHALLENGE_DELAY)
        if (time.monotonic() - received_at) * 1000 >= ttl:
            result = {'request_failed': True, 'reason': 'checkin-challenge-expired'}
            self.checkin_result = result
            return result
        res = self.req('POST', '/api/user/checkin', {
            'token': urlsplit(domain).hostname,
            'nonce': nonce,
            'proof': proof,
        }, domains=(domain,))
        self.checkin_result = res
        # 尝试从响应中提取本次签到获得积分
        if isinstance(res, dict):
            for key in ['points', 'earned', 'new_points', 'add_points']:
                if key in res:
                    try:
                        self.earned_points = int(float(str(res[key])))
                    except Exception:
                        pass
                    break
        return res

    def exchange(self, plan):
        """兑换会员天数：表单提交 planType（plan100/plan200/plan500，上游 #11）"""
        return self.req('POST', '/api/user/exchange', {'planType': plan}, form=True)


# ================= 自动兑换（上游 #11，本地默认关闭）=================

def get_exchange_plan():
    """读取自动兑换配置，返回计划 ID；关闭或无效时返回 None。

    与上游差异：上游默认 plan500；本地默认 off（不配置就只提醒不真兑换），
    需要自动兑换时显式设置 EXCHANGE_PLAN=plan100/plan200/plan500。
    """
    raw = os.environ.get("EXCHANGE_PLAN", "").strip().lower()
    if raw in EXCHANGE_DISABLED_VALUES:
        return None
    if raw in EXCHANGE_PLANS:
        return raw
    log(f"⚠️ EXCHANGE_PLAN 值 '{raw}' 无效 (可选: {'/'.join(EXCHANGE_PLANS)}/off)，本次跳过兑换")
    return None


def auto_exchange(g, plan_id):
    """积分达标时自动兑换会员天数，返回用于推送的兑换说明"""
    info = EXCHANGE_PLANS[plan_id]
    need, days = info["points"], info["days"]

    try:
        pts = int(float(g.points))
    except (TypeError, ValueError):
        log("⚠️ 积分查询失败，跳过兑换")
        return "⚠️ 兑换跳过(积分查询失败)"

    if pts < need:
        return f"⏭️ 积分不足({pts}/{need})，攒够自动兑换{days}天"

    res = g.exchange(plan_id)
    if res and res.get('code') == 0:
        log(f"🎁 自动兑换成功: {need}分 → +{days}天")
        # 兑换消耗积分、增加天数，刷新后推送里才是最新数据
        g.get_status()
        g.get_points()
        return f"🎁 兑换成功 +{days}天 (消耗{need}分)"

    err = res.get('message', 'Failure') if res else "Network Error"
    log(f"⚠️ 自动兑换失败: {err}")
    return f"⚠️ 兑换失败({err})"

# ================= 主程序 =================

def send_heartbeat_check():
    """检查最近一个签到 slot 是否成功运行，未成功则 Bark 告警。"""
    log("💓 GLaDOS 心跳监控开始...")
    data = load_data()
    bark_key = os.environ.get("BARK_KEY")
    now = now_bjt()
    slot_time, slot_dt, due_dt, due = _heartbeat_slot_due()
    slot = _slot_key(slot_dt, slot_time)
    configured_times = ", ".join(t.strftime("%H:%M") for t in _configured_checkin_times())
    force = env_flag("HEARTBEAT_FORCE", False)
    has_success = _slot_has_success(data, slot)
    alerted = _heartbeat_already_alerted(data, slot)

    log("🔎 心跳核对参数:")
    log(f"   当前北京时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"   CHECKIN_HOURS: {os.environ.get('CHECKIN_HOURS') or '09:30,21:30'} -> {configured_times}")
    log(f"   HEARTBEAT_GRACE_MINUTES: {_heartbeat_grace_minutes()}")
    log(f"   当前核对 slot: {slot}")
    log(f"   slot 时间: {slot_dt.strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"   应开始核对时间: {due_dt.strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"   是否到核对时间: {due}")
    log(f"   HEARTBEAT_FORCE: {force}")
    log(f"   该 slot 是否已有成功签到: {has_success}")
    log(f"   该 slot 今日是否已告警: {alerted}")
    log("🧾 最近签到运行记录:")
    for line in _heartbeat_debug_records(data).splitlines():
        log(f"   {line}")

    if not bark_key:
        log("⚠️ 未配置 BARK_KEY，无法发送心跳告警；本次仅输出核对日志")
        return

    if not due and not force:
        log(f"⏭️ 当前 slot {slot} 尚未到告警时间，预计 {due_dt.strftime('%H:%M')} 后检查")
        return

    if has_success:
        log(f"✅ 心跳正常: {slot} 已有成功签到记录")
        return

    if alerted and not force:
        log(f"⏭️ 心跳告警已发送过: {slot}")
        return

    recent = _recent_run_summary(data) or "暂无历史成功记录，可能是首次运行或缓存未恢复。"
    body = (
        f"未检测到 {slot} 的成功签到记录。\n\n"
        f"建议检查 cron-job.org 是否触发了 GitHub Actions，或查看 Actions 最近运行状态。\n\n"
        f"最近记录:\n{recent}"
    )
    ok = bark_event_push(
        bark_key,
        f"GLaDOS 心跳告警: {slot_time.strftime('%H:%M')} 未签到",
        body,
        level=env_text("HEARTBEAT_BARK_LEVEL", "timeSensitive"),
        sound=env_text("HEARTBEAT_BARK_SOUND", "alarm"),
        group_suffix="心跳",
        url=bark_url_or_shortcut("HEARTBEAT_BARK_URL", "HEARTBEAT", github_actions_url()),
    )
    if ok:
        _mark_heartbeat_alerted(data, slot)
        save_data(data)
        log(f"📣 心跳告警已发送: {slot}")


def _actions_monitor_state(data):
    if "actions_monitor" not in data:
        data["actions_monitor"] = {}
    return data["actions_monitor"]


def _remember_current_actions_monitor_run(state):
    current_run_id = os.environ.get("GITHUB_RUN_ID")
    if not current_run_id:
        return
    ignored = [str(item) for item in state.get("ignored_run_ids", [])]
    current_run_id = str(current_run_id)
    if current_run_id in ignored:
        ignored.remove(current_run_id)
    ignored.insert(0, current_run_id)
    state["ignored_run_ids"] = ignored[:30]


def _actions_monitor_repo():
    return (
        env_text("ACTIONS_MONITOR_REPO")
        or os.environ.get("GITHUB_REPOSITORY")
        or "ofobike/2026-glados-checkin"
    ).strip()


def _actions_monitor_workflow():
    return env_text("ACTIONS_MONITOR_WORKFLOW", "checkin.yml")


def _actions_monitor_token():
    return (
        env_text("ACTIONS_MONITOR_TOKEN")
        or env_text("GH_TOKEN")
        or env_text("GITHUB_TOKEN")
    )


def _actions_repo_actions_url(repo):
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    if repo:
        return f"{server}/{repo}/actions"
    return github_actions_url()


def _actions_run_url(run, repo=None):
    return run.get("html_url") or _actions_repo_actions_url(repo or _actions_monitor_repo())


def _actions_run_started_at(run):
    return run.get("run_started_at") or run.get("created_at") or ""


def _parse_github_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(BJT)
    except Exception:
        return None


def _format_github_time(value):
    dt = _parse_github_time(value)
    if not dt:
        return str(value or "未知")
    return dt.strftime("%Y年%m月%d日 %H:%M")


def _actions_run_duration(run):
    start = _parse_github_time(_actions_run_started_at(run))
    end = _parse_github_time(run.get("updated_at"))
    if not start or not end or end < start:
        return "未知"
    seconds = int((end - start).total_seconds())
    if seconds < 60:
        return f"{seconds} 秒"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}分{seconds:02d}秒"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}小时{minutes:02d}分"


def _actions_run_mode(run):
    messages = [
        run.get("display_title") or "",
        run.get("head_commit", {}).get("message") or "",
    ]
    for message in messages:
        match = re.search(r"mode[=:]\s*([A-Za-z0-9_-]+)", message, re.IGNORECASE)
        if match:
            return match.group(1)
        normalized = str(message).strip().lower().replace("-", "_")
        if normalized in (
            "actions_monitor",
            "action_monitor",
            "github_actions",
            "actions",
            "checkin",
            "heartbeat",
            "morning",
            "reminder",
            "habit",
        ):
            return normalized
    event = run.get("event") or "未知"
    return "手动/定时" if event == "workflow_dispatch" else event


def _is_actions_monitor_run(run):
    mode = str(_actions_run_mode(run)).strip().lower().replace("-", "_")
    return mode in ("actions_monitor", "action_monitor", "github_actions", "actions")


def _actions_run_summary_lines(run, failure_streak=0):
    conclusion = run.get("conclusion") or run.get("status") or "unknown"
    status_text = {
        "success": "成功",
        "failure": "失败",
        "cancelled": "已取消",
        "timed_out": "超时",
        "action_required": "需要处理",
        "in_progress": "运行中",
        "queued": "排队中",
    }.get(conclusion, conclusion)
    lines = [
        f"工作流: {run.get('name') or _actions_monitor_workflow()}",
        f"状态: {status_text}",
        f"分支: {run.get('head_branch') or '未知'}",
        f"模式: {_actions_run_mode(run)}",
        f"运行号: #{run.get('run_number') or run.get('id')}",
        f"开始时间: {_format_github_time(_actions_run_started_at(run))}",
        f"耗时: {_actions_run_duration(run)}",
    ]
    if failure_streak:
        lines.append(f"连续失败: {failure_streak} 次")
    actor = run.get("actor", {}).get("login")
    if actor:
        lines.append(f"触发人: {actor}")
    title = run.get("display_title")
    if title:
        lines.append(f"标题: {title}")
    return lines


def _actions_monitor_body(run, failure_streak=0):
    lines = ["🤖 GitHub Actions 监控", ""]
    lines.extend(_actions_run_summary_lines(run, failure_streak=failure_streak))
    lines.append("")
    if run.get("conclusion") == "success":
        lines.append("✅ 最新一次 workflow 运行成功。")
    elif run.get("conclusion") in ("failure", "timed_out", "cancelled", "action_required"):
        lines.append("🚨 最新一次 workflow 运行异常，请点击通知查看日志。")
    else:
        lines.append("ℹ️ workflow 仍在运行或状态未完成。")
    return "\n".join(lines)


def _actions_monitor_title(run, failure_streak=0):
    conclusion = run.get("conclusion") or run.get("status") or "unknown"
    if conclusion == "success":
        return "GitHub Actions: 最新运行成功"
    if conclusion in ("failure", "timed_out", "cancelled", "action_required"):
        if failure_streak > 1:
            return f"GitHub Actions: 连续失败 {failure_streak} 次"
        return "GitHub Actions: 运行失败"
    return f"GitHub Actions: {conclusion}"


def _actions_monitor_level(run, failure_streak=0):
    conclusion = run.get("conclusion") or run.get("status") or "unknown"
    if conclusion == "success":
        return env_text("ACTIONS_MONITOR_LEVEL_SUCCESS", "active")
    if failure_streak >= 2:
        return env_text("ACTIONS_MONITOR_LEVEL_FAILURE_REPEAT", "timeSensitive")
    return env_text("ACTIONS_MONITOR_LEVEL_FAILURE", "active")


def _actions_monitor_sound(run, failure_streak=0):
    conclusion = run.get("conclusion") or run.get("status") or "unknown"
    if conclusion == "success":
        return env_text("ACTIONS_MONITOR_SOUND_SUCCESS", "birdsong")
    if failure_streak >= 3:
        return env_text("ACTIONS_MONITOR_SOUND_FAILURE_REPEAT", "alarm")
    return env_text("ACTIONS_MONITOR_SOUND_FAILURE", "bell")


def _fetch_actions_runs(repo, workflow, token=None):
    mock_file = env_text("ACTIONS_MONITOR_MOCK_FILE")
    if mock_file:
        log(f"🧪 使用 ACTIONS_MONITOR_MOCK_FILE: {mock_file}")
        data = json.loads(open(mock_file, "r", encoding="utf-8").read())
        return data.get("workflow_runs", [])

    url = f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "2026-glados-checkin-actions-monitor",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    params = {
        "per_page": env_int("ACTIONS_MONITOR_FETCH_LIMIT", 10) or 10,
    }
    resp = requests.get(url, headers=headers, params=params, timeout=20)
    if resp.status_code >= 400:
        raise RuntimeError(f"GitHub API HTTP {resp.status_code}: {resp.text[:200]}")
    return resp.json().get("workflow_runs", [])


def _select_actions_run(runs, state):
    ignored_ids = set(str(item) for item in state.get("ignored_run_ids", []))
    current_run_id = os.environ.get("GITHUB_RUN_ID")
    if current_run_id:
        ignored_ids.add(str(current_run_id))

    for run in runs:
        run_id = str(run.get("id") or "")
        if not run_id or run_id in ignored_ids:
            continue
        if _is_actions_monitor_run(run):
            continue
        if run.get("status") != "completed":
            continue
        return run
    return None


def _actions_failure_streak(runs, selected_run, state):
    ignored_ids = set(str(item) for item in state.get("ignored_run_ids", []))
    current_run_id = os.environ.get("GITHUB_RUN_ID")
    if current_run_id:
        ignored_ids.add(str(current_run_id))

    streak = 0
    for run in runs:
        run_id = str(run.get("id") or "")
        if not run_id or run_id in ignored_ids:
            continue
        if _is_actions_monitor_run(run):
            continue
        if run.get("status") != "completed":
            continue
        conclusion = run.get("conclusion") or run.get("status") or "unknown"
        if conclusion in ("failure", "timed_out", "cancelled", "action_required"):
            streak += 1
            continue
        break

    selected_conclusion = selected_run.get("conclusion") or selected_run.get("status") or "unknown"
    if selected_conclusion in ("failure", "timed_out", "cancelled", "action_required"):
        return max(1, streak)
    return 0


def _actions_monitor_already_sent(state, run, conclusion):
    if env_flag("ACTIONS_MONITOR_FORCE", False):
        return False
    return (
        str(state.get("last_notified_run_id")) == str(run.get("id"))
        and state.get("last_notified_conclusion") == conclusion
    )


def _update_actions_monitor_state(state, run, failure_streak):
    conclusion = run.get("conclusion") or run.get("status") or "unknown"
    run_id = str(run.get("id") or "")

    state["last_seen_run_id"] = run_id
    state["last_seen_conclusion"] = conclusion
    state["last_seen_at"] = now_bjt().strftime("%Y-%m-%d %H:%M:%S")
    state["failure_streak"] = failure_streak
    return failure_streak


def send_actions_monitor():
    """Monitor latest GitHub Actions workflow run and send Bark summary."""
    log("🤖 GitHub Actions 监控开始...")
    if not env_flag("ACTIONS_MONITOR_ENABLED", True):
        log("⏭️ ACTIONS_MONITOR_ENABLED=false，跳过")
        return False

    bark_key = os.environ.get("BARK_KEY")
    data = load_data()
    state = _actions_monitor_state(data)
    _remember_current_actions_monitor_run(state)
    repo = _actions_monitor_repo()
    workflow = _actions_monitor_workflow()
    token = _actions_monitor_token()

    log("🔎 Actions 监控参数:")
    log(f"   repo: {repo}")
    log(f"   workflow: {workflow}")
    log(f"   has_token: {bool(token)}")
    log(f"   current_run_id: {os.environ.get('GITHUB_RUN_ID') or 'local'}")

    try:
        runs = _fetch_actions_runs(repo, workflow, token=token)
    except Exception as e:
        log(f"❌ GitHub Actions 查询失败: {e}")
        save_data(data)
        if not bark_key:
            return False
        return bark_event_push(
            bark_key,
            "GitHub Actions 监控失败",
            f"查询 {repo}/{workflow} 最近运行失败。\n\n错误: {e}",
            level=env_text("ACTIONS_MONITOR_LEVEL_ERROR", "timeSensitive"),
            sound=env_text("ACTIONS_MONITOR_SOUND_ERROR", "alarm"),
            group_suffix=env_text("ACTIONS_MONITOR_GROUP_SUFFIX", "Actions"),
            url=_actions_repo_actions_url(repo),
        )

    run = _select_actions_run(runs, state)
    if not run:
        log("⏭️ 未找到可监控的已完成 workflow run")
        save_data(data)
        return False

    conclusion = run.get("conclusion") or run.get("status") or "unknown"
    failure_streak = _actions_failure_streak(runs, run, state)
    _update_actions_monitor_state(state, run, failure_streak)
    log(f"   selected_run_id: {run.get('id')}")
    log(f"   conclusion: {conclusion}")
    log(f"   failure_streak: {failure_streak}")

    if _actions_monitor_already_sent(state, run, conclusion):
        log(f"⏭️ run {run.get('id')} / {conclusion} 已提醒过")
        save_data(data)
        return False

    if not bark_key:
        log("⚠️ 未配置 BARK_KEY，无法发送 Actions 监控提醒；本次仅输出日志")
        save_data(data)
        return False

    title = _actions_monitor_title(run, failure_streak=failure_streak)
    body = _actions_monitor_body(run, failure_streak=failure_streak)
    ok = bark_event_push(
        bark_key,
        title,
        body,
        level=_actions_monitor_level(run, failure_streak=failure_streak),
        sound=_actions_monitor_sound(run, failure_streak=failure_streak),
        group_suffix=env_text("ACTIONS_MONITOR_GROUP_SUFFIX", "Actions"),
        url=bark_url_or_shortcut(
            "ACTIONS_MONITOR_BARK_URL",
            "ACTIONS_MONITOR",
            _actions_run_url(run, repo=repo),
        ),
        body_limit=env_int("ACTIONS_MONITOR_BARK_BODY_LIMIT", 1200) or 1200,
        copy_limit=env_int("ACTIONS_MONITOR_BARK_COPY_LIMIT", 1200) or 1200,
        default_url=_actions_run_url(run, repo=repo),
    )
    if ok:
        state["last_notified_run_id"] = str(run.get("id"))
        state["last_notified_conclusion"] = conclusion
        state["last_notified_at"] = now_bjt().strftime("%Y-%m-%d %H:%M:%S")
        log(f"📣 Actions 监控提醒已发送: run {run.get('id')} / {conclusion}")
    save_data(data)
    return ok


# ================= 上游更新监控（v1.11.0 新增）=================
#
# 本项目是 lankerr/2026-glados-checkin 的 fork，采用"移植补丁"策略同步。
# 该任务定期查询上游 main 分支最新 commit，发现新提交就 Bark 提醒，
# 避免上游修了认证/接口问题而这边长期不知道（本次 #19/#23 就是例子）。

# 默认跟踪的上游仓库；可用 UPSTREAM_MONITOR_REPO 覆盖
DEFAULT_UPSTREAM_REPO = "lankerr/2026-glados-checkin"


def _upstream_monitor_state(data):
    """上游监控状态：只保留 last_seen_sha，体积小、不参与过期清理。"""
    if "upstream_monitor" not in data:
        data["upstream_monitor"] = {}
    return data["upstream_monitor"]


def _upstream_latest_commit(repo, token=None):
    """查询 GitHub API 获取上游分支最新 commit。

    返回 {sha, message, date, url}；接口失败抛异常由调用方处理。
    """
    url = f"https://api.github.com/repos/{repo}/commits?per_page=1"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "2026-glados-checkin-upstream-monitor",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code == 404:
        raise RuntimeError(f"上游仓库不存在或不可访问: {repo}")
    if resp.status_code >= 400:
        # GitHub 错误响应不含敏感内容，可保留状态码；正文截断防止日志膨胀
        raise RuntimeError(f"GitHub API HTTP {resp.status_code}")
    commits = resp.json()
    if not commits:
        raise RuntimeError(f"上游仓库无提交记录: {repo}")
    c = commits[0]
    commit_info = c.get("commit", {})
    return {
        "sha": str(c.get("sha", "")),
        "message": str(commit_info.get("message", "")).splitlines()[0][:120],
        "date": _format_github_time(commit_info.get("committer", {}).get("date")),
        "url": c.get("html_url") or f"https://github.com/{repo}/commits/main",
    }


def send_upstream_monitor():
    """检查上游仓库是否有新提交；有则推送提醒（RUN_MODE=upstream）。

    去重：记住上次提醒过的 sha，同一 commit 不重复推送；
    首次运行只记录基线不打扰（避免一上来就被历史提交刷屏）。
    """
    log("📡 上游更新监控开始...")
    if not env_flag("UPSTREAM_MONITOR_ENABLED", True):
        log("⏭️ UPSTREAM_MONITOR_ENABLED=false，跳过")
        return False

    repo = env_text("UPSTREAM_MONITOR_REPO", DEFAULT_UPSTREAM_REPO)
    # 复用 ACTIONS_MONITOR_TOKEN（同一个 GitHub token 可查两个仓库）
    token = env_text("UPSTREAM_MONITOR_TOKEN") or _actions_monitor_token()

    data = load_data()
    state = _upstream_monitor_state(data)
    last_sha = str(state.get("last_seen_sha", ""))

    try:
        latest = _upstream_latest_commit(repo, token=token)
    except Exception as e:
        log(f"❌ 上游查询失败: {e}")
        save_data(data)
        return False

    log(f"   上游: {repo}")
    log(f"   最新提交: {latest['sha'][:8]} {latest['message']} ({latest['date']})")

    if not latest["sha"]:
        log("⚠️ 未获取到 commit sha，本次不更新状态")
        save_data(data)
        return False

    if not last_sha:
        # 首次运行：记录基线。不提醒历史提交，从下一个新 commit 开始通知
        state["last_seen_sha"] = latest["sha"]
        state["last_seen_at"] = now_bjt().strftime("%Y-%m-%d %H:%M:%S")
        state["baseline_message"] = latest["message"]
        log(f"✅ 已记录基线 commit {latest['sha'][:8]}，后续有新提交才会提醒")
        save_data(data)
        return False

    if latest["sha"] == last_sha:
        log(f"⏭️ 上游无新提交（仍为 {last_sha[:8]}）")
        save_data(data)
        return False

    # 有新提交：先更新状态防止重复提醒，再尝试推送
    state["last_seen_sha"] = latest["sha"]
    state["last_seen_at"] = now_bjt().strftime("%Y-%m-%d %H:%M:%S")
    save_data(data)

    title = f"上游更新: {repo.split('/')[-1]} 有新提交"
    body = (
        f"📦 上游仓库有新提交，可能需要移植修复\n\n"
        f"最新 commit: {latest['sha'][:8]}\n"
        f"信息: {latest['message']}\n"
        f"时间: {latest['date']}\n\n"
        f"操作提示: 按 UPSTREAM_SYNC_RUNBOOK.md 评估并移植；"
        f"若涉及认证/接口修复（参考 #19/#23），优先处理"
    )

    bark_key = os.environ.get("BARK_KEY")
    if not bark_key:
        log("⚠️ 未配置 BARK_KEY，上游更新仅输出日志")
        log(body)
        return False

    ok = bark_event_push(
        bark_key,
        title,
        body,
        level=env_text("UPSTREAM_BARK_LEVEL", "active"),
        sound=env_text("UPSTREAM_BARK_SOUND", "birdsong"),
        group_suffix=env_text("UPSTREAM_GROUP_SUFFIX", "上游"),
        url=bark_url_or_shortcut("UPSTREAM_BARK_URL", "UPSTREAM", latest["url"]),
        default_url=latest["url"],
    )
    if ok:
        log(f"📣 上游更新提醒已发送: {latest['sha'][:8]}")
    return ok


def _exchange_alert_key(email, need):
    digest = hashlib.md5(str(email).encode('utf-8')).hexdigest()[:8]
    return f"{digest}:{need}"


def _ready_exchange_plans(g):
    try:
        points = int(g.points)
    except:
        points = 0
    plans = []
    for plan in getattr(g, "plans_list", []):
        plans.append({
            "need": plan.get("need"),
            "days": plan.get("days"),
            "points": points,
            "ready": bool(plan.get("ready")),
        })
    return plans


def send_exchange_alerts(data, account_events):
    """积分达到兑换档位时发送独立 Bark 提醒，每天每档只提醒一次。"""
    if not env_flag("EXCHANGE_ALERT_ENABLED", True):
        return
    bark_key = os.environ.get("BARK_KEY")
    if not bark_key:
        return
    if "exchange_alerts" not in data:
        data["exchange_alerts"] = {}

    sent = 0
    for item in account_events:
        email = item.get("email", "?")
        for plan in item.get("plans", []):
            key = _exchange_alert_key(email, plan.get("need"))
            if not plan.get("ready"):
                data["exchange_alerts"].pop(key, None)
                continue
            if data["exchange_alerts"].get(key):
                continue
            title = f"GLaDOS 可兑换 {plan.get('days')} 天"
            body = (
                f"{mask_email(email)} 积分已达到 {plan.get('need')} 分。\n"
                f"当前积分: {plan.get('points')} 分\n"
                f"可兑换: {plan.get('days')} 天会员\n\n"
                f"点击打开 GLaDOS 积分页面处理。"
            )
            ok = bark_event_push(
                bark_key,
                title,
                body,
                level=env_text("EXCHANGE_BARK_LEVEL", "timeSensitive"),
                sound=env_text("EXCHANGE_BARK_SOUND", "bell"),
                group_suffix="兑换",
                url=bark_url_or_shortcut(
                    "EXCHANGE_BARK_URL",
                    "EXCHANGE",
                    "https://glados.cloud/console/checkin",
                ),
            )
            if ok:
                data["exchange_alerts"][key] = now_bjt().strftime('%Y-%m-%d %H:%M:%S')
                sent += 1

    if sent:
        log(f"🎁 已发送 {sent} 条兑换提醒")

def send_important_day_reminders():
    """Send standalone Bark reminders for important countdown milestones."""
    log("🎯 智能重要日提醒开始...")
    bark_key = os.environ.get("BARK_KEY")
    data = load_data()
    milestones = _important_day_milestones()
    force = env_flag("IMPORTANT_DAY_FORCE", False)
    events = _parse_countdown_events()
    groups = _all_countdown_groups(events)

    log("🔎 重要日提醒参数:")
    log(f"   当前北京时间: {now_bjt().strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"   COUNTDOWN_EVENTS 数量: {len(events)}")
    log(f"   IMPORTANT_DAY_REMINDER_DAYS: {','.join(str(day) for day in sorted(milestones, reverse=True))}")
    log(f"   IMPORTANT_DAY_FORCE: {force}")
    log(f"   合并后事件组数: {len(groups)}")

    if not groups:
        log("⏭️ 没有配置可提醒的重要日")
        return False

    candidates = []
    for group in groups:
        line = _format_countdown_group(group)
        due = group["diff"] in milestones and group["diff"] >= 0
        alerted = _important_day_already_alerted(data, group)
        log(f"   {'✅' if due else '⏭️'} diff={group['diff']} alerted={alerted} | {line}")
        if group["diff"] < 0:
            continue
        if not force and group["diff"] not in milestones:
            continue
        if alerted and not force:
            continue
        candidates.append(group)

    if not candidates:
        log("⏭️ 今天没有命中提醒节点，或已经提醒过")
        return False

    if not bark_key:
        log("⚠️ 未配置 BARK_KEY，无法发送重要日提醒；本次仅输出核对日志")
        return False

    title = env_text("IMPORTANT_DAY_TITLE") or _important_day_title(candidates)
    body = _build_important_day_message(candidates)
    min_diff = min(group["diff"] for group in candidates)
    ok = bark_event_push(
        bark_key,
        title,
        body,
        level=_important_day_level(min_diff),
        sound=_important_day_sound(min_diff),
        group_suffix=env_text("IMPORTANT_DAY_GROUP_SUFFIX", "重要日"),
        url=bark_url_or_shortcut("IMPORTANT_DAY_BARK_URL", "IMPORTANT_DAY"),
        body_limit=env_int("IMPORTANT_DAY_BARK_BODY_LIMIT", 1200) or 1200,
        copy_limit=env_int("IMPORTANT_DAY_BARK_COPY_LIMIT", 1200) or 1200,
        default_url="",
    )
    if ok:
        for group in candidates:
            _mark_important_day_alerted(data, group)
        save_data(data)
        log(f"📣 已发送 {len(candidates)} 组重要日提醒")
    return ok


def send_alert(title, content):
    """发送过期/异常告警（仅推送到钉钉和Server酱）"""
    sc_key = os.environ.get("SEND_KEY")
    ding_token = os.environ.get("DINGTALK_TOKEN")
    if sc_key:
        serverchan(sc_key, title, content)
    if ding_token:
        dingtalk(ding_token, title, content)

def format_dingtalk_message(g, msg, checkin_ok, data, streak, weather_text=None):
    """格式化推送消息（纯文本，美观排版）"""
    # 计算断粮日期
    try:
        days = int(g.left_days)
        expire_date = (now_bjt() + timedelta(days=days)).strftime('%Y-%m-%d')
    except:
        days = '?'
        expire_date = '?'

    # 状态判断
    if isinstance(days, int):
        if days > 30:
            day_status = "✅ 储备充足"
        elif days > 7:
            day_status = "⚠️ 即将到期"
        else:
            day_status = "🔴 紧急续期"
    else:
        day_status = "❓ 未知"

    # 签到结果
    checkin_icon = "✅" if checkin_ok else "❌"

    # 本次签到获得积分
    earned_text = ""
    if g.earned_points is not None and g.earned_points > 0:
        earned_text = f"🎁 本次获得: +{g.earned_points} 积分"

    # 构建进度条
    progress_lines = []
    for p in g.plans_list:
        if p['ready']:
            bar = progress_bar(p['need'], p['need'])
            label = f"✅ 可兑换 {p['days']}天"
            progress_lines.append(f"{bar} [{label}]")
        else:
            bar = progress_bar(int(g.points) if g.points != '?' else 0, p['need'])
            label = f"积攒中 还差{p['diff']}分"
            progress_lines.append(f"{bar} {p['days']}天 [{label}]")

    progress_text = "\n".join(progress_lines) if progress_lines else "暂无兑换计划"

    # 积分趋势
    trend = format_trend(data, g.email)

    # 连续签到
    streak_text = format_streak(streak)

    # 签到价值 + 人民币换算
    try:
        pts = int(g.points)
    except:
        pts = 0
    value_text = calc_value(pts)
    rmb_text = calc_rmb_value(pts)

    # 历史最高积分
    max_pts = get_max_points(data, g.email)
    max_pts_text = f"🏅 历史最高: {max_pts} 积分" if max_pts else ""

    # 智能推荐
    recommendation = get_recommendation(data, g.email, pts, g.plans_list)

    # 积分预测
    prediction = get_points_prediction(data, g.email, pts, g.plans_list)

    # 会员续期预警
    renewal_alert = format_renewal_alert(days) if isinstance(days, int) else ""

    # 本月签到统计
    monthly_stats = format_monthly_stats(data, g.email)

    # 签到热力图
    heatmap = format_heatmap(data, g.email)

    # 积分变化明细
    history_detail = format_points_history_detail(g)

    # 每日签到运势
    fortune = get_daily_fortune()

    # 成就系统
    try:
        streak_count = streak.get("count", 0)
    except:
        streak_count = 0
    new_achievements = check_achievements(data, g.email, pts, streak_count, checkin_ok)
    achievements_text = format_achievements(data, g.email)
    new_achievements_text = format_new_achievements(new_achievements)

    # 签到等级系统
    level_text = get_level(data, g.email)

    # ASCII Art 庆祝
    celebration = get_ascii_celebration(checkin_ok, g.earned_points)

    # 农历日期
    lunar = get_lunar_info()

    # 每日英语名言
    quote_en = get_daily_quote_en()

    # 签到周年纪念
    anniversary = get_anniversary(data, g.email)

    # 假期倒计时
    holiday = get_holiday_countdown()

    # 天气穿衣建议
    clothing = get_clothing_advice(weather_text) if weather_text else ""

    # 健康提示
    health_tip = get_health_tip(weather_text)

    # 签到时间分布
    time_dist = format_time_distribution(data, g.email)

    # 签到率趋势
    rate_trend = format_checkin_rate_trend(data, g.email)

    # 月度目标
    monthly_goal = format_monthly_goal(data, g.email)

    # 签到小游戏
    mini_game = get_mini_game()

    # 签到日记
    mood_note = get_mood_note()

    # 新增内容
    sweet_nothing = get_sweet_nothing()
    rainbow_fart = get_rainbow_fart()
    horoscope = get_zodiac_horoscope()
    daily_joke = get_daily_joke()
    riddle = get_riddle()
    idiom = get_daily_idiom()
    food = get_food_suggestion()
    morning = get_morning_greeting()
    countdown = get_countdown()
    life_index = get_life_index(weather_text)

    # 世界问候语
    world_greeting = get_world_greeting()

    # 下次签到时间
    next_checkin = get_next_checkin()

    # 时间
    now = now_bjt().strftime('%H:%M:%S')

    # 组装消息
    lines = [
        f"{get_greeting()}，这是您的资产简报",
        "",
        f"👤 账号: {mask_email(g.email)}",
        "",
        f"{world_greeting}",
        f"{fortune}",
        f"{mini_game}",
    ]

    # 签到成功庆祝
    if celebration:
        lines.append("")
        lines.append(celebration)

    lines.append("")
    lines.append("━━━━━━ 📊 核心资产报告 ━━━━━━")
    lines.append("")
    lines.append(f"💰 当前积分: {g.points} ({g.points_change})")
    lines.append(f"⏳ 可用天数: {days} 天  {day_status}")
    lines.append(f"📅 到期日期: {expire_date}")

    # 本次签到积分
    if earned_text:
        lines.append(earned_text)

    lines.append(f"{checkin_icon} 签到结果: {msg}")
    lines.append(f"{streak_text}")
    lines.append(f"{value_text}")

    if rmb_text:
        lines.append(rmb_text)

    if max_pts_text:
        lines.append(max_pts_text)

    # 签到等级
    lines.append(f"{level_text}")

    # 成就展示
    if achievements_text:
        lines.append(achievements_text)

    # 新成就解锁通知
    if new_achievements_text:
        lines.append(new_achievements_text)

    # 签到时间分布
    if time_dist:
        lines.append(f"{time_dist}")

    # 签到周年纪念
    if anniversary:
        lines.append("")
        lines.append(anniversary)

    # 续期预警（高优先级，放在核心报告内）
    if renewal_alert:
        lines.append("")
        lines.append(renewal_alert)

    lines.append("")
    lines.append("━━━━━━ 🎁 资产增值路径 ━━━━━━")
    lines.append("")
    lines.append(progress_text)

    if recommendation:
        lines.append("")
        lines.append(recommendation)

    if prediction:
        lines.append("")
        lines.append(prediction)

    # 本月签到统计
    lines.append("")
    lines.append(f"{monthly_stats}")

    # 签到热力图
    lines.append("")
    lines.append(heatmap)

    # 签到率趋势
    if rate_trend:
        lines.append("")
        lines.append(rate_trend)

    # 月度目标
    lines.append("")
    lines.append(monthly_goal)

    # 积分变化明细
    if history_detail:
        lines.append("")
        lines.append(history_detail)

    lines.append("")
    lines.append(f"{trend}")

    # 生活资讯
    life_parts = []
    if lunar:
        life_parts.append(lunar)
    if holiday:
        life_parts.append(holiday)
    if clothing:
        life_parts.append(clothing)
    if health_tip:
        life_parts.append(health_tip)
    if life_index:
        life_parts.append(life_index)
    if countdown:
        life_parts.append(countdown)
    if mood_note:
        life_parts.append(mood_note)
    if life_parts:
        lines.append("")
        lines.append("━━━━━━ 🌈 生活提醒 ━━━━━━")
        lines.append("")
        lines.extend(life_parts)

    # 趣味内容
    fun_parts = []
    if horoscope:
        fun_parts.append(horoscope)
    fun_parts.append(sweet_nothing)
    fun_parts.append(rainbow_fart)
    fun_parts.append(daily_joke)
    fun_parts.append(riddle)
    fun_parts.append(idiom)
    fun_parts.append(food)
    if fun_parts:
        lines.append("")
        lines.append("━━━━━━ 🎭 今日彩蛋 ━━━━━━")
        lines.append("")
        lines.extend(fun_parts)

    lines.append("")
    lines.append(f"{next_checkin}")
    lines.append(f"🕒 更新于: {now}")

    # 周报/月报
    if is_weekly_report_day():
        lines.append("")
        lines.append(format_weekly_report(data, g.email, pts))
    if is_monthly_report_day():
        lines.append("")
        lines.append(format_monthly_report(data, g.email, pts))

    return "\n".join(lines)


def format_points_history_detail(g):
    """格式化积分变化明细（最近5条）"""
    history = getattr(g, 'points_history_detail', [])
    if not history:
        return ""

    lines = ["━━━━━━ 📝 积分变化明细 ━━━━━━"]
    for record in history[:5]:
        change = record.get('change', 0)
        reason = record.get('reason', record.get('type', ''))
        time_str = record.get('time', record.get('date', ''))

        # 格式化变化量
        try:
            change_val = int(float(str(change)))
            change_str = f"+{change_val}" if change_val > 0 else str(change_val)
        except:
            change_str = str(change)

        # 格式化时间
        if 'T' in str(time_str):
            try:
                dt = datetime.fromisoformat(str(time_str).replace('Z', '+00:00'))
                time_str = dt.strftime('%m-%d %H:%M')
            except:
                pass

        # 简化原因
        if not reason:
            reason = "签到"
        reason = str(reason)[:20]

        lines.append(f"  {change_str:>5} | {reason} | {time_str}")

    return "\n".join(lines)

def format_summary(accounts):
    """格式化多账号汇总表"""
    if len(accounts) <= 1:
        return ""
    lines = [
        "",
        "━━━━━━ 📋 账号总览 ━━━━━━",
        "",
    ]
    for acc in accounts:
        icon = "✅" if acc['ok'] else "❌"
        lines.append(f"{icon} {mask_email(acc['email'])} | 积分:{acc['points']} | 天数:{acc['days']}")
    return "\n".join(lines)

def diagnose_accounts(cookies):
    """只读诊断（同步自上游 #23）：仅查询登录状态，不签到、不兑换、不推送。

    触发方式：RUN_MODE=diagnose 或 CHECKIN_DIAGNOSTIC_ONLY=true。
    """
    if not cookies:
        log('❌ 未配置 GLADOS_COOKIE，无法诊断')
        return 1
    success_cnt = 0
    log('🔎 只读诊断：仅查询登录状态，不签到、不兑换、不推送')
    if not log_user_agent_configuration():
        return 1
    for i, cookie in enumerate(cookies, 1):
        client = GLaDOS(cookie)
        result = client.req('GET', '/api/user/status')
        authenticated = (
            isinstance(result, dict)
            and result.get('code') == 0
            and isinstance(result.get('data'), dict)
            and bool(result['data'])
        )
        # 绝不打印响应体：可能包含邮箱等账号隐私数据。
        if authenticated:
            success_cnt += 1
            log(f'✅ 账号 {i}: 登录状态查询成功')
        elif is_non_retryable_checkin_result(result):
            log(f'❌ 账号 {i}: 会话认证被拒绝；{summarize_checkin_failure(result)}')
        elif is_missing_api_response(result):
            log(f'❌ 账号 {i}: 登录状态查询失败；{summarize_checkin_failure(result)}')
        else:
            log(f'❌ 账号 {i}: 登录状态查询失败，请检查 API 返回分类和会话配置')
    log('只读查询通过不代表签到设备校验通过；实际签到仍需匹配浏览器 User-Agent')
    return 0 if success_cnt == len(cookies) else 1


def send_notify_only():
    """只读提醒模式（方案B）：不签到，仅查询积分/天数。今日未签到时推送提醒（附签到直达链接）。

    触发方式：RUN_MODE=notify_only。
    背景：2026-11 起 GLaDOS 用 Cloudflare Turnstile 挡纯 API 自动签到，
    自动签到已不可用。本模式只做机器擅长的部分（查状态 + 提醒人手动签），
    绝不发签到请求，避免刷风控与浪费 Actions 时长。
    """
    log("🔍 只读提醒：仅查询积分/天数，不签到、不兑换")
    cookies = get_cookies()
    if not cookies:
        send_alert("⚠️ GLaDOS 配置异常", "未配置 GLADOS_COOKIE，请检查 GitHub Secrets。")
        return 1
    if not log_user_agent_configuration():
        return 1

    data = load_data()
    today = now_bjt().strftime("%Y-%m-%d")
    accounts = []            # 多账号汇总
    results = []             # 推送纯文本
    all_ok = True
    any_need_manual = False  # 任一账号今日未签到 -> 提醒手动签

    def _bj_date_of(rec):
        """把流水记录解析成北京日期（YYYY-MM-DD）；解析失败返回 None。

        官方 points 接口的 time 是毫秒级 epoch 时间戳（数字），也可能是 ISO 字符串，
        必须正确换算成北京时间再比较，否则移到日期字段为空/异常会误判。
        """
        ts = rec.get("time", rec.get("date", ""))
        # 毫秒 epoch 时间戳
        if isinstance(ts, (int, float)) and not isinstance(ts, bool) and math.isfinite(ts):
            try:
                return datetime.fromtimestamp(ts / 1000, BJT).strftime("%Y-%m-%d")
            except Exception:
                return None
        # ISO 字符串（可能带 Z/时区）
        if isinstance(ts, str) and "T" in ts:
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                return dt.astimezone(BJT).strftime("%Y-%m-%d")
            except Exception:
                pass
        # 纯日期字符串 YYYY-MM-DD
        if isinstance(ts, str):
            s = ts.strip()
            if len(s) == 10 and s[4] == "-" and s[7] == "-":
                return s
        return None

    def _has_sign_in_today(g):
        """查 GLaDOS 服务端积分流水：今天有没有"签到入账"（正积分变动）。

        完全对齐上游：只看官方流水中的正变动记录。business 若命中签到标签更稳，
        但考虑到本地未标准化字段，退而求其次按"今天有正 change 且 change 含小数
        或整数均可"判定；只要今天出现过入账就不算"未签到"。
        """
        try:
            today_bj = now_bjt().strftime("%Y-%m-%d")
            history = getattr(g, "points_history_detail", None) or []
            # get_points 只取了 res['history']，可能还有 res['list'] 备选
            if not history:
                history = getattr(g, "points_history_from_list", None) or []
            for rec in history:
                if not isinstance(rec, dict):
                    continue
                d = _bj_date_of(rec)
                if d != today_bj:
                    continue
                try:
                    change = float(str(rec.get("change", 0)))
                except Exception:
                    change = 0.0
                if math.isfinite(change) and change > 0:
                    return True
        except Exception:
            return False
        return False

    for i, cookie in enumerate(cookies, 1):
        g = GLaDOS(cookie)
        email = ""
        points = "0"
        days = "?"
        ok_read = True
        # 只读查询，不发签到请求
        try:
            if g.get_status():
                email = g.email
                days = g.left_days
            else:
                ok_read = False
                log(f"⚠️ 账号 {i}: 获取状态失败")
            g.get_points()
            points = g.points
        except Exception as e:
            ok_read = False
            log(f"⚠️ 账号 {i}: 查询异常 {type(e).__name__}")

        # 判定今日是否已在官网真实签到（依据服务端积分流水）
        signed_today = _has_sign_in_today(g)

        if not ok_read:
            all_ok = False
            accounts.append({'email': email or f'账号{i}', 'points': points, 'days': days, 'ok': False})
            results.append(f"❌ {mask_email(email) if email else '账号'+str(i)} | 状态读取失败，请检查 Cookie / 网络")
            any_need_manual = any_need_manual or True
            continue

        if not signed_today:
            any_need_manual = True

        icon = "✅" if signed_today else "🟠"
        accounts.append({'email': email, 'points': points, 'days': days, 'ok': signed_today})
        if signed_today:
            results.append(f"{icon} {mask_email(email)} | 今日已签到 ✓ | 积分:{points} | 天数:{days}")
        else:
            results.append(f"{icon} {mask_email(email)} | 今日未签到 | 积分:{points} | 天数:{days}")

    # 汇总
    summary = format_summary(accounts)
    text_content = "\n".join(results)
    if summary:
        text_content += summary

    need_manual = any_need_manual
    # 直达链接（要人手动过 Turnstile 签到）
    sign_url = "https://glados.cloud/console/checkin"
    if need_manual:
        text_content += (
            "\n\n━━━━━━ 📌 请手动签到 ━━━━━━\n"
            "自动签到已被 Cloudflare 人机验证拦截，请点击下方链接在官网完成签到：\n"
            f"{sign_url}\n"
            "（网页签到时会要求做人机验证，人手一过即可入账）"
        )
    else:
        text_content += (
            "\n\n━━━━━━ 📌 今日状态 ━━━━━━\n"
            "今日已签到，无需操作。"
        )

    # 多渠道推送
    title = f"GLaDOS 签到提醒: {'已签' if not need_manual else '待签到'} {len(accounts) and '·' or ''}"
    sent = 0
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    sc_key = os.environ.get("SEND_KEY")
    ding_token = os.environ.get("DINGTALK_TOKEN")
    pp_token = os.environ.get("PUSHPLUS_TOKEN")
    bark_key = os.environ.get("BARK_KEY")

    if tg_token and tg_chat_id:
        if telegram_push(tg_token, tg_chat_id, title, text_content):
            sent += 1
    if sc_key:
        if serverchan(sc_key, title, text_content):
            sent += 1
    if ding_token:
        if dingtalk(ding_token, title, text_content):
            sent += 1
    if pp_token:
        if pushplus_push(pp_token, title, text_content):
            sent += 1
    if bark_key:
        # Bark 用事件推送，默认 url 即签到页；也支持快捷指令
        if bark_event_push(
            bark_key,
            title,
            text_content,
            level=env_text("NOTIFY_ONLY_BARK_LEVEL", "timeSensitive"),
            sound=env_text("NOTIFY_ONLY_BARK_SOUND", "bell"),
            group_suffix="签到提醒",
            url=bark_url_or_shortcut(
                "NOTIFY_ONLY_BARK_URL",
                "NOTIFY",
                "https://glados.cloud/console/checkin",
            ),
            copy_text=None,
        ):
            sent += 1

    if sent:
        log(f"📱 推送状态: 成功 {sent} 个渠道")
    else:
        log("⚠️ 未配置任何推送渠道，本次仅完成只读查询")
    return 0 if all_ok and need_manual is not None else 1


def main():
    log("🚀 2026 GLaDOS Checkin Starting...")
    cookies = get_cookies()
    if not cookies:
        send_alert("⚠️ GLaDOS 配置异常", "未配置 GLADOS_COOKIE，请检查 GitHub Secrets。")
        sys.exit(1)

    if not log_user_agent_configuration():
        send_alert("⚙️ User-Agent 配置错误", "GLADOS_USER_AGENT 含有非法内容，请重新粘贴浏览器 UA（单行、无引号）")
        sys.exit(1)

    # 只读诊断模式：验证 Cookie 能否读取账号状态，不执行任何写操作（上游 #23）
    if env_flag("CHECKIN_DIAGNOSTIC_ONLY", False):
        sys.exit(diagnose_accounts(cookies))

    # 自动兑换（上游 #11）：本地默认关闭，显式配置 EXCHANGE_PLAN 才启用
    exchange_plan = get_exchange_plan()
    if exchange_plan:
        plan = EXCHANGE_PLANS[exchange_plan]
        log(f"🎁 自动兑换已启用: {plan['points']}分 → {plan['days']}天 (EXCHANGE_PLAN={exchange_plan})")
    else:
        log("⏭️ 自动兑换未启用（可兑换时仅提醒）")

    # 加载历史数据
    data = load_data()

    # 预获取天气（所有账号共用）
    weather_text = get_weather()

    results = []           # 美观纯文本格式（所有渠道统一）
    accounts = []          # 多账号汇总
    success_cnt = 0
    expired_cookies = []
    exchange_events = []
    # 失败原因速查（v1.11.0）：账号编号 -> 一行修复指引，附在过期告警末尾
    repair_hints = {}

    # 进程内重试参数（上游 #28）：默认 3 次、间隔 60s；认证类失败不会重试
    checkin_attempts = parse_int(os.environ.get("CHECKIN_MAX_ATTEMPTS")) or 3
    retry_delay = parse_int(os.environ.get("CHECKIN_RETRY_DELAY_SECONDS"))
    if retry_delay is None:
        retry_delay = 60

    for i, cookie in enumerate(cookies, 1):
        g = GLaDOS(cookie)

        # 1. Checkin（challenge 协议 + 瞬时失败重试，上游 #28/#33）
        res, is_success = checkin_with_retry(g, checkin_attempts, retry_delay)

        # 检测 Cookie 是否过期/无效/设备不匹配（判定逻辑同步上游 #19/#23/#28）
        auth_rejected = False
        if is_non_retryable_checkin_result(res):
            # 认证被拒：用安全摘要替代原始 message，不回显服务端响应内容
            auth_rejected = True
            msg = summarize_checkin_failure(res)
            log(f"❌ 用户 {i}: Cookie 已失效 - {msg}")
            expired_cookies.append(i)
            # 失败原因速查（v1.11.0）：按错误类型给出下一步操作，附在告警末尾
            repair_hints[i] = failure_repair_hint(res)
        elif is_missing_api_response(res):
            # 网络/服务端瞬时异常（含 challenge 未取到/过期）：不武断标记 Cookie 过期，
            # 已按重试兜底；速查指引会提示检查网络与稍后重跑
            msg = summarize_checkin_failure(res)
            log(f"❌ 用户 {i}: 签到未完成 - {msg}")
            repair_hints[i] = failure_repair_hint(res)
        else:
            msg = res.get('message', 'Success' if is_success else 'Failure')

        # 2. Get Info (Refresh data)
        # 上游 #23 修复：认证被明确拒绝后，禁止对该账号继续任何后续请求
        # （status/points 等），避免拿坏 Cookie 反复冲击服务端。
        # 上游 #28 修复：请求层面失败（没拿到 API 响应）时同样不再读取和兑换。
        if not auth_rejected and not is_missing_api_response(res):
            status_ok = g.get_status()
            if not status_ok:
                log(f"⚠️ 用户 {i}: 获取状态失败，Cookie 可能已过期")
                if i not in expired_cookies:
                    expired_cookies.append(i)
                    # 签到响应正常但状态查询失败：大概率是会话临期或网络抖动，
                    # 给出"先诊断再更新 Cookie"的排查路径
                    repair_hints[i] = (
                        "🩺 签到后状态查询失败：先跑一次 mode=diagnose 验证会话；"
                        "诊断也失败则重新登录并更新 GLADOS_COOKIE，注意 UA 匹配"
                    )

            g.get_points()

            # 2.5 自动兑换（上游 #11）：签到后立即执行，刚拿到的积分计入阈值
            if exchange_plan:
                g.exchange_result = auto_exchange(g, exchange_plan)

        # 3. Log
        checkin_ok = is_success
        log(f"用户: {mask_email(g.email)} | 积分: {g.points} | 天数: {g.left_days} | 结果: {msg}")  # 邮箱脱敏（对齐 b1c8c0a 公开日志不出现完整邮箱的约定）

        if checkin_ok:
            success_cnt += 1
            record_checkin_date(data, g.email)  # 记录签到日期

        # 4. 记录数据（积分趋势 + 连续签到）
        try:
            pts = int(g.points)
        except:
            pts = 0
        record_points(data, g.email, pts)
        record_checkin_run(data, g.email, checkin_ok, msg, g.points, g.left_days)
        streak = update_streak(data, g.email, checkin_ok)
        ready_plans = _ready_exchange_plans(g)
        if ready_plans:
            exchange_events.append({
                'email': g.email,
                'plans': ready_plans,
            })

        # 5. 统一纯文本格式（传入天气用于穿衣建议）
        results.append(format_dingtalk_message(g, msg, checkin_ok, data, streak, weather_text))

        # 6. 多账号汇总数据
        accounts.append({
            'email': g.email,
            'points': g.points,
            'days': g.left_days,
            'ok': checkin_ok
        })

        # 7. 导出签到日志（CSV）
        export_checkin_log(data, g.email)

    # 保存历史数据（先清理再保存）
    cleanup_old_data(data, keep_days=10)
    send_exchange_alerts(data, exchange_events)
    save_data(data)
    log(f"📁 历史数据已保存")

    # 多账号汇总
    summary = format_summary(accounts)

    # Cookie 过期告警
    if expired_cookies:
        alert_content = (
            f"检测到 {len(expired_cookies)} 个账号的 Cookie 已过期或无效！\n\n"
            f"过期账号编号: {', '.join(str(i) for i in expired_cookies)}\n\n"
            f"请尽快处理：\n"
            f"1. 打开 https://glados.cloud 登录\n"
            f"2. 用 Cookie-Editor 复制新的 Cookie\n"
            f"3. 去 GitHub Secrets 更新 GLADOS_COOKIE"
        )
        # 失败原因速查（v1.11.0）：按每个账号的具体错误类型附上针对性修复指引，
        # 避免用户分不清该换 Cookie 还是该配 User-Agent
        if repair_hints:
            hint_lines = "\n".join(
                f"账号 {idx}: {repair_hints[idx]}"
                for idx in expired_cookies
                if idx in repair_hints
            )
            if hint_lines:
                alert_content += f"\n\n🔍 本次失败原因与修复指引：\n{hint_lines}"
        log(f"⚠️ 检测到 {len(expired_cookies)} 个 Cookie 过期，发送告警...")
        send_alert("⚠️ GLaDOS Cookie 已过期", alert_content)

    # Push
    push_level = (os.environ.get("PUSH_LEVEL") or "all").lower()

    if push_level == "fail_only" and success_cnt == len(cookies):
        log("⏭️ 根据 PUSH_LEVEL=fail_only 设置，所有账号签到成功，跳过推送")
        return

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    sc_key = os.environ.get("SEND_KEY")
    ding_token = os.environ.get("DINGTALK_TOKEN")
    pp_token = os.environ.get("PUSHPLUS_TOKEN")
    bark_key = os.environ.get("BARK_KEY")

    if (tg_token and tg_chat_id) or sc_key or ding_token or pp_token or bark_key:
        title = f"GLaDOS签到: 成功{success_cnt}/{len(cookies)}"

        # 拼接所有内容
        text_content = "\n\n".join(results)
        if summary:
            text_content += summary

        # 生活资讯尾部
        footer_parts = []
        morning = get_morning_greeting()
        if morning:
            footer_parts.append(morning)
        if weather_text:
            footer_parts.append(weather_text)
        quote = get_quote()
        if quote:
            footer_parts.append(quote)
        quote_en = get_daily_quote_en()
        if quote_en:
            footer_parts.append(quote_en)
        sun_info = get_sun_info()
        if sun_info:
            footer_parts.append(sun_info)
        news = get_daily_news()
        if news:
            footer_parts.append(news)
        crypto = get_crypto_forex()
        if crypto:
            footer_parts.append(crypto)
        movie = get_movie_recommendation()
        if movie:
            footer_parts.append(movie)
        history_today = get_today_in_history()
        if history_today:
            footer_parts.append(history_today)
        server_info = get_server_status()
        if server_info:
            footer_parts.append(server_info)
        if footer_parts:
            text_content += "\n\n━━━━━━ 🌤 生活资讯 ━━━━━━\n\n" + "\n".join(footer_parts)

        # 推送并记录状态
        push_status = []
        if pp_token:
            ok = pushplus_push(pp_token, title, text_content)
            push_status.append(("PushPlus", ok))
        if sc_key:
            ok = serverchan(sc_key, title, text_content)
            push_status.append(("Server酱", ok))
        if tg_token and tg_chat_id:
            ok = telegram_push(tg_token, tg_chat_id, title, text_content)
            push_status.append(("Telegram", ok))
        if ding_token:
            ok = dingtalk(ding_token, title, text_content)
            push_status.append(("钉钉", ok))
        if bark_key:
            ok = bark_push(
                bark_key,
                title,
                text_content,
                accounts=accounts,
                success_cnt=success_cnt,
                total_cnt=len(cookies),
                expired_cookies=expired_cookies,
            )
            push_status.append(("Bark", ok))

        # 推送状态汇总
        if push_status:
            status_parts = [f"{'✅' if ok else '❌'} {name}" for name, ok in push_status]
            log(f"📱 推送状态: {' | '.join(status_parts)}")

if __name__ == '__main__':
    from glados_checkin.cli import run

    run()
