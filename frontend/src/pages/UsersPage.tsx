import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Lock,
  RefreshCw,
  Search,
  UserCheck,
  UserX,
  Users,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { usersApi } from "@/api/usersApi";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type { UserResponse, UserRole } from "@/types/auth";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

const PAGE_SIZE = 20;
const ROLE_OPTIONS: { value: UserRole; label: string }[] = [
  { value: "customer", label: "Customer" },
  { value: "agent", label: "Agent" },
  { value: "admin", label: "Admin" },
];

type PendingAction =
  | { kind: "role"; target: UserResponse; nextRole: UserRole }
  | { kind: "status"; target: UserResponse; nextActive: boolean };

function roleBadgeVariant(role: UserRole): BadgeVariant {
  switch (role) {
    case "admin":
      return "accent";
    case "agent":
      return "info";
    default:
      return "neutral";
  }
}

export function UsersPage() {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();

  const isAdmin = currentUser?.role === "admin";

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<UserRole | "">("");
  const [activeFilter, setActiveFilter] = useState<"" | "true" | "false">("");
  const [page, setPage] = useState(0);

  const [users, setUsers] = useState<UserResponse[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [loading, setLoading] = useState(isAdmin);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [applying, setApplying] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(0);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchUsers = useCallback(async () => {
    if (!isAdmin) return;
    setLoading(true);
    setErrorMessage(null);
    try {
      const result = await usersApi.list({
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
        q: debouncedSearch || undefined,
        role: roleFilter || undefined,
        is_active:
          activeFilter === "" ? undefined : activeFilter === "true",
      });
      setUsers(result.items);
      setTotalCount(result.total);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(normalized.message || "Unable to load users.");
    } finally {
      setLoading(false);
    }
  }, [isAdmin, page, debouncedSearch, roleFilter, activeFilter]);

  useEffect(() => {
    if (!isAdmin) return;
    void fetchUsers();
  }, [isAdmin, fetchUsers]);

  if (!isAdmin) {
    return (
      <Card className="mx-auto max-w-xl">
        <CardContent className="p-8 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-surface-subtle text-ink-muted ring-1 ring-inset ring-line">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-ink">
            Administrator Access Required
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-ink-muted">
            User management, role assignments, and account activation controls are
            restricted to administrators.
          </p>
        </CardContent>
      </Card>
    );
  }

  const hasFilters = Boolean(debouncedSearch || roleFilter || activeFilter);

  function handleClearFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setRoleFilter("");
    setActiveFilter("");
    setPage(0);
  }

  async function confirmPendingAction() {
    if (!pendingAction) return;
    setApplying(true);
    try {
      let updated: UserResponse;
      if (pendingAction.kind === "role") {
        updated = await usersApi.updateRole(
          pendingAction.target.id,
          pendingAction.nextRole,
        );
        showToast({
          variant: "success",
          title: "Role updated",
          description: `${updated.full_name} is now assigned the ${formatLabel(updated.role)} role.`,
        });
      } else {
        updated = await usersApi.updateStatus(
          pendingAction.target.id,
          pendingAction.nextActive,
        );
        showToast({
          variant: "success",
          title: updated.is_active ? "Account activated" : "Account deactivated",
          description: `${updated.full_name} has been ${updated.is_active ? "reactivated" : "deactivated and signed out"}.`,
        });
      }
      setUsers((prev) =>
        prev.map((row) => (row.id === updated.id ? updated : row)),
      );
      setPendingAction(null);
    } catch (error) {
      const normalized = error as ApiError;
      showToast({
        variant: "error",
        title: "Action failed",
        description: normalized.message || "Unable to update user account.",
      });
      setPendingAction(null);
    } finally {
      setApplying(false);
    }
  }

  const hasNext =
    totalCount !== null
      ? (page + 1) * PAGE_SIZE < totalCount
      : users.length === PAGE_SIZE;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
              User Management
            </h2>
            {totalCount !== null && (
              <Badge variant="neutral" className="font-mono">
                {totalCount} {hasFilters ? "matched" : "total"}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Manage RBAC roles and account access. Changing a role or deactivating an
            account revokes active JWT sessions immediately.
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={() => void fetchUsers()}
          disabled={loading}
          leftIcon={
            <RefreshCw className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
          }
        >
          Refresh
        </Button>
      </div>

      <Card className="overflow-hidden">
        {/* Toolbar */}
        <div className="border-b border-line bg-canvas/50 p-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="relative md:col-span-6">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-subtle"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Search users"
                placeholder="Search by name or email..."
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                className="h-9.5 w-full rounded-lg border border-line bg-surface pr-3.5 pl-9 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>

            <div className="md:col-span-3">
              <select
                aria-label="Filter by role"
                value={roleFilter}
                onChange={(event) => {
                  setRoleFilter(event.target.value as UserRole | "");
                  setPage(0);
                }}
                className="h-9.5 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
              >
                <option value="">All roles</option>
                {ROLE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex gap-2 md:col-span-3">
              <select
                aria-label="Filter by status"
                value={activeFilter}
                onChange={(event) => {
                  setActiveFilter(event.target.value as "" | "true" | "false");
                  setPage(0);
                }}
                className="h-9.5 w-full min-w-0 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
              >
                <option value="">All statuses</option>
                <option value="true">Active</option>
                <option value="false">Inactive</option>
              </select>

              {hasFilters && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleClearFilters}
                  aria-label="Clear filters"
                  className="h-9.5 shrink-0 px-2.5 text-ink-muted hover:text-ink"
                >
                  <X className="h-4 w-4" />
                </Button>
              )}
            </div>
          </div>
        </div>

        {errorMessage ? (
          <div className="p-8 text-center" role="alert">
            <AlertCircle className="mx-auto h-5 w-5 text-danger" aria-hidden="true" />
            <p className="mt-2 text-sm font-semibold text-ink">Failed to load users</p>
            <p className="mt-1 text-xs text-ink-muted">{errorMessage}</p>
            <Button
              variant="secondary"
              size="sm"
              className="mt-3"
              onClick={() => void fetchUsers()}
            >
              Try again
            </Button>
          </div>
        ) : loading ? (
          <div className="divide-y divide-line p-4" aria-label="Loading users">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="flex items-center justify-between py-3">
                <div className="space-y-1.5">
                  <Skeleton className="h-4 w-44" />
                  <Skeleton className="h-3 w-56" />
                </div>
                <Skeleton className="h-6 w-20 rounded-full" />
              </div>
            ))}
          </div>
        ) : users.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={<Users className="h-5 w-5" aria-hidden="true" />}
              title="No users match your filters"
              description="Try clearing your search term or relaxing the role and status filters."
              action={
                hasFilters ? (
                  <Button variant="secondary" size="sm" onClick={handleClearFilters}>
                    Clear filters
                  </Button>
                ) : undefined
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-left">
              <thead>
                <tr className="border-b border-line bg-canvas/70 text-[11px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                  <th scope="col" className="px-5 py-3">
                    User
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Role
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Joined
                  </th>
                  <th scope="col" className="px-5 py-3 text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {users.map((row) => {
                  const isSelf = row.id === currentUser?.id;
                  return (
                    <tr key={row.id} className="transition-colors hover:bg-canvas/50">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2">
                          <span className="text-[13.5px] font-medium text-ink">
                            {row.full_name}
                          </span>
                          {isSelf && <Badge variant="accent">You</Badge>}
                        </div>
                        <p className="mt-0.5 text-xs text-ink-muted">{row.email}</p>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <Badge variant={roleBadgeVariant(row.role)} dot>
                          {formatLabel(row.role)}
                        </Badge>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <Badge variant={row.is_active ? "success" : "danger"}>
                          {row.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap text-xs text-ink-muted tabular-nums">
                        {formatRelativeTime(row.created_at)}
                      </td>
                      <td className="px-5 py-3.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <select
                            aria-label={`Change role for ${row.full_name}`}
                            value={row.role}
                            disabled={isSelf}
                            onChange={(event) => {
                              const nextRole = event.target.value as UserRole;
                              if (nextRole !== row.role) {
                                setPendingAction({
                                  kind: "role",
                                  target: row,
                                  nextRole,
                                });
                              }
                            }}
                            className="h-8 rounded-md border border-line bg-surface px-2 text-xs text-ink focus:border-accent focus:outline-none disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {ROLE_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>

                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={isSelf}
                            onClick={() =>
                              setPendingAction({
                                kind: "status",
                                target: row,
                                nextActive: !row.is_active,
                              })
                            }
                            aria-label={`${row.is_active ? "Deactivate" : "Activate"} ${row.full_name}`}
                            leftIcon={
                              row.is_active ? (
                                <UserX className="h-3.5 w-3.5 text-danger" />
                              ) : (
                                <UserCheck className="h-3.5 w-3.5 text-success" />
                              )
                            }
                            className={
                              row.is_active
                                ? "text-danger hover:bg-danger-soft hover:text-danger"
                                : "text-teal-700 hover:bg-success-soft hover:text-teal-800"
                            }
                          >
                            {row.is_active ? "Deactivate" : "Activate"}
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {!errorMessage && (users.length > 0 || page > 0) && (
          <div className="flex items-center justify-between border-t border-line bg-canvas/40 px-5 py-3 text-xs text-ink-muted">
            <span>Page {page + 1}</span>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={page === 0 || loading}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={!hasNext || loading}
                onClick={() => setPage((p) => p + 1)}
                rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* Confirmation Modal */}
      <Modal
        isOpen={Boolean(pendingAction)}
        onClose={() => {
          if (!applying) setPendingAction(null);
        }}
        title={
          pendingAction?.kind === "role"
            ? "Confirm Role Change"
            : pendingAction?.nextActive
              ? "Activate User Account"
              : "Deactivate User Account"
        }
        description={
          pendingAction?.kind === "role"
            ? `Change ${pendingAction.target.full_name} from ${formatLabel(pendingAction.target.role)} to ${formatLabel(pendingAction.nextRole)}? Their active sessions will be revoked so new permissions take effect.`
            : pendingAction?.nextActive
              ? `Reactivate ${pendingAction.target.full_name}? They will be allowed to sign in again.`
              : pendingAction
                ? `Deactivate ${pendingAction.target.full_name}? Their active sessions will be revoked immediately and they will not be able to sign in.`
                : undefined
        }
        footer={
          <>
            <Button
              variant="secondary"
              size="sm"
              disabled={applying}
              onClick={() => setPendingAction(null)}
            >
              Cancel
            </Button>
            <Button
              variant={
                pendingAction?.kind === "status" && !pendingAction.nextActive
                  ? "danger"
                  : "primary"
              }
              size="sm"
              isLoading={applying}
              onClick={() => void confirmPendingAction()}
            >
              Confirm
            </Button>
          </>
        }
      >
        <p className="text-xs text-ink-secondary">
          This action is logged in the system activity log without exposing private
          credentials or email addresses.
        </p>
      </Modal>
    </div>
  );
}
