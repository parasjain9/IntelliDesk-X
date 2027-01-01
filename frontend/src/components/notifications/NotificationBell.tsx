import {
  Activity,
  AlertCircle,
  Bell,
  CheckCheck,
  RefreshCw,
  Ticket,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { notificationsApi } from "@/api/notificationsApi";
import { Dropdown } from "@/components/ui/Dropdown";
import type { ApiError } from "@/types/api";
import type { NotificationResponse } from "@/types/notification";
import { cn } from "@/utils/cn";
import { formatRelativeTime } from "@/utils/formatters";

const POLL_INTERVAL_MS = 30_000;

function targetRoute(notification: NotificationResponse): string | null {
  if (notification.entity_type === "ticket") return "/tickets";
  if (notification.entity_type === "incident") return "/incidents";
  return null;
}

function CategoryIcon({ category }: { category: NotificationResponse["category"] }) {
  if (category === "ticket") {
    return <Ticket className="h-3.5 w-3.5 text-accent" aria-hidden="true" />;
  }
  if (category === "incident") {
    return <Activity className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />;
  }
  return <Bell className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />;
}

export function NotificationBell() {
  const navigate = useNavigate();

  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<NotificationResponse[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);

  const fetchUnreadCount = useCallback(async () => {
    try {
      const count = await notificationsApi.unreadCount();
      setUnreadCount(count);
    } catch {
      // Keep previous badge silently on background polling failure.
    }
  }, []);

  const fetchRecent = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const [listRes, count] = await Promise.all([
        notificationsApi.list({ limit: 8 }),
        notificationsApi.unreadCount(),
      ]);
      setItems(listRes.items);
      setUnreadCount(count);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(normalized.message || "Unable to load notifications.");
    } finally {
      setLoading(false);
    }
  }, []);

  // Poll unread count every 30s while the browser tab is visible.
  useEffect(() => {
    void fetchUnreadCount();

    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void fetchUnreadCount();
      }
    }, POLL_INTERVAL_MS);

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        void fetchUnreadCount();
      }
    };
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [fetchUnreadCount]);

  async function handleItemClick(
    item: NotificationResponse,
    close: () => void,
  ) {
    if (!item.is_read) {
      try {
        await notificationsApi.markRead(item.id);
        setItems((prev) =>
          prev.map((row) =>
            row.id === item.id ? { ...row, is_read: true } : row,
          ),
        );
        setUnreadCount((prev) => Math.max(0, prev - 1));
      } catch {
        // Navigate safely even if mark-read request fails.
      }
    }
    const route = targetRoute(item);
    close();
    if (route) {
      navigate(route);
    } else {
      navigate("/activity");
    }
  }

  async function handleMarkAllRead() {
    setMarkingAll(true);
    setErrorMessage(null);
    try {
      await notificationsApi.markAllRead();
      setItems((prev) => prev.map((row) => ({ ...row, is_read: true })));
      setUnreadCount(0);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to mark notifications as read.",
      );
    } finally {
      setMarkingAll(false);
    }
  }

  const badgeLabel = unreadCount > 99 ? "99+" : String(unreadCount);

  return (
    <Dropdown
      trigger={({ isOpen, toggle }) => (
        <button
          type="button"
          onClick={() => {
            if (!isOpen) void fetchRecent();
            toggle();
          }}
          aria-label={
            unreadCount > 0
              ? `Notifications (${unreadCount} unread)`
              : "Notifications"
          }
          aria-expanded={isOpen}
          className="relative flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-transparent text-ink-secondary transition-colors hover:border-line hover:bg-surface-subtle hover:text-ink"
        >
          <Bell className="h-[15px] w-[15px]" />
          {unreadCount > 0 && (
            <span
              aria-hidden="true"
              className="absolute -top-0.5 -right-0.5 flex min-w-[16px] items-center justify-center rounded-full bg-danger px-1 text-[9.5px] font-bold leading-[16px] text-white shadow-xs"
            >
              {badgeLabel}
            </span>
          )}
        </button>
      )}
      className="w-80 p-0 sm:w-96"
    >
      {({ close }) => (
        <div>
          <div className="flex items-center justify-between border-b border-line px-3.5 py-2.5">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-ink">Notifications</span>
              {unreadCount > 0 && (
                <span className="rounded-full bg-accent-soft px-2 py-0.5 font-mono text-[10px] font-semibold text-accent-strong">
                  {unreadCount} unread
                </span>
              )}
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => void fetchRecent()}
                aria-label="Refresh notifications"
                className="cursor-pointer rounded-md p-1 text-ink-muted hover:bg-surface-subtle hover:text-ink"
              >
                <RefreshCw
                  className={cn("h-3.5 w-3.5", loading && "animate-spin")}
                />
              </button>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={() => void handleMarkAllRead()}
                  disabled={markingAll}
                  className="inline-flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-accent hover:bg-accent-soft disabled:opacity-50"
                >
                  <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Mark all read
                </button>
              )}
            </div>
          </div>

          <div className="max-h-80 overflow-y-auto">
            {errorMessage ? (
              <div className="flex items-start gap-2 px-4 py-5 text-xs text-rose-800" role="alert">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                <span>{errorMessage}</span>
              </div>
            ) : loading && items.length === 0 ? (
              <div className="px-4 py-6 text-center text-xs text-ink-muted">
                Loading notifications...
              </div>
            ) : items.length === 0 ? (
              <div className="px-4 py-6 text-center">
                <div className="mx-auto mb-2 flex h-8 w-8 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
                  <Bell className="h-4 w-4" aria-hidden="true" />
                </div>
                <p className="text-xs font-medium text-ink">All caught up</p>
                <p className="mt-0.5 text-[11px] text-ink-muted">
                  No notifications yet. Events appear as tickets and incidents
                  change.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-line">
                {items.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => void handleItemClick(item, close)}
                      className={cn(
                        "flex w-full cursor-pointer items-start gap-2.5 px-3.5 py-2.5 text-left transition-colors hover:bg-canvas/80",
                        !item.is_read && "bg-accent-soft/35",
                      )}
                    >
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-surface ring-1 ring-inset ring-line">
                        <CategoryIcon category={item.category} />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <p
                            className={cn(
                              "truncate text-xs",
                              item.is_read
                                ? "font-medium text-ink-secondary"
                                : "font-semibold text-ink",
                            )}
                          >
                            {item.title}
                          </p>
                          {!item.is_read && (
                            <span
                              aria-label="Unread"
                              className="h-2 w-2 shrink-0 rounded-full bg-accent"
                            />
                          )}
                        </div>
                        <p className="mt-0.5 line-clamp-2 text-[11px] leading-relaxed text-ink-muted">
                          {item.message}
                        </p>
                        <p className="mt-1 text-[10.5px] text-ink-subtle">
                          {formatRelativeTime(item.created_at)}
                        </p>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="border-t border-line bg-canvas/50 px-3.5 py-2 text-center">
            <button
              type="button"
              onClick={() => {
                close();
                navigate("/activity");
              }}
              className="w-full cursor-pointer rounded-md py-1 text-xs font-medium text-accent transition-colors hover:bg-accent-soft"
            >
              Open Activity Center
            </button>
          </div>
        </div>
      )}
    </Dropdown>
  );
}
