"""Command-line entrypoints for check-in and Bark automation tasks."""

import os

from glados_checkin.utils import log


def run():
    """Run the configured mode."""
    run_mode = (
        os.environ.get("RUN_MODE")
        or os.environ.get("GLADOS_RUN_MODE")
        or "checkin"
    ).strip().lower().replace("-", "_")
    log(f"🚦 RUN_MODE={run_mode}")

    if run_mode in ("checkin", "glados", "glados_checkin"):
        from .app import main

        main()
    elif run_mode in ("diagnose", "diagnose_only", "auth_check"):
        # 只读诊断（上游 #23）：验证 Cookie 能否读取账号状态，
        # 不签到、不兑换、不推送；全部账号通过则退出码 0。
        import sys as _sys
        from .app import diagnose_accounts, get_cookies

        _sys.exit(diagnose_accounts(get_cookies()))
    elif run_mode in ("notify_only", "notify", "remind", "reminder_only"):
        # 只读提醒（方案B）：不签到，仅查询积分/天数并推送提醒
        # （附官网签到直达链接）。Turnstile 时期自动签到不可用，
        # 机器只做"查状态 + 提醒人手动签"，不发签到请求。
        import sys as _sys
        from .app import send_notify_only

        _sys.exit(send_notify_only())
    elif run_mode in ("heartbeat", "check_heartbeat"):
        from .app import send_heartbeat_check

        send_heartbeat_check()
    elif run_mode in ("morning", "morning_report", "daily_report", "bark_morning"):
        from .morning import send_morning_report

        send_morning_report()
    elif run_mode in ("reminder", "important_day", "important_days", "day_reminder"):
        from .app import send_important_day_reminders

        send_important_day_reminders()
    elif run_mode in ("actions_monitor", "action_monitor", "github_actions", "actions"):
        from .app import send_actions_monitor

        send_actions_monitor()
    elif run_mode in ("upstream", "upstream_monitor"):
        # 上游更新监控（v1.11.0）：lankerr 仓库有新提交时 Bark 提醒；
        # 建议每天跑一次（cron-job.org 独立任务）
        from .app import send_upstream_monitor

        send_upstream_monitor()
    elif run_mode in ("notify_test", "push_test", "test_push"):
        # 推送渠道自检（v1.11.0）：给所有已配置渠道各发一条测试消息，
        # 不需要 GLADOS_COOKIE；全部通过退出码 0，有失败则 1
        import sys as _sys
        from .notify_test import run_notify_test

        _sys.exit(run_notify_test())
    elif run_mode in ("habit", "habit_reminder", "bark_habit"):
        from .habit import send_habit_reminder

        send_habit_reminder()
    else:
        raise SystemExit(f"Unknown RUN_MODE: {run_mode}")
