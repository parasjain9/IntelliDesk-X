/// Client-side validators matching backend `UserLogin` & `UserRegister` schemas.
abstract final class AuthValidators {
  static final RegExp _emailPattern = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$');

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
}
