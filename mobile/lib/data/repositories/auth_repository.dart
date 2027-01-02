import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/models/auth_requests.dart';
import 'package:intellidesk_x/data/models/auth_responses.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/data/services/api_client.dart';
import 'package:intellidesk_x/data/services/auth_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';

/// Coordinates authentication API calls with encrypted JWT session persistence.
class AuthRepository {
  const AuthRepository({
    required this._apiService,
    required this._tokenStorage,
  });

  final AuthApiService _apiService;
  final TokenStorage _tokenStorage;

  ApiClient get apiClient => _apiService.apiClient;
  TokenStorage get tokenStorage => _tokenStorage;

  Future<UserModel> login({
    required String email,
    required String password,
  }) async {
    final response = await _apiService.login(
      LoginRequest(email: email, password: password),
    );
    await _tokenStorage.saveSession(
      accessToken: response.accessToken,
      expiresInSeconds: response.expiresIn,
    );
    return response.user;
  }

  Future<RegisterResponse> register({
    required String fullName,
    required String email,
    required String password,
  }) {
    return _apiService.register(
      RegisterRequest(
        fullName: fullName,
        email: email,
        password: password,
      ),
    );
  }

  Future<VerifyEmailResponse> verifyEmail({
    required String email,
    required String otpCode,
  }) {
    return _apiService.verifyEmail(
      VerifyEmailRequest(email: email, otpCode: otpCode),
    );
  }

  Future<ResendVerificationOtpResponse> resendVerificationOtp({
    required String email,
  }) {
    return _apiService.resendVerificationOtp(
      ResendVerificationOtpRequest(email: email),
    );
  }

  Future<AuthMessageResponse> forgotPassword({
    required String email,
  }) {
    return _apiService.forgotPassword(ForgotPasswordRequest(email: email));
  }

  Future<AuthMessageResponse> resetPassword({
    required String token,
    required String newPassword,
  }) {
    return _apiService.resetPassword(
      ResetPasswordRequest(token: token, newPassword: newPassword),
    );
  }

  /// Attempts to restore an existing valid session on app startup.
  ///
  /// Clears stored credentials if the token is missing, expired, or rejected
  /// by `/api/v1/auth/me` (401/403). On transient network/server errors, rethrows
  /// so the caller can show an informative message without discarding a valid token.
  Future<UserModel?> restoreSession() async {
    final token = await _tokenStorage.readAccessToken();
    if (token == null) return null;

    if (await _tokenStorage.isTokenExpired()) {
      await _tokenStorage.clear();
      return null;
    }

    try {
      return await _apiService.getCurrentUser(token);
    } on AuthFailure catch (err) {
      if (err.isUnauthorized || err.isForbidden) {
        await _tokenStorage.clear();
        return null;
      }
      rethrow;
    } on FormatException {
      await _tokenStorage.clear();
      return null;
    }
  }

  Future<void> logout() async {
    final token = await _tokenStorage.readAccessToken();
    if (token != null) {
      try {
        await _apiService.logout(token);
      } catch (_) {
        // Best-effort server-side revocation; always clear local credentials.
      }
    }
    await _tokenStorage.clear();
  }
}
