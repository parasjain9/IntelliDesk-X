import 'package:intellidesk_x/features/authentication/utils/reset_link_parser.dart';

/// Client-side validators matching backend `app.schemas.auth` validation rules.
abstract final class AuthValidators {
  static final RegExp _emailPattern = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$');
  static final RegExp _otpPattern = RegExp(r'^\d{6}$');

  static String? validateFullName(String? value) {
    final trimmed = (value ?? '').trim();
    if (trimmed.isEmpty) {
      return 'Enter your full name.';
    }
    if (trimmed.length > 150) {
      return 'Full name must be 150 characters or fewer.';
    }
    return null;
  }

  static String? validateEmail(String? value) {
    final trimmed = (value ?? '').trim();
    if (trimmed.isEmpty) {
      return 'Enter your email address.';
    }
    if (!_emailPattern.hasMatch(trimmed)) {
      return 'Enter a valid email address.';
    }
    return null;
  }

  static String? validateLoginPassword(String? value) {
    final raw = value ?? '';
    if (raw.isEmpty) {
      return 'Enter your password.';
    }
    if (raw.length > 128) {
      return 'Password must be 128 characters or fewer.';
    }
    return null;
  }

  static String? validateRegisterPassword(String? value) {
    final raw = value ?? '';
    if (raw.isEmpty || raw.trim().isEmpty) {
      return 'Enter a password.';
    }
    if (raw.length < 8) {
      return 'Password must be at least 8 characters.';
    }
    if (raw.length > 128) {
      return 'Password must be 128 characters or fewer.';
    }
    return null;
  }

  static String? validateConfirmPassword(String? value, String password) {
    final raw = value ?? '';
    if (raw.isEmpty) {
      return 'Confirm your new password.';
    }
    if (raw != password) {
      return 'Passwords do not match.';
    }
    return null;
  }

  static String? validateOtpCode(String? value) {
    final cleaned = (value ?? '').trim();
    if (!_otpPattern.hasMatch(cleaned)) {
      return 'Enter the 6-digit verification code.';
    }
    return null;
  }

  static String? validateResetToken(String? value) {
    final token = extractResetToken(value);
    if (token == null || token.isEmpty) {
      return 'Enter the reset token or paste the reset link from your email.';
    }
    if (token.length < 16 || token.length > 256) {
      return 'Enter a valid password reset token.';
    }
    return null;
  }
}
