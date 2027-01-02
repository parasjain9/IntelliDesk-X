import 'package:intellidesk_x/data/models/auth_requests.dart';
import 'package:intellidesk_x/data/models/auth_responses.dart';
import 'package:intellidesk_x/data/models/token_response.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/data/services/api_client.dart';

/// Direct wrapper around the verified FastAPI authentication endpoints.
class AuthApiService {
  const AuthApiService({required this._apiClient});

  static const String registerPath = '/api/v1/auth/register';
  static const String loginPath = '/api/v1/auth/login';
  static const String verifyEmailPath = '/api/v1/auth/verify-email';
  static const String resendVerificationOtpPath =
      '/api/v1/auth/resend-verification-otp';
  static const String forgotPasswordPath = '/api/v1/auth/forgot-password';
  static const String resetPasswordPath = '/api/v1/auth/reset-password';
  static const String logoutPath = '/api/v1/auth/logout';
  static const String mePath = '/api/v1/auth/me';

  final ApiClient _apiClient;

  ApiClient get apiClient => _apiClient;

  Future<RegisterResponse> register(RegisterRequest request) async {
    final json = await _apiClient.postJson(registerPath, body: request.toJson());
    return RegisterResponse.fromJson(json);
  }

  Future<TokenResponse> login(LoginRequest request) async {
    final json = await _apiClient.postJson(loginPath, body: request.toJson());
    return TokenResponse.fromJson(json);
  }

  Future<VerifyEmailResponse> verifyEmail(VerifyEmailRequest request) async {
    final json = await _apiClient.postJson(
      verifyEmailPath,
      body: request.toJson(),
    );
    return VerifyEmailResponse.fromJson(json);
  }

  Future<ResendVerificationOtpResponse> resendVerificationOtp(
    ResendVerificationOtpRequest request,
  ) async {
    final json = await _apiClient.postJson(
      resendVerificationOtpPath,
      body: request.toJson(),
    );
    return ResendVerificationOtpResponse.fromJson(json);
  }

  Future<AuthMessageResponse> forgotPassword(
    ForgotPasswordRequest request,
  ) async {
    final json = await _apiClient.postJson(
      forgotPasswordPath,
      body: request.toJson(),
    );
    return AuthMessageResponse.fromJson(json);
  }

  Future<AuthMessageResponse> resetPassword(
    ResetPasswordRequest request,
  ) async {
    final json = await _apiClient.postJson(
      resetPasswordPath,
      body: request.toJson(),
    );
    return AuthMessageResponse.fromJson(json);
  }

  Future<UserModel> getCurrentUser(String accessToken) async {
    final json = await _apiClient.getJson(mePath, bearerToken: accessToken);
    return UserModel.fromJson(json);
  }

  Future<void> logout(String accessToken) async {
    await _apiClient.postJson(
      logoutPath,
      body: const {},
      bearerToken: accessToken,
    );
  }
}
