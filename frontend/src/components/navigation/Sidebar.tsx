import {
  Activity,
  Bell,
  BookOpen,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  ShieldCheck,
  Sparkles,
  Ticket,
  Users,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";

import { BrandMark } from "@/components/ui/BrandMark";
import { Tooltip } from "@/components/ui/Tooltip";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/utils/cn";

export interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  badge?: string;
  adminOnly?: boolean;
}

export const NAV_SECTIONS: { heading: string; items: NavItem[] }[] = [
  {
    heading: "Workspace",
    items: [
      { label: "Overview", to: "/", icon: LayoutDashboard },
      { label: "Tickets", to: "/tickets", icon: Ticket },
      { label: "Incidents", to: "/incidents", icon: Activity },
      { label: "Activity", to: "/activity", icon: Bell },
    ],
  },
  {
    heading: "AI & Knowledge",
    items: [
      { label: "Intelligence", to: "/intelligence", icon: Sparkles },
      { label: "Knowledge Base", to: "/knowledge-base", icon: BookOpen },
    ],
  },
  {
    heading: "System",
    items: [
      { label: "Users", to: "/users", icon: Users, adminOnly: true },
      { label: "Settings", to: "/settings", icon: Settings },
    ],
  },
];

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const expanded = !collapsed || mobileOpen;

  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/65 backdrop-blur-[2px] lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Primary navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-sidebar-border bg-sidebar text-slate-300 transition-[width,transform] duration-200 ease-out lg:sticky lg:top-0 lg:h-screen",
          collapsed ? "lg:w-[68px]" : "lg:w-[248px]",
          mobileOpen ? "w-[248px] translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}
      >
        {/* Brand header */}
        <div className="flex h-14 items-center justify-between border-b border-sidebar-border px-4">
          <NavLink
            to="/"
            onClick={onCloseMobile}
            className={cn(
              "flex min-w-0 items-center focus-visible:outline-indigo-400",
              !expanded && "mx-auto",
            )}
          >
            <BrandMark inverted showWordmark={expanded} />
          </NavLink>

          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="cursor-pointer rounded-md p-1.5 text-slate-400 transition-colors hover:bg-sidebar-hover hover:text-white lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation groups */}
        <nav className="flex-1 space-y-6 overflow-y-auto px-2.5 py-5">
          {NAV_SECTIONS.map((section) => (
            <div key={section.heading}>
              {expanded && (
                <p className="mb-1.5 px-2.5 text-[10px] font-semibold tracking-[0.1em] text-slate-500 uppercase">
                  {section.heading}
                </p>
              )}
              <ul className="space-y-0.5">
                {section.items
                  .filter((item) => !item.adminOnly || isAdmin)
                  .map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.to}>
                      <Tooltip
                        label={item.badge ? `${item.label} (Planned)` : item.label}
                        disabled={expanded}
                      >
                        <NavLink
                          to={item.to}
                          end={item.to === "/"}
                          onClick={onCloseMobile}
                          className={({ isActive }) =>
                            cn(
                              "group relative flex w-full items-center gap-2.5 rounded-lg px-2.5 py-[7px] text-[13px] font-medium transition-colors duration-150",
                              !expanded && "justify-center px-2",
                              isActive
                                ? "bg-sidebar-elevated text-white shadow-[inset_0_0_0_1px_rgba(255,255,255,0.08)]"
                                : "text-slate-400 hover:bg-sidebar-hover/80 hover:text-slate-100",
                            )
                          }
                        >
                          {({ isActive }) => (
                            <>
                              {isActive && (
                                <span
                                  aria-hidden="true"
                                  className="absolute top-1.5 bottom-1.5 left-0 w-[2.5px] rounded-r-full bg-indigo-400"
                                />
                              )}
                              <Icon
                                className={cn(
                                  "h-4 w-4 shrink-0 transition-colors",
                                  isActive
                                    ? "text-indigo-400"
                                    : "text-slate-500 group-hover:text-slate-300",
                                )}
                                aria-hidden="true"
                              />
                              {expanded && (
                                <>
                                  <span className="truncate">{item.label}</span>
                                  {item.badge && (
                                    <span className="ml-auto text-[10px] font-medium text-slate-500 transition-colors group-hover:text-slate-400">
                                      {item.badge}
                                    </span>
                                  )}
                                </>
                              )}
                            </>
                          )}
                        </NavLink>
                      </Tooltip>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        {/* Footer security badge + collapse control */}
        <div className="border-t border-sidebar-border p-2.5">
          {expanded && (
            <div className="mb-2 flex items-center gap-2 rounded-lg bg-white/[0.03] px-2.5 py-2 text-[11px] text-slate-400 ring-1 ring-white/[0.06]">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-teal-400" aria-hidden="true" />
              <span className="truncate">RBAC &amp; JWT protected</span>
            </div>
          )}
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "hidden w-full cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-400 transition-colors hover:bg-sidebar-hover hover:text-white lg:flex",
              !expanded && "justify-center px-2",
            )}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                <span>Collapse sidebar</span>
              </>
            )}
          </button>
        </div>
      </aside>
    </>
  );
}
