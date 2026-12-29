import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Bell, CheckCheck, Clock } from 'lucide-react';
import { platformService } from '../../services/platformService';
import { formatDateTime, formatRelativeTime } from '../../utils/formatters';

const LEVEL_STYLES = {
  critical: 'border-l-4 border-l-red-600 bg-red-50/40',
  high: 'border-l-4 border-l-orange-500 bg-orange-50/40',
  warning: 'border-l-4 border-l-amber-500 bg-amber-50/40',
  info: 'border-l-4 border-l-civic-teal bg-teal-50/30',
};

export function NotificationBell() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unread, setUnread] = useState(0);
  const ref = useRef(null);

  const load = useCallback(async () => {
    try {
      const data = await platformService.getNotifications();
      setNotifications(data.notifications || []);
      setUnread(data.unread_count || 0);
    } catch {
      // silent background polling error
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 30000);
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleOpenItem = async (notif) => {
    if (!notif.is_read) {
      try {
        await platformService.markNotificationRead(notif.id);
        setNotifications((prev) =>
          prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n))
        );
        setUnread((c) => Math.max(0, c - 1));
      } catch {
        // ignore
      }
    }
    setOpen(false);
    if (notif.tracking_code) {
      navigate(`/complaints/${notif.tracking_code}`);
    }
  };

  const handleReadAll = async () => {
    try {
      await platformService.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnread(0);
    } catch {
      // ignore
    }
  };

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) load();
        }}
        aria-label="Open notifications"
        className="relative p-2 rounded-xl text-slate-600 hover:bg-slate-100 transition-colors"
      >
        <Bell className="w-5 h-5" />
        {unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-[420px] bg-white rounded-2xl border border-civic-border shadow-elevated z-50 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
            <span className="font-heading font-semibold text-sm text-navy">
              Notifications {unread > 0 ? `(${unread} unread)` : ''}
            </span>
            {unread > 0 && (
              <button
                type="button"
                onClick={handleReadAll}
                className="inline-flex items-center gap-1 text-xs font-semibold text-civic-teal hover:underline"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-96 overflow-y-auto divide-y divide-slate-100">
            {notifications.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500">
                No notifications yet.
              </div>
            ) : (
              notifications.map((n) => {
                const levelStyle = n.is_read
                  ? 'bg-white'
                  : LEVEL_STYLES[n.alert_level] || LEVEL_STYLES.info;
                const isUrgent = n.alert_level === 'critical' || n.alert_level === 'high';
                return (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => handleOpenItem(n)}
                    className={`w-full text-left px-4 py-3 hover:bg-slate-50 transition-colors ${levelStyle}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-xs text-navy leading-snug inline-flex items-center gap-1.5">
                        {isUrgent && <AlertTriangle className="w-3.5 h-3.5 text-red-600 shrink-0" />}
                        {n.title}
                      </span>
                      {!n.is_read && (
                        <span className="w-2 h-2 rounded-full bg-civic-teal shrink-0 mt-1" />
                      )}
                    </div>
                    {n.tracking_code && (
                      <div className="text-[10px] font-mono text-civic-teal font-semibold mt-0.5">
                        #{n.tracking_code}{n.complaint_title ? ` · ${n.complaint_title}` : ''}
                      </div>
                    )}
                    <p className="text-xs text-slate-600 mt-1 line-clamp-2">{n.message}</p>
                    {n.action_required && !n.is_read && (
                      <div className="text-[10px] font-semibold text-amber-800 mt-1">
                        Action: {n.action_required}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-[10px] text-slate-400 mt-1.5">
                      <span>{formatRelativeTime(n.created_at)}</span>
                      {n.deadline_at && (
                        <span className="inline-flex items-center gap-0.5 text-slate-500">
                          <Clock className="w-3 h-3" /> Due {formatDateTime(n.deadline_at)}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
