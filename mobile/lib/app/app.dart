import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/theme/app_theme.dart';
import 'package:intellidesk_x/core/widgets/brand_mark.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/login_screen.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';
import 'package:intellidesk_x/features/dashboard/presentation/foundation_screen.dart';
import 'package:intellidesk_x/features/shell/presentation/app_shell.dart';

/// Root widget wiring Material 3 theming, config, auth state, and routing.
///
/// When [authController] is provided, an auth gate controls access to protected
/// screens declaratively without imperative navigation loops.
class IntelliDeskApp extends StatelessWidget {
  const IntelliDeskApp({
    super.key,
    required this.config,
    this.authController,
  });

  final AppConfig config;
  final AuthController? authController;

  @override
  Widget build(BuildContext context) {
    final router = AppRouter(config: config, authController: authController);

    final materialApp = MaterialApp(
      title: AppConstants.appName,
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      themeMode: ThemeMode.light,
      onGenerateRoute: router.onGenerateRoute,
      home: authController == null
          ? FoundationScreen(config: config)
          : _AuthGate(config: config, controller: authController!),
    );

    if (authController == null) {
      return materialApp;
    }
    return AuthScope(
      controller: authController!,
      child: materialApp,
    );
  }
}

class _AuthGate extends StatelessWidget {
  const _AuthGate({
    required this.config,
    required this.controller,
  });

  final AppConfig config;
  final AuthController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        switch (controller.status) {
          case AuthStatus.initializing:
            return const Scaffold(
              backgroundColor: AppColors.canvas,
              body: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    BrandMark(size: 52),
                    SizedBox(height: 16),
                    SizedBox(
                      width: 22,
                      height: 22,
                      child: CircularProgressIndicator(
                        strokeWidth: 2.2,
                        color: AppColors.indigo,
                      ),
                    ),
                    SizedBox(height: 12),
                    Text(
                      'Restoring your session…',
                      style: TextStyle(fontSize: 13, color: AppColors.inkMuted),
                    ),
                  ],
                ),
              ),
            );
          case AuthStatus.authenticated:
            final user = controller.user;
            if (user == null) {
              return const LoginScreen();
            }
            return AppShell(
              config: config,
              user: user,
              dashboardRepository: controller.createDashboardRepository(),
              onLogout: () => controller.logout(),
            );
          case AuthStatus.unauthenticated:
            return const LoginScreen();
        }
      },
    );
  }
}
