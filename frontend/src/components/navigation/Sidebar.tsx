import {
  Activity,
  BookOpen,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Sparkles,
  Ticket,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";

import { BrandMark } from "@/components/ui/BrandMark";
import { Tooltip } from "@/components/ui/Tooltip";
import { cn } from "@/utils/cn";

export interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  badge?: string;
}

export const NAV_SECTIONS: { heading: string; items: NavItem[] }[] = [
  {
    heading: "Workspace",
    items: [
      { label: "Overview", to: "/", icon: LayoutDashboard },
      { label: "Tickets", to: "/tickets", icon: Ticket, badge: "Soon" },
      { label: "Incidents", to: "/incidents", icon: Activity, badge: "Soon" },
    ],
  },
  {
    heading: "AI & Knowledge",
    items: [
      { label: "Intelligence", to: "/intelligence", icon: Sparkles, badge: "Soon" },
      { label: "Knowledge Base", to: "/knowledge-base", icon: BookOpen, badge: "Soon" },
    ],
  },
  {
    heading: "System",
    items: [{ label: "Settings", to: "/settings", icon: Settings, badge: "Soon" }],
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
  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/60 backdrop-blur-[2px] lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Primary navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-sidebar-border bg-sidebar text-slate-300 transition-all duration-200 lg:sticky lg:top-0 lg:h-screen",
          collapsed ? "lg:w-[74px]" : "lg:w-64",
          mobileOpen ? "w-64 translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}
      >
        {/* Brand header */}
        <div className="flex h-16 items-center justify-between border-b border-sidebar-border/80 px-4">
          <NavLink
            to="/"
            onClick={onCloseMobile}
            className="flex min-w-0 items-center focus-visible:outline-indigo-400"
          >
            <BrandMark inverted showWordmark={!collapsed || mobileOpen} />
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
        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
          {NAV_SECTIONS.map((section) => (
            <div key={section.heading}>
              {(!collapsed || mobileOpen) && (
                <p className="mb-2 px-2.5 text-[10px] font-semibold tracking-[0.12em] text-slate-500 uppercase">
                  {section.heading}
                </p>
              )}
              <ul className="space-y-1">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  const showLabel = !collapsed || mobileOpen;
                  return (
                    <li key={item.to}>
                      <Tooltip
                        label={item.badge ? `${item.label} (Preview)` : item.label}
                        disabled={!collapsed || mobileOpen}
                      >
                        <NavLink
                          to={item.to}
                          end={item.to === "/"}
                          onClick={onCloseMobile}
                          className={({ isActive }) =>
                            cn(
                              "group relative flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-all duration-150",
                              collapsed && !mobileOpen && "justify-center px-2",
                              isActive
                                ? "bg-sidebar-elevated text-white ring-1 ring-white/10"
                                : "text-slate-400 hover:bg-sidebar-hover hover:text-slate-100",
                            )
                          }
                        >
                          {({ isActive }) => (
                            <>
                              {isActive && (
                                <span
                                  aria-hidden="true"
                                  className="absolute top-2 bottom-2 left-0 w-0.5 rounded-r bg-indigo-400"
                                />
                              )}
                              <Icon
                                className={cn(
                                  "h-4 w-4 shrink-0 transition-colors",
                                  isActive
                                    ? "text-indigo-400"
                                    : "text-slate-500 group-hover:text-slate-200",
                                )}
                                aria-hidden="true"
                              />
                              {showLabel && (
                                <>
                                  <span className="truncate">{item.label}</span>
                                  {item.badge && (
                                    <span className="ml-auto rounded-full bg-white/6 px-2 py-0.5 text-[10px] font-medium text-slate-400 ring-1 ring-white/10">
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

        {/* Collapse control */}
        <div className="hidden border-t border-sidebar-border/80 p-3 lg:block">
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-400 transition-colors hover:bg-sidebar-hover hover:text-white",
              collapsed && "justify-center px-2",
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
