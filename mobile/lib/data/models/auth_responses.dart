import 'package:intellidesk_x/data/models/user_model.dart';

/// Matches backend `app.schemas.auth.RegisterResponse`.
class RegisterResponse {
  const RegisterResponse({
    required this.user,
    required this.requiresEmailVerification,
    required this.message,
    this.resendCooldownSeconds,
  });

  final UserModel user;
  final bool requiresEmailVerification;
  final String message;
  final int? resendCooldownSeconds;

  factory RegisterResponse.fromJson(Map<String, dynamic> json) {
    final user = UserModel.fromJson(json);
    final requiresVerification = json['requires_email_verification'];
    final message = json['message'];
    final cooldown = json['resend_cooldown_seconds'];

    return RegisterResponse(
      user: user,
      requiresEmailVerification:
          requiresVerification is bool ? requiresVerification : false,
      message: message is String && message.trim().isNotEmpty
          ? message.trim()
          : 'Account created successfully.',
      resendCooldownSeconds: cooldown is int && cooldown > 0 ? cooldown : null,
    );
  }
}

/// Matches backend `app.schemas.auth.VerifyEmailResponse`.
class VerifyEmailResponse {
  const VerifyEmailResponse({
    required this.message,
    required this.email,
    required this.isEmailVerified,
    required this.emailVerifiedAt,
  });

  final String message;
  final String email;
  final bool isEmailVerified;
  final DateTime emailVerifiedAt;

  factory VerifyEmailResponse.fromJson(Map<String, dynamic> json) {
    final message = json['message'];
    final email = json['email'];
    final isVerified = json['is_email_verified'];
    final verifiedAt = json['email_verified_at'];

    if (message is! String ||
        email is! String ||
        isVerified is! bool ||
        verifiedAt is! String) {
      throw const FormatException('Invalid VerifyEmailResponse payload.');
    }

    return VerifyEmailResponse(
      message: message,
      email: email,
      isEmailVerified: isVerified,
      emailVerifiedAt: DateTime.parse(verifiedAt),
    );
  }
}

/// Matches backend `app.schemas.auth.ResendVerificationOTPResponse`.
class ResendVerificationOtpResponse {
  const ResendVerificationOtpResponse({
    required this.message,
    required this.resendCooldownSeconds,
  });

  final String message;
  final int resendCooldownSeconds;

  factory ResendVerificationOtpResponse.fromJson(Map<String, dynamic> json) {
    final message = json['message'];
    final cooldown = json['resend_cooldown_seconds'];

    if (message is! String || cooldown is! int) {
      throw const FormatException(
        'Invalid ResendVerificationOTPResponse payload.',
      );
    }

    return ResendVerificationOtpResponse(
      message: message,
      resendCooldownSeconds: cooldown > 0 ? cooldown : 30,
    );
  }
}

/// Matches backend `ForgotPasswordResponse` and `ResetPasswordResponse`.
class AuthMessageResponse {
  const AuthMessageResponse({required this.message});

  final String message;

  factory AuthMessageResponse.fromJson(Map<String, dynamic> json) {
    final message = json['message'];
    if (message is! String || message.trim().isEmpty) {
      throw const FormatException('Invalid auth message response payload.');
    }
    return AuthMessageResponse(message: message.trim());
  }
}
