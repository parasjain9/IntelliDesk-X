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
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-line bg-surface/85 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="cursor-pointer rounded-lg border border-line p-2 text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>

        {/* Contextual breadcrumb / page title */}
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-ink-muted">
            <span>IntelliDesk X</span>
            <span className="text-ink-subtle">/</span>
            <span>{meta.section}</span>
          </div>
          <h1 className="truncate text-sm font-semibold tracking-tight text-ink sm:text-[15px]">
            {meta.title}
          </h1>
        </div>
      </div>

      {/* Right actions */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Notifications UI (explicitly labeled as visual preview until API exists) */}
        <Dropdown
          trigger={({ isOpen, toggle }) => (
            <button
              type="button"
              onClick={toggle}
              aria-label="Notifications"
              aria-expanded={isOpen}
              className="relative flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg border border-transparent text-ink-secondary transition-colors hover:border-line hover:bg-surface-subtle hover:text-ink"
            >
              <Bell className="h-4 w-4" />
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
                <p className="text-xs font-medium text-ink">
                  No notification feed connected
                </p>
                <p className="mt-1 text-[11px] leading-relaxed text-ink-muted">
                  Real-time alerts will appear here once a backend notifications
                  endpoint is available.
                </p>
              </div>
            </div>
          )}
        </Dropdown>

        <div className="h-5 w-px bg-line" aria-hidden="true" />

        {/* User profile dropdown */}
        {user && (
          <Dropdown
            trigger={({ isOpen, toggle }) => (
              <button
                type="button"
                onClick={toggle}
                aria-expanded={isOpen}
                aria-label="Open profile menu"
                className="flex cursor-pointer items-center gap-2.5 rounded-lg border border-transparent px-1.5 py-1 transition-colors hover:border-line hover:bg-surface-subtle"
              >
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-cyan-600 text-xs font-semibold text-white">
                  {getInitials(user.full_name)}
                </div>
                <div className="hidden text-left sm:block">
                  <p className="max-w-[140px] truncate text-xs font-semibold text-ink leading-tight">
                    {user.full_name}
                  </p>
                  <p className="text-[11px] text-ink-muted leading-tight">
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
