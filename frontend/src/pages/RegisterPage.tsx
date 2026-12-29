import {
  AlertCircle,
  ArrowRight,
  Eye,
  EyeOff,
  Lock,
  Mail,
  User as UserIcon,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";

interface FieldErrors {
  fullName?: string;
  email?: string;
  password?: string;
}

export function RegisterPage() {
  const { register, login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  function validate(): boolean {
    const errors: FieldErrors = {};
    if (!fullName.trim()) {
      errors.fullName = "Enter your full name.";
    } else if (fullName.trim().length > 150) {
      errors.fullName = "Full name must be 150 characters or fewer.";
    }

    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      errors.email = "Enter your email address.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = "Enter a valid email address.";
    }

    if (!password || !password.trim()) {
      errors.password = "Enter a password.";
    } else if (password.length < 8) {
      errors.password = "Password must be at least 8 characters.";
    } else if (password.length > 128) {
      errors.password = "Password must be 128 characters or fewer.";
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const normalizedEmail = email.trim().toLowerCase();
      const result = await register({
        full_name: fullName.trim(),
        email: normalizedEmail,
        password,
      });

      if (result.requires_email_verification) {
        showToast({
          variant: "info",
          title: "Verify your email",
          description:
            "We sent a 6-digit verification code to your inbox. Enter it to activate your account.",
        });
        navigate("/verify-email", {
          replace: true,
          state: {
            email: normalizedEmail,
            cooldownSeconds: result.resend_cooldown_seconds ?? 30,
          },
        });
        return;
      }

      // Verification disabled: preserve automatic sign-in behavior.
      await login({
        email: normalizedEmail,
        password,
      });

      showToast({
        variant: "success",
        title: "Account created",
        description: "You are now signed in to IntelliDesk X.",
      });
      navigate("/", { replace: true });
    } catch (err) {
      const apiError = err as ApiError;
      setFormError(
        apiError.message || "Unable to create your account. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <Card className="p-6 sm:p-8 shadow-[var(--shadow-elevated)]">
      <div className="mb-6">
        <h2 className="text-xl font-semibold tracking-tight text-ink">
          Create your account
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Public registration creates a standard customer workspace account.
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

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <Input
          label="Full name"
          name="full_name"
          type="text"
          autoComplete="name"
          placeholder="Jordan Taylor"
          value={fullName}
          onChange={(e) => {
            setFullName(e.target.value);
            if (fieldErrors.fullName) {
              setFieldErrors((p) => ({ ...p, fullName: undefined }));
            }
          }}
          error={fieldErrors.fullName}
          leftIcon={<UserIcon className="h-4 w-4" />}
          disabled={isSubmitting}
        />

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
          autoComplete="new-password"
          placeholder="Minimum 8 characters"
          hint="Passwords are hashed securely with Argon2 on the server."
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

        <Button
          type="submit"
          size="lg"
          isLoading={isSubmitting}
          rightIcon={<ArrowRight className="h-4 w-4" />}
          className="mt-2 w-full"
        >
          Create account
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-ink-muted">
        Already have an account?{" "}
        <Link
          to="/login"
          className="font-semibold text-accent transition-colors hover:text-accent-hover"
        >
          Sign in
        </Link>
      </p>
    </Card>
  );
}
