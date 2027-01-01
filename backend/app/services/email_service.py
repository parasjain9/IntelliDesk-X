import html
import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmailConfigurationError(RuntimeError):
    """Raised when required email provider settings (e.g., Resend API key) are missing."""


class EmailDeliveryError(RuntimeError):
    """Raised when sending an email through the configured provider fails."""


def build_verification_otp_email(
    *,
    full_name: str,
    otp_code: str,
    expire_minutes: int,
) -> tuple[str, str, str]:
    """Build subject, HTML body, and plain-text body for a 6-digit OTP email."""
    safe_name = html.escape(full_name.strip() or "there")
    safe_otp = html.escape(otp_code)
    subject = "Verify your IntelliDesk X email address"

    text_body = (
        f"Hi {full_name.strip() or 'there'},\n\n"
        "Thank you for creating an IntelliDesk X account.\n"
        "Use the 6-digit verification code below to verify your email address:\n\n"
        f"{otp_code}\n\n"
        f"This code expires in {expire_minutes} minutes and can only be used once.\n\n"
        "If you did not request this account, you can safely ignore this email.\n\n"
        "— IntelliDesk X Security Team"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{subject}</title>
  </head>
  <body style="margin:0;padding:0;background-color:#f4f6fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;background-color:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
            <tr>
              <td style="background-color:#0f172a;padding:20px 28px;">
                <span style="font-size:18px;font-weight:700;color:#ffffff;letter-spacing:-0.02em;">IntelliDesk <span style="color:#818cf8;">X</span></span>
              </td>
            </tr>
            <tr>
              <td style="padding:28px;">
                <h1 style="margin:0 0 12px 0;font-size:20px;font-weight:600;color:#0f172a;">Verify your email address</h1>
                <p style="margin:0 0 16px 0;font-size:14px;line-height:1.6;color:#475569;">
                  Hi {safe_name},
                </p>
                <p style="margin:0 0 24px 0;font-size:14px;line-height:1.6;color:#475569;">
                  Enter the 6-digit verification code below to finish setting up your IntelliDesk X account:
                </p>
                <div style="margin:0 0 24px 0;padding:18px 24px;background-color:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;text-align:center;">
                  <span style="font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;font-size:32px;font-weight:700;letter-spacing:0.35em;color:#0f172a;">{safe_otp}</span>
                </div>
                <p style="margin:0 0 10px 0;font-size:13px;line-height:1.5;color:#475569;">
                  This code expires in <strong>{expire_minutes} minutes</strong> and can only be used once.
                </p>
                <p style="margin:0;font-size:13px;line-height:1.5;color:#64748b;">
                  If you did not create an IntelliDesk X account, you can safely ignore this email.
                </p>
              </td>
            </tr>
            <tr>
              <td style="padding:16px 28px;background-color:#f8fafc;border-top:1px solid #e2e8f0;font-size:12px;color:#94a3b8;">
                IntelliDesk X — Customer Support Intelligence Platform
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""

    return subject, html_body, text_body


def _require_resend_settings() -> tuple[str, str, str, float]:
    settings = get_settings()
    api_key = (settings.resend_api_key or "").strip()
    from_email = (settings.resend_from_email or "").strip()
    base_url = (settings.resend_api_base_url or "https://api.resend.com").strip().rstrip("/")
    timeout = float(settings.email_timeout_seconds)

    if not api_key:
        raise EmailConfigurationError("RESEND_API_KEY must be configured to send emails.")
    if not from_email:
        raise EmailConfigurationError("RESEND_FROM_EMAIL must be configured to send emails.")
    return api_key, from_email, base_url, timeout


def _post_resend_email(
    *,
    endpoint: str,
    payload: dict[str, object],
    headers: dict[str, str],
    timeout: float,
) -> httpx.Response:
    """Execute the outbound HTTP POST request to Resend's email API."""
    with httpx.Client(timeout=timeout) as client:
        return client.post(endpoint, json=payload, headers=headers)


def send_email(
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
) -> None:
    """Send an email through Resend's REST API using httpx.

    Never logs API keys, authorization headers, OTP codes, tokens, or message bodies.
    """
    api_key, from_email, base_url, timeout = _require_resend_settings()
    endpoint = f"{base_url}/emails"
    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        response = _post_resend_email(
            endpoint=endpoint,
            payload=payload,
            headers=headers,
            timeout=timeout,
        )
    except httpx.TimeoutException:
        logger.error("Email delivery failed: provider request timed out.")
        raise EmailDeliveryError("Unable to deliver email right now. Please try again.") from None
    except httpx.HTTPError as exc:
        logger.error("Email delivery failed: error_type=%s", type(exc).__name__)
        raise EmailDeliveryError("Unable to deliver email right now. Please try again.") from None

    if response.status_code < 200 or response.status_code >= 300:
        logger.error("Email delivery rejected by provider: status_code=%s", response.status_code)
        raise EmailDeliveryError("Unable to deliver email right now. Please try again.")


def build_password_reset_email(
    *,
    full_name: str,
    reset_url: str,
    expire_minutes: int,
) -> tuple[str, str, str]:
    """Build subject, HTML body, and plain-text body for a password reset link email."""
    safe_name = html.escape(full_name.strip() or "there")
    safe_url = html.escape(reset_url, quote=True)
    subject = "Reset your IntelliDesk X password"

    text_body = (
        f"Hi {full_name.strip() or 'there'},\n\n"
        "We received a request to reset the password for your IntelliDesk X account.\n"
        "Use the link below to choose a new password:\n\n"
        f"{reset_url}\n\n"
        f"This link expires in {expire_minutes} minutes and can only be used once.\n\n"
        "If you did not request a password reset, you can safely ignore this email — "
        "your password has not been changed.\n\n"
        "— IntelliDesk X Security Team"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{subject}</title>
  </head>
  <body style="margin:0;padding:0;background-color:#f4f6fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;background-color:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
            <tr>
              <td style="background-color:#0f172a;padding:20px 28px;">
                <span style="font-size:18px;font-weight:700;color:#ffffff;letter-spacing:-0.02em;">IntelliDesk <span style="color:#818cf8;">X</span></span>
              </td>
            </tr>
            <tr>
              <td style="padding:28px;">
                <h1 style="margin:0 0 12px 0;font-size:20px;font-weight:600;color:#0f172a;">Reset your password</h1>
                <p style="margin:0 0 16px 0;font-size:14px;line-height:1.6;color:#475569;">
                  Hi {safe_name},
                </p>
                <p style="margin:0 0 24px 0;font-size:14px;line-height:1.6;color:#475569;">
                  We received a request to reset the password for your IntelliDesk X account. Click the button below to choose a new password:
                </p>
                <div style="margin:0 0 24px 0;text-align:center;">
                  <a href="{safe_url}" style="display:inline-block;padding:12px 28px;background-color:#4f46e5;color:#ffffff;text-decoration:none;font-size:14px;font-weight:600;border-radius:8px;">Reset password</a>
                </div>
                <p style="margin:0 0 8px 0;font-size:12px;line-height:1.5;color:#64748b;">
                  Or copy and paste this link into your browser:
                </p>
                <p style="margin:0 0 20px 0;font-size:12px;line-height:1.5;word-break:break-all;color:#4f46e5;">
                  <a href="{safe_url}" style="color:#4f46e5;text-decoration:underline;">{safe_url}</a>
                </p>
                <p style="margin:0 0 10px 0;font-size:13px;line-height:1.5;color:#475569;">
                  This link expires in <strong>{expire_minutes} minutes</strong> and can only be used once.
                </p>
                <p style="margin:0;font-size:13px;line-height:1.5;color:#64748b;">
                  If you did not request a password reset, you can safely ignore this email. Your password will remain unchanged.
                </p>
              </td>
            </tr>
            <tr>
              <td style="padding:16px 28px;background-color:#f8fafc;border-top:1px solid #e2e8f0;font-size:12px;color:#94a3b8;">
                IntelliDesk X — Customer Support Intelligence Platform
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""

    return subject, html_body, text_body


def send_verification_otp_email(
    *,
    to_email: str,
    full_name: str,
    otp_code: str,
    expire_minutes: int,
) -> None:
    """Send a 6-digit email verification OTP via Resend."""
    subject, html_body, text_body = build_verification_otp_email(
        full_name=full_name,
        otp_code=otp_code,
        expire_minutes=expire_minutes,
    )
    send_email(
        to_email=to_email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )


def send_password_reset_email(
    *,
    to_email: str,
    full_name: str,
    reset_url: str,
    expire_minutes: int,
) -> None:
    """Send a single-use password reset link email via Resend."""
    subject, html_body, text_body = build_password_reset_email(
        full_name=full_name,
        reset_url=reset_url,
        expire_minutes=expire_minutes,
    )
    send_email(
        to_email=to_email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )
