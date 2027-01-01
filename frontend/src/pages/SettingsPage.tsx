import {
  AlertCircle,
  Eye,
  EyeOff,
  KeyRound,
  LogOut,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { authApi } from "@/api/authApi";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import { formatLabel } from "@/utils/formatters";

interface FieldErrors {
  currentPassword?: string;
  newPassword?: string;
  confirmPassword?: string;
}

export function SettingsPage() {
  const { user, logout, clearSession, refreshUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);

  useEffect(() => {
    setFullName(user?.full_name ?? "");
  }, [user?.full_name]);

  async function handleSaveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setProfileError(null);
    const cleaned = fullName.trim();
    if (!cleaned) {
      setProfileError("Full name cannot be empty.");
      return;
    }
    if (cleaned.length > 150) {
      setProfileError("Full name must be 150 characters or fewer.");
      return;
    }
    setProfileSaving(true);
    try {
      await authApi.updateProfile(cleaned);
      await refreshUser();
      showToast({
        variant: "success",
        title: "Profile updated",
        description: "Your display name has been saved.",
      });
    } catch (error) {
      const normalized = error as ApiError;
      setProfileError(normalized.message || "Unable to update your profile.");
    } finally {
      setProfileSaving(false);
    }
  }

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  function validate(): FieldErrors {
    const errors: FieldErrors = {};

    if (!currentPassword) {
      errors.currentPassword = "Current password is required.";
    } else if (currentPassword.length > 128) {
      errors.currentPassword = "Current password must be 128 characters or fewer.";
    }

    if (!newPassword) {
      errors.newPassword = "New password is required.";
    } else if (!newPassword.trim()) {
      errors.newPassword = "New password cannot be empty or whitespace.";
    } else if (newPassword.length < 8) {
      errors.newPassword = "New password must be at least 8 characters.";
    } else if (newPassword.length > 128) {
      errors.newPassword = "New password must be 128 characters or fewer.";
    }

    if (!confirmPassword) {
      errors.confirmPassword = "Please confirm your new password.";
    } else if (confirmPassword !== newPassword) {
      errors.confirmPassword = "New password and confirmation do not match.";
    }

    return errors;
  }

  function clearPasswordFields() {
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
  }

  async function handleChangePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApiError(null);

    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      await authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      clearPasswordFields();
      // Backend already revoked all JWTs via token_version; clear locally without calling /logout.
      clearSession();
      showToast({
        variant: "success",
        title: "Password updated",
        description: "All active sessions were revoked. Please sign in with your new password.",
      });
      navigate("/login", { replace: true });
    } catch (error) {
      const normalized = error as ApiError;
      clearPasswordFields();
      if (normalized.isNetworkError) {
        setApiError("Unable to reach the server. Please try again.");
      } else if (normalized.status && normalized.status >= 500) {
        setApiError("Unable to update your password right now. Please try again later.");
      } else {
        setApiError(normalized.message || "Could not update your password.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleLogoutAll() {
    if (signingOut) return;
    setSigningOut(true);
    try {
      await logout();
      showToast({
        variant: "info",
        title: "Signed out",
        description: "Your session has been revoked across all devices.",
      });
      navigate("/login", { replace: true });
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
          Account &amp; Settings
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Review your account profile, change your password, and manage active
          sessions.
        </p>
      </div>

      {/* Profile Overview & Safe Display Name Editing */}
      <Card>
        <CardHeader
          title="Profile"
          description="Update your display name. Email address and role can only be managed by an administrator."
        />
        <CardContent className="space-y-4 pt-0">
          {user && (
            <>
              <form
                onSubmit={handleSaveProfile}
                noValidate
                className="flex flex-col gap-3 sm:flex-row sm:items-end"
              >
                <div className="flex-1">
                  <Input
                    label="Full Name"
                    name="full_name"
                    value={fullName}
                    onChange={(event) => {
                      setFullName(event.target.value);
                      if (profileError) setProfileError(null);
                    }}
                    error={profileError ?? undefined}
                    maxLength={150}
                  />
                </div>
                <Button
                  type="submit"
                  variant="secondary"
                  size="sm"
                  isLoading={profileSaving}
                  disabled={
                    !fullName.trim() || fullName.trim() === user.full_name
                  }
                  className="h-10 shrink-0"
                >
                  Save Name
                </Button>
              </form>

              <dl className="grid grid-cols-1 gap-4 rounded-lg border border-line bg-canvas/60 p-4 sm:grid-cols-3">
                <div className="flex items-start gap-2.5 sm:col-span-1">
                  <UserIcon className="mt-0.5 h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                  <div className="min-w-0">
                    <dt className="text-[11px] text-ink-muted">Email</dt>
                    <dd className="truncate text-xs font-medium text-ink">
                      {user.email}
                    </dd>
                  </div>
                </div>
                <div>
                  <dt className="text-[11px] text-ink-muted">Role</dt>
                  <dd className="mt-1">
                    <Badge variant="accent" dot>
                      {formatLabel(user.role)}
                    </Badge>
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-ink-muted">Account Status</dt>
                  <dd className="mt-1 flex flex-wrap gap-1.5">
                    <Badge variant={user.is_active ? "success" : "danger"}>
                      {user.is_active ? "Active" : "Inactive"}
                    </Badge>
                    {user.is_email_verified !== undefined && (
                      <Badge variant={user.is_email_verified ? "success" : "warning"}>
                        {user.is_email_verified ? "Email Verified" : "Unverified"}
                      </Badge>
                    )}
                  </dd>
                </div>
              </dl>
            </>
          )}
        </CardContent>
      </Card>

      {/* Change Password */}
      <Card>
        <CardHeader
          title="Change Password"
          description="Changing your password revokes all existing access tokens. You will be asked to sign in again."
        />
        <CardContent className="pt-0">
          <form onSubmit={handleChangePassword} noValidate className="space-y-4">
            {apiError && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{apiError}</span>
              </div>
            )}

            <Input
              label="Current Password"
              name="current_password"
              type={showCurrent ? "text" : "password"}
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => {
                setCurrentPassword(event.target.value);
                if (fieldErrors.currentPassword) {
                  setFieldErrors((prev) => ({ ...prev, currentPassword: undefined }));
                }
              }}
              error={fieldErrors.currentPassword}
              rightSlot={
                <button
                  type="button"
                  onClick={() => setShowCurrent((prev) => !prev)}
                  aria-label={showCurrent ? "Hide current password" : "Show current password"}
                  className="cursor-pointer rounded p-1 text-ink-muted hover:text-ink"
                >
                  {showCurrent ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
            />

            <Input
              label="New Password"
              name="new_password"
              type={showNew ? "text" : "password"}
              autoComplete="new-password"
              hint="8 to 128 characters, not blank or whitespace."
              value={newPassword}
              onChange={(event) => {
                setNewPassword(event.target.value);
                if (fieldErrors.newPassword) {
                  setFieldErrors((prev) => ({ ...prev, newPassword: undefined }));
                }
              }}
              error={fieldErrors.newPassword}
              rightSlot={
                <button
                  type="button"
                  onClick={() => setShowNew((prev) => !prev)}
                  aria-label={showNew ? "Hide new password" : "Show new password"}
                  className="cursor-pointer rounded p-1 text-ink-muted hover:text-ink"
                >
                  {showNew ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
            />

            <Input
              label="Confirm New Password"
              name="confirm_password"
              type={showConfirm ? "text" : "password"}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => {
                setConfirmPassword(event.target.value);
                if (fieldErrors.confirmPassword) {
                  setFieldErrors((prev) => ({ ...prev, confirmPassword: undefined }));
                }
              }}
              error={fieldErrors.confirmPassword}
              rightSlot={
                <button
                  type="button"
                  onClick={() => setShowConfirm((prev) => !prev)}
                  aria-label={
                    showConfirm
                      ? "Hide confirm new password"
                      : "Show confirm new password"
                  }
                  className="cursor-pointer rounded p-1 text-ink-muted hover:text-ink"
                >
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
            />

            <div className="flex justify-end pt-1">
              <Button
                type="submit"
                size="sm"
                isLoading={submitting}
                leftIcon={<KeyRound className="h-3.5 w-3.5" />}
              >
                Update Password
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Session Security */}
      <Card>
        <CardHeader
          title="Active Sessions"
          description="Signing out increments your server-side token version, revoking all issued JWTs immediately."
        />
        <CardContent className="flex flex-col justify-between gap-3 pt-0 sm:flex-row sm:items-center">
          <div className="flex items-center gap-2 text-xs text-ink-secondary">
            <ShieldCheck className="h-4 w-4 shrink-0 text-success" aria-hidden="true" />
            <span>Bearer JWT session with server-side token revocation</span>
          </div>
          <Button
            variant="secondary"
            size="sm"
            isLoading={signingOut}
            onClick={() => void handleLogoutAll()}
            leftIcon={<LogOut className="h-3.5 w-3.5" />}
          >
            Sign Out All Sessions
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
