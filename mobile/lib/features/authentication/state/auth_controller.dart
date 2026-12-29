import 'package:flutter/foundation.dart';

import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';

enum AuthStatus {
  initializing,
  unauthenticated,
  authenticated,
}

/// Manages authentication lifecycle and session state without UI navigation logic.
class AuthController extends ChangeNotifier {
  AuthController({required this._repository});

  final AuthRepository _repository;

  AuthStatus _status = AuthStatus.initializing;
  UserModel? _user;
  bool _isBusy = false;
  String? _errorMessage;
  String? _successMessage;

  AuthStatus get status => _status;
  UserModel? get user => _user;
  bool get isAuthenticated =>
      _status == AuthStatus.authenticated && _user != null;
  bool get isBusy => _isBusy;
  String? get errorMessage => _errorMessage;
  String? get successMessage => _successMessage;

  void clearMessages() {
    if (_errorMessage == null && _successMessage == null) return;
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();
  }

  Future<void> restoreSession() async {
    _status = AuthStatus.initializing;
    _errorMessage = null;
    _successMessage = null;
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
    notifyListeners();

    try {
      final user = await _repository.login(email: email, password: password);
      _user = user;
      _status = AuthStatus.authenticated;
      _isBusy = false;
      notifyListeners();
      return true;
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage = 'Received an invalid authentication response from the server.';
    } catch (_) {
      _errorMessage = 'Unable to sign in right now. Please try again.';
    }

    _isBusy = false;
    notifyListeners();
    return false;
  }

  /// Registers a customer account and signs them in on success.
  Future<bool> register({
    required String fullName,
    required String email,
    required String password,
  }) async {
    _isBusy = true;
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      await _repository.register(
        fullName: fullName,
        email: email,
        password: password,
      );
      _successMessage = 'Account created successfully.';

      final user = await _repository.login(email: email, password: password);
      _user = user;
      _status = AuthStatus.authenticated;
      _isBusy = false;
      notifyListeners();
      return true;
    } on AppFailure catch (err) {
      _errorMessage = err.message;
    } on FormatException {
      _errorMessage = 'Received an invalid registration response from the server.';
    } catch (_) {
      _errorMessage = 'Unable to create your account right now. Please try again.';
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
    notifyListeners();
  }
}
