import {
  Activity,
  AlertCircle,
  Bell,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  Clock,
  Info,
  RefreshCw,
  Ticket,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { notificationsApi } from "@/api/notificationsApi";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type {
  ActivityLogResponse,
  NotificationCategory,
  NotificationEntityType,
  NotificationResponse,
} from "@/types/notification";
import { cn } from "@/utils/cn";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

type CenterTab = "notifications" | "activity";
const PAGE_SIZE = 20;
const POLL_INTERVAL_MS = 30_000;

function categoryVariant(category: NotificationCategory): BadgeVariant {
  switch (category) {
    case "ticket":
      return "accent";
    case "incident":
      return "warning";
    default:
      return "neutral";
  }
}

export function ActivityCenterPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState<CenterTab>("notifications");

  // Notifications state
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [notifCategory, setNotifCategory] = useState<NotificationCategory | "">("");
  const [notifPage, setNotifPage] = useState(0);
  const [notifications, setNotifications] = useState<NotificationResponse[]>([]);
  const [notifTotal, setNotifTotal] = useState<number | null>(null);
  const [notifLoading, setNotifLoading] = useState(true);
  const [notifError, setNotifError] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);

  // Activity log state
  const [activityCategory, setActivityCategory] = useState<NotificationCategory | "">("");
  const [activityEntity, setActivityEntity] = useState<NotificationEntityType | "">("");
  const [activityPage, setActivityPage] = useState(0);
  const [activity, setActivity] = useState<ActivityLogResponse[]>([]);
  const [activityTotal, setActivityTotal] = useState<number | null>(null);
  const [activityLoading, setActivityLoading] = useState(true);
  const [activityError, setActivityError] = useState<string | null>(null);

  const fetchNotifications = useCallback(async () => {
    setNotifLoading(true);
    setNotifError(null);
    try {
      const [listRes, count] = await Promise.all([
        notificationsApi.list({
          skip: notifPage * PAGE_SIZE,
          limit: PAGE_SIZE,
          unread_only: unreadOnly || undefined,
          category: notifCategory || undefined,
        }),
        notificationsApi.unreadCount(),
      ]);
      setNotifications(listRes.items);
      setNotifTotal(listRes.total);
      setUnreadCount(count);
    } catch (error) {
      const normalized = error as ApiError;
      setNotifError(normalized.message || "Unable to load notifications.");
    } finally {
      setNotifLoading(false);
    }
  }, [notifPage, unreadOnly, notifCategory]);

  const fetchActivity = useCallback(async () => {
    setActivityLoading(true);
    setActivityError(null);
    try {
      const res = await notificationsApi.listActivity({
        skip: activityPage * PAGE_SIZE,
        limit: PAGE_SIZE,
        category: activityCategory || undefined,
        entity_type: activityEntity || undefined,
      });
      setActivity(res.items);
      setActivityTotal(res.total);
    } catch (error) {
      const normalized = error as ApiError;
      setActivityError(normalized.message || "Unable to load activity history.");
    } finally {
      setActivityLoading(false);
    }
  }, [activityPage, activityCategory, activityEntity]);

  useEffect(() => {
    void fetchNotifications();
  }, [fetchNotifications]);

  useEffect(() => {
    void fetchActivity();
  }, [fetchActivity]);

  // Reliable polling refresh every 30s while visible.
  useEffect(() => {
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void fetchNotifications();
        void fetchActivity();
      }
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(intervalId);
  }, [fetchNotifications, fetchActivity]);

  async function handleMarkRead(notification: NotificationResponse) {
    if (!notification.is_read) {
      try {
        await notificationsApi.markRead(notification.id);
        setNotifications((prev) =>
          prev.map((row) =>
            row.id === notification.id ? { ...row, is_read: true } : row,
          ),
        );
        setUnreadCount((prev) => Math.max(0, prev - 1));
      } catch (error) {
        const normalized = error as ApiError;
        showToast({
          variant: "error",
          title: "Update failed",
          description: normalized.message || "Could not mark notification as read.",
        });
      }
    }
  }

  async function handleOpenNotification(notification: NotificationResponse) {
    await handleMarkRead(notification);
    if (notification.entity_type === "ticket") navigate("/tickets");
    if (notification.entity_type === "incident") navigate("/incidents");
  }

  async function handleMarkAllRead() {
    setMarkingAll(true);
    try {
      const updated = await notificationsApi.markAllRead();
      setNotifications((prev) => prev.map((row) => ({ ...row, is_read: true })));
      setUnreadCount(0);
      showToast({
        variant: "success",
        title: "Marked all as read",
        description: `${updated} notification${updated === 1 ? "" : "s"} updated.`,
      });
    } catch (error) {
      const normalized = error as ApiError;
      showToast({
        variant: "error",
        title: "Action failed",
        description: normalized.message || "Unable to mark notifications as read.",
      });
    } finally {
      setMarkingAll(false);
    }
  }

  const notifHasNext =
    notifTotal !== null
      ? (notifPage + 1) * PAGE_SIZE < notifTotal
      : notifications.length === PAGE_SIZE;
  const activityHasNext =
    activityTotal !== null
      ? (activityPage + 1) * PAGE_SIZE < activityTotal
      : activity.length === PAGE_SIZE;

  const isCustomer = user?.role === "customer";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
              Notifications &amp; Activity Center
            </h2>
            {unreadCount > 0 && (
              <Badge variant="danger" dot>
                {unreadCount} unread
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Personal alerts are separate from the immutable workspace activity log.
            Auto-refreshes every 30s via polling (no WebSocket stream configured).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              void fetchNotifications();
              void fetchActivity();
            }}
            disabled={notifLoading || activityLoading}
            leftIcon={
              <RefreshCw
                className={
                  notifLoading || activityLoading
                    ? "h-3.5 w-3.5 animate-spin"
                    : "h-3.5 w-3.5"
                }
              />
            }
          >
            Refresh
          </Button>
          {unreadCount > 0 && (
            <Button
              size="sm"
              isLoading={markingAll}
              onClick={() => void handleMarkAllRead()}
              leftIcon={<CheckCheck className="h-3.5 w-3.5" />}
            >
              Mark all read
            </Button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Activity center views"
        className="flex flex-wrap gap-1 rounded-xl border border-line bg-surface p-1 shadow-xs"
      >
        {(
          [
            { id: "notifications", label: `My Notifications (${unreadCount} unread)`, icon: Bell },
            { id: "activity", label: "Activity History", icon: Activity },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(tab.id)}
              className={
                active
                  ? "inline-flex cursor-pointer items-center gap-2 rounded-lg bg-accent px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors"
                  : "inline-flex cursor-pointer items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
              }
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab: Notifications */}
      {activeTab === "notifications" && (
        <Card className="overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-canvas/50 p-4">
            <div className="flex flex-wrap items-center gap-3">
              <select
                aria-label="Filter notifications by category"
                value={notifCategory}
                onChange={(event) => {
                  setNotifCategory(event.target.value as NotificationCategory | "");
                  setNotifPage(0);
                }}
                className="h-9 rounded-lg border border-line bg-surface px-3 text-xs text-ink focus:border-accent focus:outline-none"
              >
                <option value="">All categories</option>
                <option value="ticket">Tickets</option>
                <option value="incident">Incidents</option>
                <option value="system">System</option>
              </select>

              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-ink-secondary">
                <input
                  type="checkbox"
                  checked={unreadOnly}
                  onChange={(event) => {
                    setUnreadOnly(event.target.checked);
                    setNotifPage(0);
                  }}
                  className="accent-accent"
                />
                Unread only
              </label>
            </div>

            {notifTotal !== null && (
              <span className="font-mono text-[11px] text-ink-muted">
                {notifTotal} total
              </span>
            )}
          </div>

          {notifError ? (
            <div className="p-8 text-center" role="alert">
              <AlertCircle className="mx-auto h-5 w-5 text-danger" aria-hidden="true" />
              <p className="mt-2 text-sm font-semibold text-ink">
                Failed to load notifications
              </p>
              <p className="mt-1 text-xs text-ink-muted">{notifError}</p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => void fetchNotifications()}
              >
                Try again
              </Button>
            </div>
          ) : notifLoading ? (
            <div className="divide-y divide-line p-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="space-y-1.5 py-3">
                  <Skeleton className="h-4 w-56" />
                  <Skeleton className="h-3 w-80 max-w-full" />
                </div>
              ))}
            </div>
          ) : notifications.length === 0 ? (
            <div className="p-8">
              <EmptyState
                icon={<Bell className="h-5 w-5" aria-hidden="true" />}
                title={unreadOnly ? "No unread notifications" : "No notifications yet"}
                description="You will be notified here when tickets or incidents relevant to you are updated."
              />
            </div>
          ) : (
            <ul className="divide-y divide-line">
              {notifications.map((item) => (
                <li
                  key={item.id}
                  className={cn(
                    "flex flex-col justify-between gap-3 px-5 py-4 transition-colors sm:flex-row sm:items-center",
                    !item.is_read && "bg-accent-soft/30",
                  )}
                >
                  <button
                    type="button"
                    onClick={() => void handleOpenNotification(item)}
                    className="flex min-w-0 flex-1 cursor-pointer items-start gap-3 text-left"
                  >
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface ring-1 ring-inset ring-line">
                      {item.category === "ticket" ? (
                        <Ticket className="h-4 w-4 text-accent" aria-hidden="true" />
                      ) : item.category === "incident" ? (
                        <Activity className="h-4 w-4 text-amber-600" aria-hidden="true" />
                      ) : (
                        <Bell className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={cn(
                            "text-sm",
                            item.is_read
                              ? "font-medium text-ink-secondary"
                              : "font-semibold text-ink",
                          )}
                        >
                          {item.title}
                        </span>
                        {!item.is_read && (
                          <Badge variant="accent" dot>
                            Unread
                          </Badge>
                        )}
                        <Badge variant={categoryVariant(item.category)}>
                          {formatLabel(item.category)}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs text-ink-muted">{item.message}</p>
                      <p className="mt-1 flex items-center gap-1.5 text-[11px] text-ink-subtle">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {formatRelativeTime(item.created_at)}
                      </p>
                    </div>
                  </button>

                  {!item.is_read && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleMarkRead(item)}
                      className="shrink-0"
                    >
                      Mark read
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}

          {!notifError && (notifications.length > 0 || notifPage > 0) && (
            <div className="flex items-center justify-between border-t border-line bg-canvas/40 px-5 py-3 text-xs text-ink-muted">
              <span>Page {notifPage + 1}</span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={notifPage === 0 || notifLoading}
                  onClick={() => setNotifPage((p) => Math.max(0, p - 1))}
                  leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!notifHasNext || notifLoading}
                  onClick={() => setNotifPage((p) => p + 1)}
                  rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </Card>
      )}

      {/* Tab: Activity History */}
      {activeTab === "activity" && (
        <div className="space-y-4">
          <div className="flex items-start gap-2 rounded-xl border border-line bg-surface px-4 py-3 text-xs text-ink-secondary">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
            <span>
              {isCustomer
                ? "Showing recorded activity for your own tickets only. No fabricated historical activity is added for pre-existing records."
                : "Immutable log of recorded ticket, incident, and system events. Historical records created before migration 0007 are not backfilled."}
            </span>
          </div>

          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-canvas/50 p-4">
              <div className="flex flex-wrap items-center gap-3">
                <select
                  aria-label="Filter activity by category"
                  value={activityCategory}
                  onChange={(event) => {
                    setActivityCategory(
                      event.target.value as NotificationCategory | "",
                    );
                    setActivityPage(0);
                  }}
                  className="h-9 rounded-lg border border-line bg-surface px-3 text-xs text-ink focus:border-accent focus:outline-none"
                >
                  <option value="">All categories</option>
                  <option value="ticket">Tickets</option>
                  {!isCustomer && <option value="incident">Incidents</option>}
                  <option value="system">System</option>
                </select>

                <select
                  aria-label="Filter activity by entity type"
                  value={activityEntity}
                  onChange={(event) => {
                    setActivityEntity(
                      event.target.value as NotificationEntityType | "",
                    );
                    setActivityPage(0);
                  }}
                  className="h-9 rounded-lg border border-line bg-surface px-3 text-xs text-ink focus:border-accent focus:outline-none"
                >
                  <option value="">All entities</option>
                  <option value="ticket">Ticket</option>
                  {!isCustomer && <option value="incident">Incident</option>}
                </select>
              </div>

              {activityTotal !== null && (
                <span className="font-mono text-[11px] text-ink-muted">
                  {activityTotal} events
                </span>
              )}
            </div>

            {activityError ? (
              <div className="p-8 text-center" role="alert">
                <AlertCircle className="mx-auto h-5 w-5 text-danger" aria-hidden="true" />
                <p className="mt-2 text-sm font-semibold text-ink">
                  Failed to load activity history
                </p>
                <p className="mt-1 text-xs text-ink-muted">{activityError}</p>
                <Button
                  variant="secondary"
                  size="sm"
                  className="mt-3"
                  onClick={() => void fetchActivity()}
                >
                  Try again
                </Button>
              </div>
            ) : activityLoading ? (
              <div className="divide-y divide-line p-4">
                {Array.from({ length: 4 }).map((_, i) => (
                  <div key={i} className="space-y-1.5 py-3">
                    <Skeleton className="h-4 w-64" />
                    <Skeleton className="h-3 w-40" />
                  </div>
                ))}
              </div>
            ) : activity.length === 0 ? (
              <div className="p-8">
                <EmptyState
                  icon={<Activity className="h-5 w-5" aria-hidden="true" />}
                  title="No activity recorded yet"
                  description="New ticket and incident actions will appear here automatically."
                />
              </div>
            ) : (
              <ul className="divide-y divide-line">
                {activity.map((event) => (
                  <li
                    key={event.id}
                    className="flex flex-col justify-between gap-2 px-5 py-3.5 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={categoryVariant(event.category)}>
                          {formatLabel(event.category)}
                        </Badge>
                        <span className="text-xs font-semibold text-ink">
                          {event.summary}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-ink-muted">
                        Actor:{" "}
                        {event.actor_id !== null
                          ? `User #${event.actor_id}`
                          : "System"}
                        {event.actor_role ? ` (${formatLabel(event.actor_role)})` : ""}
                        {" · "}
                        {formatRelativeTime(event.created_at)}
                      </p>
                    </div>

                    {event.entity_type && event.entity_id !== null && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          navigate(
                            event.entity_type === "ticket"
                              ? "/tickets"
                              : "/incidents",
                          )
                        }
                        className="shrink-0 text-accent"
                      >
                        View {formatLabel(event.entity_type)} #{event.entity_id}
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}

            {!activityError && (activity.length > 0 || activityPage > 0) && (
              <div className="flex items-center justify-between border-t border-line bg-canvas/40 px-5 py-3 text-xs text-ink-muted">
                <span>Page {activityPage + 1}</span>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={activityPage === 0 || activityLoading}
                    onClick={() => setActivityPage((p) => Math.max(0, p - 1))}
                    leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={!activityHasNext || activityLoading}
                    onClick={() => setActivityPage((p) => p + 1)}
                    rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
