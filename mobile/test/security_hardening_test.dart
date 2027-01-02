import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/services/api_client.dart';

void main() {
  group('Mobile API transport & production security', () {
    test('AppConfig requires HTTPS in production', () {
      const prod = AppConfig(
        environment: AppEnvironment.production,
        apiBaseUrl: 'https://api.intellidesk.example',
      );
      expect(prod.isProduction, isTrue);
      expect(prod.requiresHttps, isTrue);
    });

    test('ApiClient rejects HTTP, invalid, and loopback URLs when requireHttps is true', () async {
      final dummyClient = MockClient((_) async => http.Response('{}', 200));

      for (final badUrl in [
        '',
        'not-a-url',
        'http://api.intellidesk.example',
        'https://localhost:8000',
        'https://127.0.0.1:8000',
        'ftp://api.intellidesk.example',
      ]) {
        final apiClient = ApiClient(
          baseUrl: badUrl,
          httpClient: dummyClient,
          requireHttps: true,
        );
        await expectLater(
          () => apiClient.getJson('/health'),
          throwsA(isA<ConfigurationFailure>()),
          reason: 'Expected ConfigurationFailure for "$badUrl"',
        );
      }
    });

    test('ApiClient permits HTTP in dev mode and HTTPS in production mode', () async {
      final mockClient = MockClient((_) async => http.Response('{"status":"ok"}', 200));

      final devClient = ApiClient(
        baseUrl: 'http://10.0.2.2:8000',
        httpClient: mockClient,
        requireHttps: false,
      );
      expect((await devClient.getJson('/health'))['status'], 'ok');

      final prodClient = ApiClient(
        baseUrl: 'https://api.intellidesk.example',
        httpClient: mockClient,
        requireHttps: true,
      );
      expect((await prodClient.getJson('/health'))['status'], 'ok');
    });

    test('ApiClient suppresses internal backend detail on 5xx responses', () async {
      final mockClient = MockClient(
        (_) async => http.Response(
          jsonEncode({'detail': 'psycopg secret_db_password traceback'}),
          500,
        ),
      );
      final apiClient = ApiClient(
        baseUrl: 'https://api.intellidesk.example',
        httpClient: mockClient,
        requireHttps: true,
      );

      await expectLater(
        () => apiClient.getJson('/api/v1/auth/me'),
        throwsA(
          isA<ApiFailure>().having(
            (e) => e.message,
            'message',
            'A server error occurred. Please try again later.',
          ),
        ),
      );
    });

    test('AppConfig and ApiClient default to 90s timeout for cold starts', () {
      const config = AppConfig(
        environment: AppEnvironment.production,
        apiBaseUrl: 'https://api.intellidesk.example',
      );
      expect(config.requestTimeout, const Duration(seconds: 90));
      expect(ApiClient.defaultTimeout, const Duration(seconds: 90));

      final apiClient = ApiClient(
        baseUrl: config.apiBaseUrl,
        httpClient: MockClient((_) async => http.Response('{}', 200)),
        timeout: config.requestTimeout,
        requireHttps: true,
      );
      expect(apiClient.timeout, const Duration(seconds: 90));
    });

    test('ApiClient converts request timeouts into NetworkFailure across methods', () async {
      final slowClient = MockClient(
        (_) => Completer<http.Response>().future,
      );
      final apiClient = ApiClient(
        baseUrl: 'https://api.intellidesk.example',
        httpClient: slowClient,
        timeout: const Duration(milliseconds: 25),
        requireHttps: true,
      );

      await expectLater(
        () => apiClient.getJson('/api/v1/auth/me', bearerToken: 'tok'),
        throwsA(isA<NetworkFailure>()),
      );
      await expectLater(
        () => apiClient.getJsonList('/api/v1/tickets', bearerToken: 'tok'),
        throwsA(isA<NetworkFailure>()),
      );
      await expectLater(
        () => apiClient.postJson(
          '/api/v1/auth/login',
          body: const {'email': 'a@example.com', 'password': 'Password123!'},
        ),
        throwsA(isA<NetworkFailure>()),
      );
    });

    test('Android main manifest declares INTERNET permission and disables cleartext/backup', () {
      final manifest = File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
      expect(manifest, contains('android.permission.INTERNET'));
      expect(manifest, contains('android:usesCleartextTraffic="false"'));
      expect(manifest, contains('android:allowBackup="false"'));
    });
  });
}
