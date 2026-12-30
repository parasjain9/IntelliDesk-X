import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';

import 'package:intellidesk_x/core/widgets/error_view.dart';

/// Configures consistent global Flutter and platform error handling.
///
/// Suppresses raw exception details in release builds to avoid leaking
/// tokens, URLs, or user data into device logs.
abstract final class AppErrorHandler {
  static void initialize() {
    FlutterError.onError = (FlutterErrorDetails details) {
      if (kDebugMode) {
        FlutterError.presentError(details);
      }
    };

    PlatformDispatcher.instance.onError = (Object error, StackTrace stack) {
      if (kDebugMode) {
        debugPrint('Uncaught platform error: ${error.runtimeType}');
        debugPrintStack(stackTrace: stack);
      }
      return true;
    };

    ErrorWidget.builder = (FlutterErrorDetails details) {
      return ErrorView(
        title: 'Something went wrong',
        message: kDebugMode
            ? details.exceptionAsString()
            : 'An unexpected interface error occurred. Please restart the view.',
      );
    };
  }
}
