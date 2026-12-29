import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { authApi } from "@/api/authApi";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";

interface FieldErrors {
  newPassword?: string;
  confirmPassword?: string;
}

export function ResetPasswordPage() {
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = (searchParams.get("token") ?? "").trim();

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  function validate(): boolean {
    const errors: FieldErrors = {};
    if (!newPassword || !newPassword.trim()) {
      errors.newPassword = "Enter a new password.";
    } else if (newPassword.length < 8) {
      errors.newPassword = "Password must be at least 8 characters.";
    } else if (newPassword.length > 128) {
      errors.newPassword = "Password must be 128 characters or fewer.";
    }

    if (!confirmPassword) {
      errors.confirmPassword = "Confirm your new password.";
    } else if (confirmPassword !== newPassword) {
      errors.confirmPassword = "Passwords do not match.";
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!token) {
      setFormError(
        "Reset link is missing a token. Request a new password reset link.",
      );
      return;
    }
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      await authApi.resetPassword({
        token,
        new_password: newPassword,
      });
      showToast({
        variant: "success",
        title: "Password updated",
        description: "You can now sign in with your new password.",
      });
      navigate("/login", {
        replace: true,
        state: {
          notice:
            "Your password has been reset successfully. Sign in with your new password.",
        },
      });
    } catch (err) {
      const apiError = err as ApiError;
      setFormError(
        apiError.message ||
          "This reset link is invalid or has expired. Please request a new one.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <Card className="p-6 sm:p-8 shadow-[var(--shadow-elevated)]">
      <div className="mb-6">
        <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-accent">
          <KeyRound className="h-5 w-5" />
        </div>
        <h2 className="text-xl font-semibold tracking-tight text-ink">
          Set a new password
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Choose a strong password of at least 8 characters for your account.
        </p>
      </div>

      {!token ? (
        <div className="space-y-5">
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-3 text-xs font-medium text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
            <span>
              This password reset link is missing a valid token. Please request a
              new reset link.
            </span>
          </div>
          <Link to="/forgot-password" className="block">
            <Button type="button" size="lg" className="w-full">
              Request new reset link
            </Button>
          </Link>
          <div className="text-center">
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted transition-colors hover:text-ink"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to sign in
            </Link>
          </div>
        </div>
      ) : (
        <>
          {formError && (
            <div
              role="alert"
              className="mb-5 space-y-2 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs font-medium text-rose-800"
            >
              <div className="flex items-start gap-2.5">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
                <span>{formError}</span>
              </div>
              <Link
                to="/forgot-password"
                className="inline-block pl-6 font-semibold text-accent underline-offset-2 hover:underline"
              >
                Request a new reset link
              </Link>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <Input
              label="New password"
              name="new_password"
              type={showNewPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Minimum 8 characters"
              value={newPassword}
              onChange={(e) => {
                setNewPassword(e.target.value);
                if (fieldErrors.newPassword) {
                  setFieldErrors((p) => ({ ...p, newPassword: undefined }));
                }
              }}
              error={fieldErrors.newPassword}
              leftIcon={<Lock className="h-4 w-4" />}
              rightSlot={
                <button
                  type="button"
                  onClick={() => setShowNewPassword((prev) => !prev)}
                  aria-label={showNewPassword ? "Hide new password" : "Show new password"}
                  className="cursor-pointer rounded p-1 text-ink-subtle transition-colors hover:text-ink"
                >
                  {showNewPassword ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              }
              disabled={isSubmitting}
            />

            <Input
              label="Confirm new password"
              name="confirm_password"
              type={showConfirmPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Re-enter your new password"
              value={confirmPassword}
              onChange={(e) => {
                setConfirmPassword(e.target.value);
                if (fieldErrors.confirmPassword) {
                  setFieldErrors((p) => ({ ...p, confirmPassword: undefined }));
                }
              }}
              error={fieldErrors.confirmPassword}
              leftIcon={<Lock className="h-4 w-4" />}
              rightSlot={
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword((prev) => !prev)}
                  aria-label={
                    showConfirmPassword
                      ? "Hide confirm password"
                      : "Show confirm password"
                  }
                  className="cursor-pointer rounded p-1 text-ink-subtle transition-colors hover:text-ink"
                >
                  {showConfirmPassword ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              }
              disabled={isSubmitting}
            />

            <Button
              type="submit"
              size="lg"
              isLoading={isSubmitting}
              rightIcon={<ArrowRight className="h-4 w-4" />}
              className="mt-2 w-full"
            >
              Reset password
            </Button>
          </form>

          <p className="mt-6 text-center text-xs text-ink-muted">
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 font-medium text-ink-muted transition-colors hover:text-ink"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to sign in
            </Link>
          </p>
        </>
      )}
    </Card>
  );
}
