import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';
import 'package:intellidesk_x/data/services/api_client.dart';
import 'package:intellidesk_x/data/services/auth_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';
import 'package:intellidesk_x/features/authentication/utils/reset_link_parser.dart';

class _InMemoryTokenStorage implements TokenStorage {
  String? token;
  DateTime? expiresAt;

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
    token = null;
    expiresAt = null;
  }
}

Map<String, dynamic> _registerJson({
  required bool requiresVerification,
  bool isVerified = false,
  String email = 'verify@example.com',
  int? cooldown = 30,
}) =>
    {
      'id': 7,
      'full_name': 'Verify User',
      'email': email,
      'role': 'customer',
      'is_active': true,
      'is_email_verified': isVerified,
      'email_verified_at': isVerified ? '2026-12-29T12:00:00Z' : null,
      'created_at': '2026-12-29T12:00:00Z',
      'updated_at': '2026-12-29T12:00:00Z',
      'requires_email_verification': requiresVerification,
      'message': requiresVerification
          ? 'Account created. Please check your email for the 6-digit verification code.'
          : 'Account created successfully.',
      'resend_cooldown_seconds': requiresVerification ? cooldown : null,
    };

Map<String, dynamic> _tokenJson({String email = 'verify@example.com'}) => {
      'access_token': 'verified-jwt-token',
      'token_type': 'bearer',
      'expires_in': 1800,
      'user': {
        'id': 7,
        'full_name': 'Verify User',
        'email': email,
        'role': 'customer',
        'is_active': true,
        'is_email_verified': true,
        'email_verified_at': '2026-12-29T12:00:00Z',
        'created_at': '2026-12-29T12:00:00Z',
        'updated_at': '2026-12-29T12:00:00Z',
      },
    };

AuthController _buildController({
  required http.Client client,
  required _InMemoryTokenStorage storage,
}) {
  final apiClient = ApiClient(
    baseUrl: 'https://api.test.intellidesk',
    httpClient: client,
  );
  final apiService = AuthApiService(apiClient: apiClient);
  final repository =
      AuthRepository(apiService: apiService, tokenStorage: storage);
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
  group('Reset link parser & validators', () {
    test('extracts token from raw string, HTTPS URL, and deep link', () {
      expect(
        extractResetToken('  abc123def456ghi789  '),
        'abc123def456ghi789',
      );
      expect(
        extractResetToken(
          'https://app.intellidesk.test/reset-password?token=web_token_1234567890',
        ),
        'web_token_1234567890',
      );
      expect(
        extractResetToken(
          'intellideskx://reset-password?token=deep_token_1234567890',
        ),
        'deep_token_1234567890',
      );
      expect(extractResetToken('https://app.intellidesk.test/reset-password'), isNull);
      expect(extractResetToken('   '), isNull);
      expect(extractResetToken('invalid token with spaces'), isNull);
    });

    test('validates OTP, reset token, and confirm password rules', () {
      expect(AuthValidators.validateOtpCode('12345'), isNotNull);
      expect(AuthValidators.validateOtpCode('12ab56'), isNotNull);
      expect(AuthValidators.validateOtpCode('482910'), isNull);

      expect(AuthValidators.validateResetToken('short'), isNotNull);
      expect(AuthValidators.validateResetToken('valid_token_1234567890'), isNull);
      expect(
        AuthValidators.validateResetToken(
          'https://host/reset-password?token=valid_token_1234567890',
        ),
        isNull,
      );

      expect(
        AuthValidators.validateConfirmPassword('', 'StrongPass123!'),
        isNotNull,
      );
      expect(
        AuthValidators.validateConfirmPassword('Mismatch123!', 'StrongPass123!'),
        isNotNull,
      );
      expect(
        AuthValidators.validateConfirmPassword(
          'StrongPass123!',
          'StrongPass123!',
        ),
        isNull,
      );
    });
  });

  group('Registration & OTP Verification flows', () {
    testWidgets(
      'navigates to VerifyEmailScreen without auto-login when verification required',
      (WidgetTester tester) async {
        _useTallViewport(tester);
        final storage = _InMemoryTokenStorage();
        var loginCalled = false;
        final client = MockClient((request) async {
          if (request.url.path == '/api/v1/auth/register') {
            return http.Response(
              jsonEncode(_registerJson(requiresVerification: true)),
              201,
            );
          }
          if (request.url.path == '/api/v1/auth/login') {
            loginCalled = true;
          }
          return http.Response('{}', 404);
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        await tester.pumpWidget(
          IntelliDeskApp(config: _testConfig, authController: controller),
        );
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('go_to_register_button')));
        await tester.pumpAndSettle();

        await tester.enterText(
          find.byKey(const Key('register_name_field')),
          'Verify User',
        );
        await tester.enterText(
          find.byKey(const Key('register_email_field')),
          'verify@example.com',
        );
        await tester.enterText(
          find.byKey(const Key('register_password_field')),
          'StrongPass123!',
        );
        await tester.tap(find.byKey(const Key('register_submit_button')));
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 350));

        expect(find.text('Verify your email'), findsOneWidget);
        expect(find.text('Resend code in 30s'), findsOneWidget);
        expect(loginCalled, isFalse);
        expect(controller.isAuthenticated, isFalse);
        expect(storage.token, isNull);
      },
    );

    testWidgets(
      'handles invalid OTP, valid OTP verification, and redirects to login',
      (WidgetTester tester) async {
        _useTallViewport(tester);
        final storage = _InMemoryTokenStorage();
        var attempts = 0;
        final client = MockClient((request) async {
          if (request.url.path == '/api/v1/auth/verify-email') {
            attempts += 1;
            final payload = jsonDecode(request.body) as Map<String, dynamic>;
            if (payload['otp_code'] != '482910') {
              return http.Response(
                jsonEncode({
                  'detail': 'Invalid verification code. 4 attempt(s) remaining.',
                }),
                400,
              );
            }
            return http.Response(
              jsonEncode({
                'message': 'Email address verified successfully.',
                'email': 'verify@example.com',
                'is_email_verified': true,
                'email_verified_at': '2026-12-29T12:05:00Z',
              }),
              200,
            );
          }
          return http.Response('{}', 404);
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        final router = AppRouter(config: _testConfig, authController: controller);
        await tester.pumpWidget(
          AuthScope(
            controller: controller,
            child: MaterialApp(
              initialRoute: AppRoutes.verifyEmail,
              onGenerateRoute: router.onGenerateRoute,
            ),
          ),
        );
        await tester.pumpAndSettle();

        // Client validation blocks short OTP.
        await tester.enterText(
          find.byKey(const Key('verify_email_field')),
          'verify@example.com',
        );
        await tester.enterText(find.byKey(const Key('verify_otp_field')), '123');
        await tester.tap(find.byKey(const Key('verify_submit_button')));
        await tester.pump();
        expect(find.text('Enter the 6-digit verification code.'), findsOneWidget);
        expect(attempts, 0);

        // Wrong 6-digit OTP displays backend error.
        await tester.enterText(
          find.byKey(const Key('verify_otp_field')),
          '111111',
        );
        await tester.tap(find.byKey(const Key('verify_submit_button')));
        await tester.pumpAndSettle();
        expect(
          find.text('Invalid verification code. 4 attempt(s) remaining.'),
          findsOneWidget,
        );

        // Valid OTP redirects back to login with success notice.
        await tester.enterText(
          find.byKey(const Key('verify_otp_field')),
          '482910',
        );
        await tester.tap(find.byKey(const Key('verify_submit_button')));
        await tester.pumpAndSettle();
        expect(find.text('Sign in to IntelliDesk X'), findsOneWidget);
        expect(
          find.text(
            'Your email address has been verified. You can now sign in.',
          ),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      'resend OTP enforces 30-second countdown and handles 429 Retry-After',
      (WidgetTester tester) async {
        _useTallViewport(tester);
        final storage = _InMemoryTokenStorage();
        var callCount = 0;
        final client = MockClient((request) async {
          if (request.url.path == '/api/v1/auth/resend-verification-otp') {
            callCount += 1;
            if (callCount == 1) {
              return http.Response(
                jsonEncode({
                  'detail': 'Please wait 12 seconds before requesting a new code.',
                }),
                429,
                headers: {'retry-after': '12'},
              );
            }
            return http.Response(
              jsonEncode({
                'message':
                    'If the account requires verification, a new 6-digit code has been sent.',
                'resend_cooldown_seconds': 30,
              }),
              200,
            );
          }
          return http.Response('{}', 404);
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        final router = AppRouter(config: _testConfig, authController: controller);
        await tester.pumpWidget(
          AuthScope(
            controller: controller,
            child: MaterialApp(
              initialRoute: AppRoutes.verifyEmail,
              onGenerateRoute: router.onGenerateRoute,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.enterText(
          find.byKey(const Key('verify_email_field')),
          'verify@example.com',
        );
        await tester.tap(find.byKey(const Key('resend_otp_button')));
        await tester.pump();

        expect(find.text('Resend code in 12s'), findsOneWidget);
        await tester.pump(const Duration(seconds: 12));
        expect(find.text('Resend verification code'), findsOneWidget);

        await tester.tap(find.byKey(const Key('resend_otp_button')));
        await tester.pump();
        expect(find.text('Resend code in 30s'), findsOneWidget);
        await tester.pump(const Duration(seconds: 30));
        expect(find.text('Resend verification code'), findsOneWidget);
      },
    );

    testWidgets(
      'unverified login (403 email_not_verified) navigates to VerifyEmailScreen',
      (WidgetTester tester) async {
        _useTallViewport(tester);
        final storage = _InMemoryTokenStorage();
        final client = MockClient((request) async {
          if (request.url.path == '/api/v1/auth/login') {
            return http.Response(
              jsonEncode({
                'detail': 'Email address is not verified.',
                'code': 'email_not_verified',
              }),
              403,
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

        await tester.enterText(
          find.byKey(const Key('login_email_field')),
          'unverified@example.com',
        );
        await tester.enterText(
          find.byKey(const Key('login_password_field')),
          'StrongPass123!',
        );
        await tester.tap(find.byKey(const Key('login_submit_button')));
        await tester.pumpAndSettle();

        expect(find.text('Email address is not verified.'), findsOneWidget);
        await tester.tap(find.byKey(const Key('login_verify_email_button')));
        await tester.pumpAndSettle();

        expect(find.text('Verify your email'), findsOneWidget);
        expect(find.text('unverified@example.com'), findsOneWidget);
      },
    );
  });

  group('Forgot Password & Reset Password flows', () {
    testWidgets(
      'forgot password displays generic success response without leaking account existence',
      (WidgetTester tester) async {
        _useTallViewport(tester);
        final storage = _InMemoryTokenStorage();
        final client = MockClient((request) async {
          if (request.url.path == '/api/v1/auth/forgot-password') {
            return http.Response(
              jsonEncode({
                'message':
                    'If an account exists for that email address, a password reset link has been sent.',
              }),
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

        await tester.tap(find.byKey(const Key('go_to_forgot_password_button')));
        await tester.pumpAndSettle();

        await tester.enterText(
          find.byKey(const Key('forgot_email_field')),
          'unknown@example.com',
        );
        await tester.tap(find.byKey(const Key('forgot_submit_button')));
        await tester.pumpAndSettle();

        expect(
          find.text(
            'If an account exists for that email address, a password reset link has been sent.',
          ),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      'reset password parses deep-link token, handles error, and succeeds to login',
      (WidgetTester tester) async {
        _useTallViewport(tester);
        final storage = _InMemoryTokenStorage();
        var shouldFail = true;
        String? capturedToken;
        final client = MockClient((request) async {
          if (request.url.path == '/api/v1/auth/reset-password') {
            final payload = jsonDecode(request.body) as Map<String, dynamic>;
            capturedToken = payload['token'] as String?;
            if (shouldFail) {
              return http.Response(
                jsonEncode({
                  'detail': 'Invalid or expired password reset token.',
                }),
                400,
              );
            }
            return http.Response(
              jsonEncode({
                'message':
                    'Password has been reset successfully. You can now sign in with your new password.',
              }),
              200,
            );
          }
          return http.Response('{}', 404);
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        final router = AppRouter(config: _testConfig, authController: controller);
        await tester.pumpWidget(
          AuthScope(
            controller: controller,
            child: MaterialApp(
              initialRoute: '/reset-password?token=deep_link_token_123456',
              onGenerateRoute: router.onGenerateRoute,
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('deep_link_token_123456'), findsOneWidget);

        // Password mismatch validation.
        await tester.enterText(
          find.byKey(const Key('reset_new_password_field')),
          'NewStrongPass456!',
        );
        await tester.enterText(
          find.byKey(const Key('reset_confirm_password_field')),
          'DifferentPass456!',
        );
        await tester.tap(find.byKey(const Key('reset_submit_button')));
        await tester.pump();
        expect(find.text('Passwords do not match.'), findsOneWidget);

        // Fix confirm password, hit invalid/expired API error.
        await tester.enterText(
          find.byKey(const Key('reset_confirm_password_field')),
          'NewStrongPass456!',
        );
        await tester.tap(find.byKey(const Key('reset_submit_button')));
        await tester.pumpAndSettle();
        expect(capturedToken, 'deep_link_token_123456');
        expect(
          find.text('Invalid or expired password reset token.'),
          findsOneWidget,
        );

        // Retry with full pasted URL and succeed -> navigates to login.
        shouldFail = false;
        await tester.enterText(
          find.byKey(const Key('reset_token_field')),
          'https://app.intellidesk.test/reset-password?token=pasted_url_token_987654',
        );
        await tester.tap(find.byKey(const Key('reset_submit_button')));
        await tester.pumpAndSettle();

        expect(capturedToken, 'pasted_url_token_987654');
        expect(find.text('Sign in to IntelliDesk X'), findsOneWidget);
        expect(
          find.text(
            'Your password has been reset successfully. Sign in with your new password.',
          ),
          findsOneWidget,
        );
      },
    );

    testWidgets('verification disabled registration still auto-logs in',
        (WidgetTester tester) async {
      _useTallViewport(tester);
      final storage = _InMemoryTokenStorage();
      final client = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/register') {
          return http.Response(
            jsonEncode(
              _registerJson(requiresVerification: false, isVerified: true),
            ),
            201,
          );
        }
        if (request.url.path == '/api/v1/auth/login') {
          return http.Response(jsonEncode(_tokenJson()), 200);
        }
        return http.Response('{}', 404);
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      await tester.pumpWidget(
        IntelliDeskApp(config: _testConfig, authController: controller),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('go_to_register_button')));
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byKey(const Key('register_name_field')),
        'Verify User',
      );
      await tester.enterText(
        find.byKey(const Key('register_email_field')),
        'verify@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('register_password_field')),
        'StrongPass123!',
      );
      await tester.tap(find.byKey(const Key('register_submit_button')));
      await tester.pumpAndSettle();

      expect(controller.isAuthenticated, isTrue);
      expect(storage.token, 'verified-jwt-token');
    });
  });
}
