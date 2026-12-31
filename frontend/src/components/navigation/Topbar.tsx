import {
  Bell,
  ChevronDown,
  LogOut,
  Menu,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/Badge";
import { Dropdown } from "@/components/ui/Dropdown";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import { formatLabel, getInitials } from "@/utils/formatters";

const ROUTE_META: Record<string, { section: string; title: string }> = {
  "/": { section: "Workspace", title: "Overview" },
  "/tickets": { section: "Workspace", title: "Tickets" },
  "/incidents": { section: "Workspace", title: "Incidents" },
  "/intelligence": { section: "AI & Knowledge", title: "Intelligence" },
  "/knowledge-base": { section: "AI & Knowledge", title: "Knowledge Base" },
  "/settings": { section: "System", title: "Settings" },
};

interface TopbarProps {
  onOpenMobileMenu: () => void;
}

export function Topbar({ onOpenMobileMenu }: TopbarProps) {
  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const location = useLocation();
  const navigate = useNavigate();

  const meta = ROUTE_META[location.pathname] ?? {
    section: "Workspace",
    title: "Overview",
  };

  function handleLogout() {
    logout();
    showToast({
      variant: "info",
      title: "Signed out",
      description: "Your session has been cleared.",
    });
    navigate("/login", { replace: true });
  }

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-line bg-surface/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="cursor-pointer rounded-lg border border-line bg-surface p-1.5 text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>

        {/* Linear-style inline breadcrumb */}
        <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-xs">
          <span className="hidden font-medium text-ink-muted sm:inline">
            IntelliDesk X
          </span>
          <span className="hidden text-line-strong sm:inline" aria-hidden="true">
            /
          </span>
          <span className="hidden font-medium text-ink-muted md:inline">
            {meta.section}
          </span>
          <span className="hidden text-line-strong md:inline" aria-hidden="true">
            /
          </span>
          <h1 className="truncate text-[13.5px] font-semibold tracking-[-0.01em] text-ink">
            {meta.title}
          </h1>
        </nav>
      </div>

      {/* Right actions */}
      <div className="flex items-center gap-2">
        {/* Notifications UI (visual preview until backend feed exists) */}
        <Dropdown
          trigger={({ isOpen, toggle }) => (
            <button
              type="button"
              onClick={toggle}
              aria-label="Notifications"
              aria-expanded={isOpen}
              className="relative flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-transparent text-ink-secondary transition-colors hover:border-line hover:bg-surface-subtle hover:text-ink"
            >
              <Bell className="h-[15px] w-[15px]" />
            </button>
          )}
          className="w-72 p-0"
        >
          {() => (
            <div>
              <div className="flex items-center justify-between border-b border-line px-3.5 py-2.5">
                <span className="text-xs font-semibold text-ink">Notifications</span>
                <Badge variant="neutral">Preview</Badge>
              </div>
              <div className="px-4 py-6 text-center">
                <div className="mx-auto mb-2.5 flex h-8 w-8 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
                  <Bell className="h-4 w-4" />
                </div>
                <p className="text-xs font-medium text-ink">
                  No notification feed connected
                </p>
                <p className="mt-1 text-[11px] leading-relaxed text-ink-muted">
                  Alerts will appear here once a backend notifications stream is
                  available.
                </p>
              </div>
            </div>
          )}
        </Dropdown>

        <div className="h-4 w-px bg-line" aria-hidden="true" />

        {/* User profile dropdown */}
        {user && (
          <Dropdown
            trigger={({ isOpen, toggle }) => (
              <button
                type="button"
                onClick={toggle}
                aria-expanded={isOpen}
                aria-label="Open profile menu"
                className="flex cursor-pointer items-center gap-2 rounded-lg border border-transparent px-1.5 py-1 transition-colors hover:border-line hover:bg-surface-subtle"
              >
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-sidebar text-[11px] font-semibold text-white ring-1 ring-inset ring-black/10">
                  {getInitials(user.full_name)}
                </div>
                <div className="hidden text-left sm:block">
                  <p className="max-w-[140px] truncate text-xs font-semibold leading-tight text-ink">
                    {user.full_name}
                  </p>
                  <p className="text-[10.5px] leading-tight text-ink-muted">
                    {formatLabel(user.role)}
                  </p>
                </div>
                <ChevronDown className="hidden h-3.5 w-3.5 text-ink-subtle sm:block" />
              </button>
            )}
            className="w-60"
          >
            {({ close }) => (
              <>
                <div className="border-b border-line px-3 py-2.5">
                  <p className="truncate text-xs font-semibold text-ink">
                    {user.full_name}
                  </p>
                  <p className="truncate text-[11px] text-ink-muted">{user.email}</p>
                  <div className="mt-2 flex items-center gap-1.5">
                    <Badge variant="accent" dot>
                      {formatLabel(user.role)}
                    </Badge>
                    <Badge variant={user.is_active ? "success" : "danger"}>
                      {user.is_active ? "Active" : "Inactive"}
                    </Badge>
                  </div>
                </div>
                <div className="mt-1 space-y-0.5">
                  <button
                    type="button"
                    onClick={() => {
                      close();
                      navigate("/settings");
                    }}
                    className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
                  >
                    <UserIcon className="h-3.5 w-3.5" />
                    Account &amp; settings
                  </button>
                  <div className="flex items-center gap-2.5 px-3 py-1.5 text-[11px] text-ink-muted">
                    <ShieldCheck className="h-3.5 w-3.5 text-success" />
                    JWT Bearer session
                  </div>
                </div>
                <div className="mt-1 border-t border-line pt-1">
                  <button
                    type="button"
                    onClick={() => {
                      close();
                      handleLogout();
                    }}
                    className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-danger transition-colors hover:bg-danger-soft"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign out
                  </button>
                </div>
              </>
            )}
          </Dropdown>
        )}
      </div>
    </header>
  );
}
