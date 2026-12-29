/// Base application error types for consistent failure handling across layers.
sealed class AppFailure implements Exception {
  const AppFailure(this.message, {this.cause});

  final String message;
  final Object? cause;

  @override
  String toString() => '$runtimeType: $message';
}

final class ConfigurationFailure extends AppFailure {
  const ConfigurationFailure(super.message, {super.cause});
}

final class NetworkFailure extends AppFailure {
  const NetworkFailure(super.message, {super.cause});
}

final class UnexpectedFailure extends AppFailure {
  const UnexpectedFailure(super.message, {super.cause});
}

final class ValidationFailure extends AppFailure {
  const ValidationFailure(super.message, {super.cause});
}

final class AuthFailure extends AppFailure {
  const AuthFailure(
    super.message, {
    this.statusCode,
    this.code,
    this.retryAfterSeconds,
    super.cause,
  });

  final int? statusCode;
  final String? code;
  final int? retryAfterSeconds;

  bool get isUnauthorized => statusCode == 401;
  bool get isForbidden => statusCode == 403;
  bool get isConflict => statusCode == 409;
  bool get isEmailNotVerified => statusCode == 403 && code == 'email_not_verified';
}

final class ApiFailure extends AppFailure {
  const ApiFailure(
    super.message, {
    this.statusCode,
    this.retryAfterSeconds,
    super.cause,
  });

  final int? statusCode;
  final int? retryAfterSeconds;
}
