import 'package:flutter/widgets.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/utils/error_handler.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  AppErrorHandler.initialize();

  final config = AppConfig.fromEnvironment();
  runApp(IntelliDeskApp(config: config));
}
