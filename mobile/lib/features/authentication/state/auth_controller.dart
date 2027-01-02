import 'package:flutter/foundation.dart';

import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';
import 'package:intellidesk_x/data/repositories/dashboard_repository.dart';
import 'package:intellidesk_x/data/services/dashboard_api_service.dart';

enum AuthStatus {
  initializing,
  unauthenticated,
  authenticated,
}

enum RegisterOutcome {
  failed,
  authenticated,
  verificationRequired,
}

/// Manages authentication lifecycle and session state without UI navigation logic.
class AuthController extends ChangeNotifier {
  AuthController({required this._repository});

  final AuthRepository _repository;

  /// Builds a [DashboardRepository] reusing the configured API client and encrypted token storage.
  DashboardRepository createDashboardRepository() => DashboardRepository(
        apiService: DashboardApiService(apiClient: _repository.apiClient),
        tokenStorage: _repository.tokenStorage,
      );

  AuthStatus _status = AuthStatus.initializing;
  UserModel? _user;
  bool _isBusy = false;
  String? _errorMessage;
  String? _successMessage;
  String? _needsVerificationEmail;
  String? _pendingVerificationEmail;
  int _pendingResendCooldownSeconds = 0;

  AuthStatus get status => _status;
  UserModel? get user => _user;
  bool get isAuthenticated =>
      _status == AuthStatus.authenticated && _user != null;
  bool get isBusy => _isBusy;
  String? get errorMessage => _errorMessage;
  String? get successMessage => _successMessage;
  String? get needsVerificationEmail => _needsVerificationEmail;
  String? get pendingVerificationEmail => _pendingVerificationEmail;
  int get pendingResendCooldownSeconds => _pendingResendCooldownSeconds;

  void clearMessages({bool clearVerificationHint = true}) {
    final nothingToClear = _errorMessage == null &&
        _successMessage == null &&
        (!clearVerificationHint || _needsVerificationEmail == null);
    if (nothingToClear) return;
    _errorMessage = null;
    _successMessage = null;
    if (clearVerificationHint) {
      _needsVerificationEmail = null;
    }
    notifyListeners();
  }

  void setSuccessNotice(String message) {
    _errorMessage = null;
    _needsVerificationEmail = null;
    _successMessage = message;
    notifyListeners();
  }

  Future<void> restoreSession() async {
    _status = AuthStatus.initializing;
    _errorMessage = null;
    _successMessage = null;
    _needsVerificationEmail = null;
    notifyListeners();

    try {
      final restored = await _repository.restoreSession();
      if (restored != null) {
        _user = restored;
        _status = AuthStatus.authenticated;
      } else {
        _user = null;
        _status = AuthStatus.unauthenticated;
      }
    } on AppFailure catch (err) {
      _user = null;
      _status = AuthStatus.unauthenticated;
      _errorMessage = err.message;
    } catch (_) {
      _user = null;
      _status = AuthStatus.unauthenticated;
      _errorMessage = 'Unable to restore your session. Please sign in.';
    }
    notifyListeners();
  }

  Future<bool> login({
    required String email,
    required String password,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    _needsVerificationEmail = null;
    notifyListeners();

    try {
      final user = await _repository.login(email: email, password: password);
      _user = user;
      _status = AuthStatus.authenticated;
      _isBusy = false;
      notifyListeners();
      return true;
    } on AuthFailure catch (err) {
      _errorMessage = err.message;
      if (err.isEmailNotVerified) {
        _needsVerificationEmail = email.trim().toLowerCase();
      }
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage =
          'Received an invalid authentication response from the server.';
    } catch (_) {
      _errorMessage = 'Unable to sign in right now. Please try again.';
    }

    _isBusy = false;
    notifyListeners();
    return false;
  }

  /// Registers a customer account.
  ///
  /// When email verification is enabled on the backend, does NOT auto-login and
  /// returns [RegisterOutcome.verificationRequired]. Otherwise logs in
  /// automatically and returns [RegisterOutcome.authenticated].
  Future<RegisterOutcome> register({
    required String fullName,
    required String email,
    required String password,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    _needsVerificationEmail = null;
    notifyListeners();

    final normalizedEmail = email.trim().toLowerCase();
    try {
      final result = await _repository.register(
        fullName: fullName,
        email: normalizedEmail,
        password: password,
      );

      if (result.requiresEmailVerification) {
        _pendingVerificationEmail = normalizedEmail;
        _pendingResendCooldownSeconds = result.resendCooldownSeconds ?? 30;
        _successMessage = result.message;
        _isBusy = false;
        notifyListeners();
        return RegisterOutcome.verificationRequired;
      }

      _successMessage = result.message;
      final user = await _repository.login(
        email: normalizedEmail,
        password: password,
      );
      _user = user;
      _status = AuthStatus.authenticated;
      _isBusy = false;
      notifyListeners();
      return RegisterOutcome.authenticated;
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage =
          'Received an invalid registration response from the server.';
    } catch (_) {
      _errorMessage =
          'Unable to create your account right now. Please try again.';
    }

    _isBusy = false;
    notifyListeners();
    return RegisterOutcome.failed;
  }

  Future<bool> verifyEmail({
    required String email,
    required String otpCode,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      final result = await _repository.verifyEmail(
        email: email,
        otpCode: otpCode,
      );
      _pendingVerificationEmail = null;
      _pendingResendCooldownSeconds = 0;
      _needsVerificationEmail = null;
      _successMessage = result.message;
      _isBusy = false;
      notifyListeners();
      return true;
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage =
          'Received an invalid verification response from the server.';
    } catch (_) {
      _errorMessage = 'Unable to verify your email right now. Please try again.';
    }

    _isBusy = false;
    notifyListeners();
    return false;
  }

  /// Requests a replacement 6-digit OTP.
  ///
  /// Returns `(success, cooldownSeconds)` where `cooldownSeconds` is populated
  /// both on success and on HTTP 429 `Retry-After` responses.
  Future<({bool success, int? cooldownSeconds})> resendVerificationOtp({
    required String email,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      final result = await _repository.resendVerificationOtp(email: email);
      _successMessage = result.message;
      _isBusy = false;
      notifyListeners();
      return (success: true, cooldownSeconds: result.resendCooldownSeconds);
    } on ApiFailure catch (err) {
      _errorMessage = err.message;
      _isBusy = false;
      notifyListeners();
      return (
        success: false,
        cooldownSeconds: err.statusCode == 429 ? err.retryAfterSeconds : null,
      );
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage =
          'Received an invalid response from the server. Please try again.';
    } catch (_) {
      _errorMessage = 'Unable to resend the verification code right now.';
    }

    _isBusy = false;
    notifyListeners();
    return (success: false, cooldownSeconds: null);
  }

  Future<String?> forgotPassword({required String email}) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      final result = await _repository.forgotPassword(email: email);
      _successMessage = result.message;
      _isBusy = false;
      notifyListeners();
      return result.message;
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage =
          'Received an invalid response from the server. Please try again.';
    } catch (_) {
      _errorMessage =
          'Unable to process your password reset request right now.';
    }

    _isBusy = false;
    notifyListeners();
    return null;
  }

  Future<bool> resetPassword({
    required String token,
    required String newPassword,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      final result = await _repository.resetPassword(
        token: token,
        newPassword: newPassword,
      );
      _successMessage = result.message;
      _isBusy = false;
      notifyListeners();
      return true;
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage =
          'Received an invalid response from the server. Please try again.';
    } catch (_) {
      _errorMessage = 'Unable to reset your password right now. Please try again.';
    }

    _isBusy = false;
    notifyListeners();
    return false;
  }

  Future<void> logout() async {
    await _repository.logout();
    _user = null;
    _status = AuthStatus.unauthenticated;
    _errorMessage = null;
    _successMessage = null;
    _needsVerificationEmail = null;
    _pendingVerificationEmail = null;
    _pendingResendCooldownSeconds = 0;
    notifyListeners();
  }
}
