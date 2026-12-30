import 'package:flutter/foundation.dart';

/// Environment-based configuration foundation for IntelliDesk X mobile.
///
/// Values are provided at compile/run time via `--dart-define`:
/// ```bash
/// flutter run \
///   --dart-define=APP_ENV=development \
///   --dart-define=API_BASE_URL=http://10.0.2.2:8000
/// ```
///
/// No secrets or credentials should ever be stored in client-side config.
enum AppEnvironment {
  development,
  staging,
  production;

  static AppEnvironment fromName(String raw) {
    switch (raw.trim().toLowerCase()) {
      case 'staging':
        return AppEnvironment.staging;
      case 'production':
      case 'prod':
        return AppEnvironment.production;
      default:
        return AppEnvironment.development;
    }
  }

  String get displayName => switch (this) {
        AppEnvironment.development => 'Development',
        AppEnvironment.staging => 'Staging',
        AppEnvironment.production => 'Production',
      };
}

class AppConfig {
  const AppConfig({
    required this.environment,
    required this.apiBaseUrl,
  });

  final AppEnvironment environment;
  final String apiBaseUrl;

  bool get isProduction => environment == AppEnvironment.production;
  bool get requiresHttps => isProduction || kReleaseMode;

  static const String _rawEnv = String.fromEnvironment(
    'APP_ENV',
    defaultValue: 'development',
  );

  static const String _rawApiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: '',
  );

  static AppConfig fromEnvironment() {
    return AppConfig(
      environment: AppEnvironment.fromName(_rawEnv),
      apiBaseUrl: _rawApiBaseUrl.trim(),
    );
  }
}
