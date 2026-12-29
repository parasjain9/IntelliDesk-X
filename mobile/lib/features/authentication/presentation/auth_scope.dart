import 'package:flutter/widgets.dart';

import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';

/// Exposes [AuthController] down the widget tree without extra state packages.
class AuthScope extends InheritedNotifier<AuthController> {
  const AuthScope({
    super.key,
    required AuthController controller,
    required super.child,
  }) : super(notifier: controller);

  static AuthController of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AuthScope>();
    assert(scope != null, 'AuthScope not found in widget tree.');
    return scope!.notifier!;
  }
}
