import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_theme.dart';

/// Root widget wiring Material 3 theming, config, and routing.
class IntelliDeskApp extends StatelessWidget {
  const IntelliDeskApp({
    super.key,
    required this.config,
  });

  final AppConfig config;

  @override
  Widget build(BuildContext context) {
    final router = AppRouter(config: config);

    return MaterialApp(
      title: AppConstants.appName,
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      themeMode: ThemeMode.light,
      initialRoute: AppRoutes.home,
      onGenerateRoute: router.onGenerateRoute,
    );
  }
}
