"""Lightweight background SLA monitoring scheduler (no external broker required).

Runs periodically inside the Flask process as a daemon thread so reminders and
5-stage escalations execute automatically even when no browser or user is open.
For multi-worker production setups, disable the in-process thread with
SLA_SCHEDULER_ENABLED=0 and schedule `flask run-sla-check` via cron / Task Scheduler.
"""

import logging
import os
import threading
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

_scheduler_lock = threading.Lock()
_scheduler_thread: threading.Thread | None = None
_stop_event = threading.Event()

_state = {
    "enabled": False,
    "running": False,
    "interval_seconds": 60,
    "run_count": 0,
    "last_run_at": None,
    "last_summary": None,
    "last_error": None,
}


def get_scheduler_status() -> dict:
    """Return thread-safe snapshot of the background SLA scheduler health."""
    return dict(_state)


def start_sla_scheduler(app) -> bool:
    """Start the background SLA daemon thread once per server process."""
    global _scheduler_thread

    if app.config.get("TESTING"):
        _state["enabled"] = False
        _state["running"] = False
        return False

    if not app.config.get("SLA_SCHEDULER_ENABLED", True):
        _state["enabled"] = False
        _state["running"] = False
        return False

    # Avoid double-start under Werkzeug's debug auto-reloader parent process
    if app.config.get("DEBUG") and os.environ.get("WERKZEUG_RUN_MAIN") not in (None, "true"):
        return False

    interval = max(15, int(app.config.get("SLA_CHECK_INTERVAL_SECONDS", 60)))

    with _scheduler_lock:
        if _scheduler_thread is not None and _scheduler_thread.is_alive():
            return False

        _stop_event.clear()
        _state["enabled"] = True
        _state["running"] = True
        _state["interval_seconds"] = interval

        def _loop():
            logger.info("CivicFix AI SLA background scheduler started (interval=%ss)", interval)
            while not _stop_event.is_set():
                try:
                    with app.app_context():
                        from app.services.sla_service import run_sla_monitoring_cycle

                        summary = run_sla_monitoring_cycle()
                        _state["run_count"] += 1
                        _state["last_run_at"] = datetime.now(timezone.utc).isoformat()
                        _state["last_summary"] = summary
                        _state["last_error"] = None
                except Exception as exc:
                    _state["last_error"] = str(exc)
                    logger.exception("SLA monitoring cycle failed: %s", exc)
                _stop_event.wait(interval)
            _state["running"] = False

        _scheduler_thread = threading.Thread(
            target=_loop, name="civicfix-sla-scheduler", daemon=True
        )
        _scheduler_thread.start()
        return True


def stop_sla_scheduler() -> None:
    """Signal the background scheduler thread to stop gracefully."""
    _stop_event.set()
