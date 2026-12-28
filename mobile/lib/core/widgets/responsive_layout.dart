import 'package:flutter/widgets.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';

enum ScreenSizeClass { compact, medium, expanded }

/// Responsive layout foundation choosing layout buckets from available width.
class ResponsiveLayout extends StatelessWidget {
  const ResponsiveLayout({
    super.key,
    required this.builder,
  });

  final Widget Function(
    BuildContext context,
    ScreenSizeClass sizeClass,
    BoxConstraints constraints,
  ) builder;

  static ScreenSizeClass classify(double width) {
    if (width >= AppConstants.expandedBreakpoint) {
      return ScreenSizeClass.expanded;
    }
    if (width >= AppConstants.compactBreakpoint) {
      return ScreenSizeClass.medium;
    }
    return ScreenSizeClass.compact;
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final sizeClass = classify(constraints.maxWidth);
        return builder(context, sizeClass, constraints);
      },
    );
  }
}
