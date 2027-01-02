import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/widgets/error_view.dart';
import 'package:intellidesk_x/features/authentication/presentation/forgot_password_screen.dart';
import 'package:intellidesk_x/features/authentication/presentation/login_screen.dart';
import 'package:intellidesk_x/features/authentication/presentation/register_screen.dart';
import 'package:intellidesk_x/features/authentication/presentation/reset_password_screen.dart';
import 'package:intellidesk_x/features/authentication/presentation/verify_email_screen.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';
import 'package:intellidesk_x/features/dashboard/presentation/foundation_screen.dart';
import 'package:intellidesk_x/features/shell/presentation/app_shell.dart';

/// Centralized named-route definitions for IntelliDesk X mobile.
abstract final class AppRoutes {
  static const String home = '/';
  static const String dashboard = '/dashboard';
  static const String tickets = '/tickets';
  static const String incidents = '/incidents';
  static const String intelligence = '/intelligence';
  static const String profile = '/profile';
  static const String login = '/login';
  static const String register = '/register';
  static const String verifyEmail = '/verify-email';
  static const String forgotPassword = '/forgot-password';
  static const String resetPassword = '/reset-password';
}

class VerifyEmailRouteArgs {
  const VerifyEmailRouteArgs({
    this.email,
    this.cooldownSeconds = 0,
  });

  final String? email;
  final int cooldownSeconds;
}

class ResetPasswordRouteArgs {
  const ResetPasswordRouteArgs({this.token});

  final String? token;
}

/// Clean routing abstraction mapping route names (and URI query params) to screens.
class AppRouter {
  const AppRouter({
    required this.config,
    this.authController,
  });

  final AppConfig config;
  final AuthController? authController;

  Route<dynamic> onGenerateRoute(RouteSettings settings) {
    final uri = Uri.tryParse(settings.name ?? '');
    final path = uri?.path.isNotEmpty == true ? uri!.path : settings.name;

    switch (path) {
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
      case AppRoutes.verifyEmail:
        final args = settings.arguments is VerifyEmailRouteArgs
            ? settings.arguments! as VerifyEmailRouteArgs
            : null;
        final initialEmail = args?.email ?? uri?.queryParameters['email'];
        final initialCooldown = args?.cooldownSeconds ?? 0;
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => VerifyEmailScreen(
            initialEmail: initialEmail,
            initialCooldownSeconds: initialCooldown,
          ),
        );
      case AppRoutes.forgotPassword:
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => const ForgotPasswordScreen(),
        );
      case AppRoutes.resetPassword:
        final args = settings.arguments is ResetPasswordRouteArgs
            ? settings.arguments! as ResetPasswordRouteArgs
            : null;
        final initialToken = args?.token ?? uri?.queryParameters['token'];
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => ResetPasswordScreen(initialToken: initialToken),
        );
      case AppRoutes.dashboard:
        return _buildShellRoute(settings, initialIndex: 0);
      case AppRoutes.tickets:
        return _buildShellRoute(settings, initialIndex: 1);
      case AppRoutes.incidents:
        return _buildShellRoute(settings, initialIndex: 2);
      case AppRoutes.intelligence:
        return _buildShellRoute(settings, initialIndex: 3);
      case AppRoutes.profile:
        return _buildShellRoute(settings, initialIndex: 4);
      case AppRoutes.home:
      case null:
        return _buildShellRoute(settings, initialIndex: 0);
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

  Route<void> _buildShellRoute(
    RouteSettings settings, {
    required int initialIndex,
  }) {
    final controller = authController;
    if (controller == null) {
      return MaterialPageRoute<void>(
        settings: settings,
        builder: (_) => FoundationScreen(config: config),
      );
    }
    final user = controller.user;
    if (!controller.isAuthenticated || user == null) {
      return MaterialPageRoute<void>(
        settings: settings,
        builder: (_) => const LoginScreen(),
      );
    }
    return MaterialPageRoute<void>(
      settings: settings,
      builder: (_) => AppShell(
        config: config,
        user: user,
        dashboardRepository: controller.createDashboardRepository(),
        onLogout: () => controller.logout(),
        initialIndex: initialIndex,
      ),
    );
  }
}
