import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Lock,
  Mail,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";

interface LocationState {
  from?: { pathname?: string };
  email?: string;
  notice?: string;
}

export function LoginPage() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const state = location.state as LocationState | null;
  const redirectTo = state?.from?.pathname || "/";

  const [email, setEmail] = useState(state?.email ?? "");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [needsVerificationEmail, setNeedsVerificationEmail] = useState<string | null>(
    null,
  );
  const [notice, setNotice] = useState<string | null>(state?.notice ?? null);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  function validate(): boolean {
    const errors: { email?: string; password?: string } = {};
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      errors.email = "Enter your email address.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = "Enter a valid email address.";
    }
    if (!password) {
      errors.password = "Enter your password.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setNotice(null);
    setNeedsVerificationEmail(null);
    if (!validate()) return;

    const normalizedEmail = email.trim().toLowerCase();
    setIsSubmitting(true);
    try {
      const user = await login({
        email: normalizedEmail,
        password,
      });
      showToast({
        variant: "success",
        title: `Welcome back, ${user.full_name}`,
        description: "Signed in to your IntelliDesk X workspace.",
      });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      const apiError = err as ApiError;
      if (apiError.status === 403 && apiError.code === "email_not_verified") {
        setNeedsVerificationEmail(normalizedEmail);
        setFormError(
          apiError.message ||
            "Your email address is not verified yet. Please enter your 6-digit verification code.",
        );
      } else {
        setFormError(apiError.message || "Unable to sign in. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <Card className="p-6 sm:p-8 shadow-[var(--shadow-elevated)]">
      <div className="mb-6">
        <h2 className="text-xl font-semibold tracking-tight text-ink">
          Sign in to IntelliDesk X
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Enter your workspace credentials to access support intelligence.
        </p>
      </div>

      {notice && !formError && (
        <div
          role="status"
          className="mb-5 flex items-start gap-2.5 rounded-lg border border-teal-200 bg-success-soft px-3.5 py-2.5 text-xs font-medium text-teal-800"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
          <span>{notice}</span>
        </div>
      )}

      {formError && (
        <div
          role="alert"
          className={
            needsVerificationEmail
              ? "mb-5 space-y-2 rounded-lg border border-amber-200 bg-warning-soft px-3.5 py-2.5 text-xs font-medium text-amber-900"
              : "mb-5 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs font-medium text-rose-800"
          }
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle
              className={
                needsVerificationEmail
                  ? "mt-0.5 h-4 w-4 shrink-0 text-warning"
                  : "mt-0.5 h-4 w-4 shrink-0 text-danger"
              }
            />
            <span>{formError}</span>
          </div>
          {needsVerificationEmail && (
            <button
              type="button"
              onClick={() =>
                navigate("/verify-email", {
                  state: { email: needsVerificationEmail },
                })
              }
              className="ml-6 cursor-pointer font-semibold text-accent underline-offset-2 hover:underline"
            >
              Verify your email
            </button>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <Input
          label="Email address"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="you@company.com"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (fieldErrors.email) setFieldErrors((p) => ({ ...p, email: undefined }));
          }}
          error={fieldErrors.email}
          leftIcon={<Mail className="h-4 w-4" />}
          disabled={isSubmitting}
        />

        <Input
          label="Password"
          name="password"
          type={showPassword ? "text" : "password"}
          autoComplete="current-password"
          placeholder="Enter your password"
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            if (fieldErrors.password) {
              setFieldErrors((p) => ({ ...p, password: undefined }));
            }
          }}
          error={fieldErrors.password}
          leftIcon={<Lock className="h-4 w-4" />}
          rightSlot={
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="cursor-pointer rounded p-1 text-ink-subtle transition-colors hover:text-ink"
            >
              {showPassword ? (
                <EyeOff className="h-4 w-4" />
              ) : (
                <Eye className="h-4 w-4" />
              )}
            </button>
          }
          disabled={isSubmitting}
        />

        <div className="flex justify-end">
          <Link
            to="/forgot-password"
            className="text-xs font-medium text-accent transition-colors hover:text-accent-hover"
          >
            Forgot password?
          </Link>
        </div>

        <Button
          type="submit"
          size="lg"
          isLoading={isSubmitting}
          rightIcon={<ArrowRight className="h-4 w-4" />}
          className="mt-1 w-full"
        >
          Sign in
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-ink-muted">
        New to IntelliDesk X?{" "}
        <Link
          to="/register"
          className="font-semibold text-accent transition-colors hover:text-accent-hover"
        >
          Create a customer account
        </Link>
      </p>
    </Card>
  );
}
