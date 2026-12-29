import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/widgets/error_view.dart';
import 'package:intellidesk_x/features/authentication/presentation/login_screen.dart';
import 'package:intellidesk_x/features/authentication/presentation/register_screen.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';
import 'package:intellidesk_x/features/dashboard/presentation/foundation_screen.dart';

/// Centralized named-route definitions for IntelliDesk X mobile.
abstract final class AppRoutes {
  static const String home = '/';
  static const String login = '/login';
  static const String register = '/register';
}

/// Clean routing abstraction mapping route names to screens with auth guards.
class AppRouter {
  const AppRouter({
    required this.config,
    this.authController,
  });

  final AppConfig config;
  final AuthController? authController;

  Route<dynamic> onGenerateRoute(RouteSettings settings) {
    switch (settings.name) {
      case AppRoutes.login:
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => const LoginScreen(),
        );
      case AppRoutes.register:
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => const RegisterScreen(),
        );
      case AppRoutes.home:
      case null:
        final controller = authController;
        if (controller != null && !controller.isAuthenticated) {
          return MaterialPageRoute<void>(
            settings: settings,
            builder: (_) => const LoginScreen(),
          );
        }
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => FoundationScreen(
            config: config,
            user: controller?.user,
            onLogout: controller == null ? null : () => controller.logout(),
          ),
        );
      default:
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (context) => Scaffold(
            body: ErrorView(
              title: 'Page not found',
              message:
                  'The requested route "${settings.name}" is not available in this milestone.',
              actionLabel: 'Back to Home',
              onAction: () => Navigator.of(context).pushNamedAndRemoveUntil(
                AppRoutes.home,
                (_) => false,
              ),
            ),
          ),
        );
    }
  }
}
