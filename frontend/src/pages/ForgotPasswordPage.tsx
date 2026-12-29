import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Mail,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { authApi } from "@/api/authApi";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import type { ApiError } from "@/types/api";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [formError, setFormError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  function validate(): boolean {
    const trimmed = email.trim();
    if (!trimmed) {
      setFieldError("Enter your email address.");
      return false;
    }
    if (!EMAIL_PATTERN.test(trimmed)) {
      setFieldError("Enter a valid email address.");
      return false;
    }
    setFieldError(undefined);
    return true;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const result = await authApi.forgotPassword({
        email: email.trim().toLowerCase(),
      });
      setSuccessMessage(
        result.message ||
          "If an account exists for that email address, a password reset link has been sent.",
      );
    } catch (err) {
      const apiError = err as ApiError;
      setFormError(
        apiError.message ||
          "Unable to process your request right now. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <Card className="p-6 sm:p-8 shadow-[var(--shadow-elevated)]">
      <div className="mb-6">
        <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-accent">
          <Mail className="h-5 w-5" />
        </div>
        <h2 className="text-xl font-semibold tracking-tight text-ink">
          Forgot your password?
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Enter your email address and we&apos;ll send you a secure single-use
          link to reset your password.
        </p>
      </div>

      {successMessage ? (
        <div className="space-y-5">
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-lg border border-teal-200 bg-success-soft px-3.5 py-3 text-xs font-medium text-teal-800"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
            <span>{successMessage}</span>
          </div>
          <p className="text-xs leading-relaxed text-ink-muted">
            Check your spam or junk folder if you don&apos;t see the email within a
            few minutes. Reset links expire after a short period.
          </p>
          <div className="flex flex-col gap-2.5">
            <Button
              type="button"
              variant="secondary"
              className="w-full"
              onClick={() => {
                setSuccessMessage(null);
                setFormError(null);
              }}
            >
              Send another link
            </Button>
            <Link
              to="/login"
              className="inline-flex items-center justify-center gap-1.5 py-2 text-xs font-semibold text-accent transition-colors hover:text-accent-hover"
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
              className="mb-5 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs font-medium text-rose-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
              <span>{formError}</span>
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
                if (fieldError) setFieldError(undefined);
              }}
              error={fieldError}
              leftIcon={<Mail className="h-4 w-4" />}
              disabled={isSubmitting}
            />

            <Button
              type="submit"
              size="lg"
              isLoading={isSubmitting}
              rightIcon={<ArrowRight className="h-4 w-4" />}
              className="mt-2 w-full"
            >
              Send reset link
            </Button>
          </form>

          <p className="mt-6 text-center text-xs text-ink-muted">
            Remembered your password?{" "}
            <Link
              to="/login"
              className="font-semibold text-accent transition-colors hover:text-accent-hover"
            >
              Back to sign in
            </Link>
          </p>
        </>
      )}
    </Card>
  );
}
