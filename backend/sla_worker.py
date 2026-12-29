"""Production background worker for 5-stage SLA monitoring and escalation.

Runs independently of the Gunicorn web service so multi-worker/restarted web
processes never execute duplicate SLA checks. Connects only to DATABASE_URL
and does not require access to the web service's Persistent Disk.
"""

import logging
import os
import signal
import sys
import threading

from app import create_app
from app.extensions import db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] civicfix-sla-worker: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("civicfix.sla_worker")

_stop_event = threading.Event()


def _handle_signal(signum, _frame):
    logger.info("Received signal %s; stopping SLA worker gracefully...", signum)
    _stop_event.set()


def main() -> int:
    # Ensure the embedded daemon thread is always disabled inside the dedicated worker
    os.environ["SLA_SCHEDULER_ENABLED"] = "0"

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    env_name = os.getenv("FLASK_ENV", "production")
    app = create_app(env_name)
    interval = max(15, int(os.getenv("SLA_CHECK_INTERVAL_SECONDS", "60")))

    logger.info("Starting CivicFix AI SLA background worker (env=%s, interval=%ss)", env_name, interval)

    while not _stop_event.is_set():
        try:
            with app.app_context():
                from app.services.sla_service import run_sla_monitoring_cycle

                summary = run_sla_monitoring_cycle()
                logger.info(
                    "SLA cycle completed: active=%s overdue=%s newly_escalated=%s stage2=%s stage3=%s stage4=%s stage5=%s",
                    summary.get("checked_active_count"),
                    summary.get("checked_overdue_count"),
                    summary.get("newly_escalated_count"),
                    len(summary.get("stage2_ack_reminders", [])),
                    len(summary.get("stage3_ack_escalations", [])),
                    len(summary.get("stage4_approaching_warnings", [])),
                    len(summary.get("stage5_breach_escalations", [])),
                )
        except Exception as exc:
            logger.exception("SLA monitoring cycle failed: %s", exc)
            try:
                with app.app_context():
                    db.session.rollback()
            except Exception:
                pass
        _stop_event.wait(interval)

    logger.info("CivicFix AI SLA background worker exited cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
