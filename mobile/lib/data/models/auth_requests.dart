/// Request models matching backend `app.schemas.auth` schemas.
class LoginRequest {
  const LoginRequest({
    required this.email,
    required this.password,
  });

  final String email;
  final String password;

  Map<String, dynamic> toJson() => {
        'email': email.trim().toLowerCase(),
        'password': password,
      };
}

class RegisterRequest {
  const RegisterRequest({
    required this.fullName,
    required this.email,
    required this.password,
  });

  final String fullName;
  final String email;
  final String password;

  Map<String, dynamic> toJson() => {
        'full_name': fullName.trim(),
        'email': email.trim().toLowerCase(),
        'password': password,
      };
}

class VerifyEmailRequest {
  const VerifyEmailRequest({
    required this.email,
    required this.otpCode,
  });

  final String email;
  final String otpCode;

  Map<String, dynamic> toJson() => {
        'email': email.trim().toLowerCase(),
        'otp_code': otpCode.trim(),
      };
}

class ResendVerificationOtpRequest {
  const ResendVerificationOtpRequest({required this.email});

  final String email;

  Map<String, dynamic> toJson() => {
        'email': email.trim().toLowerCase(),
      };
}

class ForgotPasswordRequest {
  const ForgotPasswordRequest({required this.email});

  final String email;

  Map<String, dynamic> toJson() => {
        'email': email.trim().toLowerCase(),
      };
}

class ResetPasswordRequest {
  const ResetPasswordRequest({
    required this.token,
    required this.newPassword,
  });

  final String token;
  final String newPassword;

  Map<String, dynamic> toJson() => {
        'token': token.trim(),
        'new_password': newPassword,
      };
}
