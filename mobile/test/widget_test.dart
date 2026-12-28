import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/widgets/responsive_layout.dart';

void main() {
  const devConfig = AppConfig(
    environment: AppEnvironment.development,
    apiBaseUrl: '',
  );

  testWidgets('renders IntelliDesk X foundation branding and modules',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(1200, 2200);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const IntelliDeskApp(config: devConfig));
    await tester.pumpAndSettle();

    expect(find.textContaining('IntelliDesk'), findsWidgets);
    expect(find.text('Platform Architecture'), findsOneWidget);
    expect(find.text('Authentication & RBAC'), findsOneWidget);
    expect(find.text('Ticket Management'), findsOneWidget);
    expect(find.text('Incident Discovery'), findsOneWidget);
    expect(find.text('Intelligence & RAG'), findsOneWidget);
    expect(find.text('DEVELOPMENT'), findsOneWidget);
  });

  testWidgets('shows API base URL when configured via AppConfig',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(1200, 2200);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    const configured = AppConfig(
      environment: AppEnvironment.staging,
      apiBaseUrl: 'https://api.staging.intellidesk.example',
    );

    await tester.pumpWidget(const IntelliDeskApp(config: configured));
    await tester.pumpAndSettle();

    expect(find.text('STAGING'), findsOneWidget);
    expect(
      find.text('https://api.staging.intellidesk.example'),
      findsOneWidget,
    );
  });

  testWidgets('renders cleanly on compact mobile width with scrolling',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const IntelliDeskApp(config: devConfig));
    await tester.pumpAndSettle();

    expect(find.textContaining('IntelliDesk'), findsWidgets);

    await tester.scrollUntilVisible(
      find.text('Runtime Configuration'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Runtime Configuration'), findsOneWidget);
  });

  testWidgets('renders ErrorView fallback for unknown routes',
      (WidgetTester tester) async {
    const router = AppRouter(config: devConfig);
    await tester.pumpWidget(
      MaterialApp(
        initialRoute: '/does-not-exist',
        onGenerateRoute: router.onGenerateRoute,
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Page not found'), findsOneWidget);
    expect(find.text('Back to Home'), findsOneWidget);
  });

  test('ResponsiveLayout classifies compact, medium, and expanded widths', () {
    expect(ResponsiveLayout.classify(390), ScreenSizeClass.compact);
    expect(ResponsiveLayout.classify(768), ScreenSizeClass.medium);
    expect(ResponsiveLayout.classify(1280), ScreenSizeClass.expanded);
  });
}
