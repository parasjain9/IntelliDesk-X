import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/widgets/error_view.dart';
import 'package:intellidesk_x/features/dashboard/presentation/foundation_screen.dart';

/// Centralized named-route definitions for IntelliDesk X mobile.
abstract final class AppRoutes {
  static const String home = '/';
}

/// Clean routing abstraction mapping route names to screens.
class AppRouter {
  const AppRouter({required this.config});

  final AppConfig config;

  Route<dynamic> onGenerateRoute(RouteSettings settings) {
    switch (settings.name) {
      case AppRoutes.home:
      case null:
        return MaterialPageRoute<void>(
          settings: settings,
          builder: (_) => FoundationScreen(config: config),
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
