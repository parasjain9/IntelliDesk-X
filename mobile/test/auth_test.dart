import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';
import 'package:intellidesk_x/data/services/api_client.dart';
import 'package:intellidesk_x/data/services/auth_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';

class _InMemoryTokenStorage implements TokenStorage {
  String? token;
  DateTime? expiresAt;
  int clearCalls = 0;

  @override
  Future<void> saveSession({
    required String accessToken,
    required int expiresInSeconds,
  }) async {
    token = accessToken;
    expiresAt = DateTime.now().toUtc().add(Duration(seconds: expiresInSeconds));
  }

  @override
  Future<String?> readAccessToken() async => token;

  @override
  Future<DateTime?> readExpiresAt() async => expiresAt;

  @override
  Future<bool> isTokenExpired({
    DateTime? now,
    Duration clockSkew = const Duration(seconds: 10),
  }) async {
    if (expiresAt == null) return false;
    return !expiresAt!.isAfter((now ?? DateTime.now().toUtc()).add(clockSkew));
  }

  @override
  Future<void> clear() async {
    clearCalls += 1;
    token = null;
    expiresAt = null;
  }
}

Map<String, dynamic> _userJson({
  int id = 1,
  String fullName = 'Alice Support',
  String email = 'alice@example.com',
  String role = 'customer',
  bool isActive = true,
}) =>
    {
      'id': id,
      'full_name': fullName,
      'email': email,
      'role': role,
      'is_active': isActive,
      'created_at': '2026-12-29T07:00:00Z',
      'updated_at': '2026-12-29T07:00:00Z',
    };

Map<String, dynamic> _tokenJson({
  String accessToken = 'jwt.test.token',
  int expiresIn = 1800,
  Map<String, dynamic>? user,
}) =>
    {
      'access_token': accessToken,
      'token_type': 'bearer',
      'expires_in': expiresIn,
      'user': user ?? _userJson(),
    };

AuthController _buildController({
  required http.Client client,
  required _InMemoryTokenStorage storage,
  String baseUrl = 'https://api.test.intellidesk',
}) {
  final apiClient = ApiClient(baseUrl: baseUrl, httpClient: client);
  final apiService = AuthApiService(apiClient: apiClient);
  final repository = AuthRepository(apiService: apiService, tokenStorage: storage);
  return AuthController(repository: repository);
}

const _testConfig = AppConfig(
  environment: AppEnvironment.development,
  apiBaseUrl: 'https://api.test.intellidesk',
);

void _useTallViewport(WidgetTester tester) {
  tester.view.physicalSize = const Size(1200, 1600);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
}

void main() {
  group('AuthValidators', () {
    test('validates email, full name, and password rules matching backend', () {
      expect(AuthValidators.validateFullName('  '), isNotNull);
      expect(AuthValidators.validateFullName('Alice'), isNull);

      expect(AuthValidators.validateEmail(''), isNotNull);
      expect(AuthValidators.validateEmail('invalid'), isNotNull);
      expect(AuthValidators.validateEmail('alice@example.com'), isNull);

      expect(AuthValidators.validateLoginPassword(''), isNotNull);
      expect(AuthValidators.validateLoginPassword('x'), isNull);

      expect(AuthValidators.validateRegisterPassword('short'), isNotNull);
      expect(AuthValidators.validateRegisterPassword('        '), isNotNull);
      expect(AuthValidators.validateRegisterPassword('StrongPass123!'), isNull);
    });
  });

  group('TokenStorage & AuthRepository session management', () {
    test('saves, expires, and clears session securely', () async {
      final storage = _InMemoryTokenStorage();
      await storage.saveSession(accessToken: 'abc', expiresInSeconds: 1800);
      expect(await storage.readAccessToken(), 'abc');
      expect(await storage.isTokenExpired(), isFalse);

      // Force expiry in the past.
      storage.expiresAt = DateTime.now().toUtc().subtract(const Duration(seconds: 5));
      expect(await storage.isTokenExpired(), isTrue);

      await storage.clear();
      expect(await storage.readAccessToken(), isNull);
      expect(storage.clearCalls, 1);
    });

    test('restores valid session using Bearer token against /api/v1/auth/me', () async {
      final storage = _InMemoryTokenStorage();
      await storage.saveSession(accessToken: 'valid-jwt', expiresInSeconds: 1800);

      String? capturedAuthHeader;
      final client = MockClient((request) async {
        expect(request.url.path, '/api/v1/auth/me');
        capturedAuthHeader = request.headers['authorization'] ?? request.headers['Authorization'];
        return http.Response(jsonEncode(_userJson(fullName: 'Restored User')), 200);
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      expect(capturedAuthHeader, 'Bearer valid-jwt');
      expect(controller.isAuthenticated, isTrue);
      expect(controller.user?.fullName, 'Restored User');
    });

    test('clears expired token without calling /me', () async {
      final storage = _InMemoryTokenStorage();
      storage.token = 'expired-jwt';
      storage.expiresAt = DateTime.now().toUtc().subtract(const Duration(minutes: 5));

      var called = false;
      final client = MockClient((_) async {
        called = true;
        return http.Response('{}', 200);
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      expect(called, isFalse);
      expect(controller.isAuthenticated, isFalse);
      expect(storage.token, isNull);
      expect(storage.clearCalls, 1);
    });

    test('clears token when /me rejects with 401', () async {
      final storage = _InMemoryTokenStorage();
      await storage.saveSession(accessToken: 'invalid-jwt', expiresInSeconds: 1800);

      final client = MockClient((_) async {
        return http.Response(
          jsonEncode({'detail': 'Could not validate credentials.'}),
          401,
        );
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      expect(controller.isAuthenticated, isFalse);
      expect(storage.token, isNull);
    });

    test('reports ConfigurationFailure when API_BASE_URL is empty', () async {
      final apiClient = ApiClient(baseUrl: '', httpClient: MockClient((_) async => http.Response('{}', 200)));
      expect(
        () => apiClient.getJson('/api/v1/auth/me'),
        throwsA(isA<ConfigurationFailure>()),
      );
    });

    test('preserves token on transient network failure during restore', () async {
      final storage = _InMemoryTokenStorage();
      await storage.saveSession(accessToken: 'still-valid', expiresInSeconds: 1800);

      final client = MockClient((_) async {
        throw http.ClientException('connection reset');
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      expect(controller.isAuthenticated, isFalse);
      expect(controller.errorMessage, isNotNull);
      expect(storage.token, 'still-valid');
    });
  });

  group('Authentication UI & Navigation', () {
    testWidgets('validates login fields, toggles password visibility, and logs in',
        (WidgetTester tester) async {
      _useTallViewport(tester);
      final storage = _InMemoryTokenStorage();
      final client = MockClient((request) async {
        expect(request.url.path, '/api/v1/auth/login');
        final payload = jsonDecode(request.body) as Map<String, dynamic>;
        expect(payload['email'], 'alice@example.com');
        expect(payload['password'], 'StrongPass123!');
        return http.Response(jsonEncode(_tokenJson()), 200);
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      await tester.pumpWidget(
        IntelliDeskApp(config: _testConfig, authController: controller),
      );
      await tester.pumpAndSettle();

      // Empty submission shows validation errors.
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pump();
      expect(find.text('Enter your email address.'), findsOneWidget);
      expect(find.text('Enter your password.'), findsOneWidget);

      // Toggle password visibility.
      final toggleBtn = find.byKey(const Key('login_toggle_password'));
      expect(find.byTooltip('Show password'), findsOneWidget);
      await tester.tap(toggleBtn);
      await tester.pump();
      expect(find.byTooltip('Hide password'), findsOneWidget);

      // Enter valid credentials and sign in.
      await tester.enterText(
        find.byKey(const Key('login_email_field')),
        'ALICE@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('login_password_field')),
        'StrongPass123!',
      );
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pumpAndSettle();

      expect(controller.isAuthenticated, isTrue);
      expect(storage.token, 'jwt.test.token');
      expect(find.text('Alice Support'), findsOneWidget);
      expect(find.byKey(const Key('logout_button')), findsOneWidget);

      // Logout clears token and returns to login screen.
      await tester.tap(find.byKey(const Key('logout_button')));
      await tester.pumpAndSettle();

      expect(controller.isAuthenticated, isFalse);
      expect(storage.token, isNull);
      expect(find.text('Sign in to IntelliDesk X'), findsOneWidget);
    });

    testWidgets('shows loading indicator while login request is in flight',
        (WidgetTester tester) async {
      _useTallViewport(tester);
      final completer = Completer<http.Response>();
      final storage = _InMemoryTokenStorage();
      final client = MockClient((_) => completer.future);

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      await tester.pumpWidget(
        IntelliDeskApp(config: _testConfig, authController: controller),
      );
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byKey(const Key('login_email_field')),
        'alice@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('login_password_field')),
        'StrongPass123!',
      );
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      completer.complete(
        http.Response(
          jsonEncode({'detail': 'Incorrect email or password.'}),
          401,
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Incorrect email or password.'), findsOneWidget);
      expect(controller.isAuthenticated, isFalse);
      expect(storage.token, isNull);
    });

    testWidgets('navigates between login and registration and handles register',
        (WidgetTester tester) async {
      _useTallViewport(tester);
      final storage = _InMemoryTokenStorage();
      final client = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/register') {
          return http.Response(
            jsonEncode(_userJson(fullName: 'New User', email: 'new@example.com')),
            201,
          );
        }
        if (request.url.path == '/api/v1/auth/login') {
          return http.Response(
            jsonEncode(
              _tokenJson(
                accessToken: 'new-user-jwt',
                user: _userJson(fullName: 'New User', email: 'new@example.com'),
              ),
            ),
            200,
          );
        }
        return http.Response('{}', 404);
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      await tester.pumpWidget(
        IntelliDeskApp(config: _testConfig, authController: controller),
      );
      await tester.pumpAndSettle();

      // Navigate to register.
      await tester.tap(find.byKey(const Key('go_to_register_button')));
      await tester.pumpAndSettle();
      expect(find.text('Create your account'), findsOneWidget);

      // Navigate back to login.
      await tester.tap(find.byKey(const Key('go_to_login_button')));
      await tester.pumpAndSettle();
      expect(find.text('Sign in to IntelliDesk X'), findsOneWidget);

      // Go to register again, test validation, then succeed.
      await tester.tap(find.byKey(const Key('go_to_register_button')));
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('register_submit_button')));
      await tester.pump();
      expect(find.text('Enter your full name.'), findsOneWidget);
      expect(find.text('Enter your email address.'), findsOneWidget);
      expect(find.text('Enter a password.'), findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('register_name_field')),
        'New User',
      );
      await tester.enterText(
        find.byKey(const Key('register_email_field')),
        'new@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('register_password_field')),
        'StrongPass123!',
      );
      await tester.tap(find.byKey(const Key('register_submit_button')));
      await tester.pumpAndSettle();

      expect(controller.isAuthenticated, isTrue);
      expect(storage.token, 'new-user-jwt');
      expect(find.text('New User'), findsOneWidget);
    });

    testWidgets('protected home route renders LoginScreen when unauthenticated',
        (WidgetTester tester) async {
      _useTallViewport(tester);
      final storage = _InMemoryTokenStorage();
      final controller = _buildController(
        client: MockClient((_) async => http.Response('{}', 401)),
        storage: storage,
      );
      await controller.restoreSession();

      final router = AppRouter(config: _testConfig, authController: controller);
      await tester.pumpWidget(
        AuthScope(
          controller: controller,
          child: MaterialApp(
            initialRoute: AppRoutes.home,
            onGenerateRoute: router.onGenerateRoute,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Sign in to IntelliDesk X'), findsOneWidget);
      expect(find.text('Platform Architecture'), findsNothing);
    });
  });
}
