import 'package:flutter/widgets.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/utils/error_handler.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';
import 'package:intellidesk_x/data/services/api_client.dart';
import 'package:intellidesk_x/data/services/auth_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  AppErrorHandler.initialize();

  final config = AppConfig.fromEnvironment();
  final tokenStorage = SecureTokenStorage();
  final apiClient = ApiClient(
    baseUrl: config.apiBaseUrl,
    timeout: config.requestTimeout,
    requireHttps: config.requiresHttps,
  );
  final authApiService = AuthApiService(apiClient: apiClient);
  final authRepository = AuthRepository(
    apiService: authApiService,
    tokenStorage: tokenStorage,
  );
  final authController = AuthController(repository: authRepository);

  // Attempt to restore any existing encrypted session on startup.
  authController.restoreSession();

  runApp(
    IntelliDeskApp(
      config: config,
      authController: authController,
    ),
  );
}
