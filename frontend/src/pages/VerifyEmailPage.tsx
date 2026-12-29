import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Mail,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";

import { authApi } from "@/api/authApi";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";

const DEFAULT_RESEND_COOLDOWN = 30;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface VerifyLocationState {
  email?: string;
  cooldownSeconds?: number;
}

export function VerifyEmailPage() {
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const locationState = location.state as VerifyLocationState | null;

  const initialEmail =
    locationState?.email ?? searchParams.get("email") ?? "";
  const initialCooldown =
    typeof locationState?.cooldownSeconds === "number" &&
    locationState.cooldownSeconds > 0
      ? Math.ceil(locationState.cooldownSeconds)
      : 0;

  const [email, setEmail] = useState(initialEmail);
  const [otpCode, setOtpCode] = useState("");
  const [cooldown, setCooldown] = useState(initialCooldown);
  const [formError, setFormError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(
    initialCooldown > 0
      ? "We sent a 6-digit verification code to your email address."
      : null,
  );
  const [fieldErrors, setFieldErrors] = useState<{
    email?: string;
    otpCode?: string;
  }>({});
  const [isVerifying, setIsVerifying] = useState(false);
  const [isResending, setIsResending] = useState(false);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timerId = window.setInterval(() => {
      setCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timerId);
  }, [cooldown]);

  function validateEmailOnly(): boolean {
    const trimmed = email.trim();
    if (!trimmed) {
      setFieldErrors((prev) => ({ ...prev, email: "Enter your email address." }));
      return false;
    }
    if (!EMAIL_PATTERN.test(trimmed)) {
      setFieldErrors((prev) => ({
        ...prev,
        email: "Enter a valid email address.",
      }));
      return false;
    }
    return true;
  }

  function validateForm(): boolean {
    const errors: { email?: string; otpCode?: string } = {};
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      errors.email = "Enter your email address.";
    } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
      errors.email = "Enter a valid email address.";
    }
    if (!/^\d{6}$/.test(otpCode)) {
      errors.otpCode = "Enter the 6-digit verification code.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setInfoMessage(null);
    if (!validateForm()) return;

    setIsVerifying(true);
    try {
      const normalizedEmail = email.trim().toLowerCase();
      await authApi.verifyEmail({
        email: normalizedEmail,
        otp_code: otpCode,
      });
      showToast({
        variant: "success",
        title: "Email verified",
        description: "Your account is verified. You can now sign in.",
      });
      navigate("/login", {
        replace: true,
        state: {
          email: normalizedEmail,
          notice: "Your email address has been verified. You can now sign in.",
        },
      });
    } catch (err) {
      const apiError = err as ApiError;
      setFormError(
        apiError.message || "Unable to verify your email. Please try again.",
      );
    } finally {
      setIsVerifying(false);
    }
  }

  async function handleResend() {
    setFormError(null);
    setInfoMessage(null);
    if (!validateEmailOnly() || cooldown > 0 || isResending) return;

    setIsResending(true);
    try {
      const normalizedEmail = email.trim().toLowerCase();
      const result = await authApi.resendVerificationOtp({
        email: normalizedEmail,
      });
      const nextCooldown =
        result.resend_cooldown_seconds > 0
          ? Math.ceil(result.resend_cooldown_seconds)
          : DEFAULT_RESEND_COOLDOWN;
      setCooldown(nextCooldown);
      setOtpCode("");
      setFieldErrors((prev) => ({ ...prev, otpCode: undefined }));
      setInfoMessage(
        result.message || "A new 6-digit verification code has been sent.",
      );
      showToast({
        variant: "info",
        title: "Verification code requested",
        description: "Check your inbox for the latest 6-digit code.",
      });
    } catch (err) {
      const apiError = err as ApiError;
      if (apiError.status === 429 && apiError.retryAfterSeconds) {
        setCooldown(apiError.retryAfterSeconds);
      }
      setFormError(
        apiError.message || "Unable to resend verification code right now.",
      );
    } finally {
      setIsResending(false);
    }
  }

  const busy = isVerifying || isResending;

  return (
    <Card className="p-6 sm:p-8 shadow-[var(--shadow-elevated)]">
      <div className="mb-6">
        <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-accent">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <h2 className="text-xl font-semibold tracking-tight text-ink">
          Verify your email
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Enter the 6-digit code sent to your inbox to activate your account.
        </p>
      </div>

      {formError && (
        <div
          role="alert"
          className="mb-5 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs font-medium text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
          <span>{formError}</span>
        </div>
      )}

      {infoMessage && !formError && (
        <div
          role="status"
          className="mb-5 flex items-start gap-2.5 rounded-lg border border-teal-200 bg-success-soft px-3.5 py-2.5 text-xs font-medium text-teal-800"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
          <span>{infoMessage}</span>
        </div>
      )}

      <form onSubmit={handleVerify} noValidate className="space-y-4">
        <Input
          label="Email address"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="you@company.com"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (fieldErrors.email) {
              setFieldErrors((prev) => ({ ...prev, email: undefined }));
            }
          }}
          error={fieldErrors.email}
          leftIcon={<Mail className="h-4 w-4" />}
          disabled={busy}
        />

        <Input
          label="6-digit verification code"
          name="otp_code"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          placeholder="000000"
          value={otpCode}
          onChange={(e) => {
            const digitsOnly = e.target.value.replace(/\D/g, "").slice(0, 6);
            setOtpCode(digitsOnly);
            if (fieldErrors.otpCode) {
              setFieldErrors((prev) => ({ ...prev, otpCode: undefined }));
            }
          }}
          error={fieldErrors.otpCode}
          hint="Codes are single-use and expire after a short window."
          className="text-center font-mono text-lg tracking-[0.4em]"
          disabled={busy}
        />

        <Button
          type="submit"
          size="lg"
          isLoading={isVerifying}
          disabled={isResending}
          rightIcon={<ArrowRight className="h-4 w-4" />}
          className="mt-2 w-full"
        >
          Verify email
        </Button>
      </form>

      <div className="mt-5 flex flex-col items-center gap-3 border-t border-line pt-5">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          isLoading={isResending}
          disabled={cooldown > 0 || isVerifying}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          onClick={handleResend}
          className="w-full"
        >
          {cooldown > 0 ? `Resend code in ${cooldown}s` : "Resend verification code"}
        </Button>

        <Link
          to="/login"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted transition-colors hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to sign in
        </Link>
      </div>
    </Card>
  );
}
