import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';
import 'package:intellidesk_x/data/services/api_client.dart';
import 'package:intellidesk_x/data/services/auth_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';

class _MemoryTokenStorage implements TokenStorage {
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

class _FakeBackend {
  final Map<String, Map<String, dynamic>> users = {
    'customer@example.com': {
      'id': 1,
      'full_name': 'Alice Customer',
      'email': 'customer@example.com',
      'role': 'customer',
      'is_active': true,
      'is_email_verified': true,
      'created_at': '2026-12-01T00:00:00Z',
      'updated_at': '2026-12-01T00:00:00Z',
    },
    'agent@example.com': {
      'id': 2,
      'full_name': 'Jordan Agent',
      'email': 'agent@example.com',
      'role': 'agent',
      'is_active': true,
      'is_email_verified': true,
      'created_at': '2026-12-01T00:00:00Z',
      'updated_at': '2026-12-01T00:00:00Z',
    },
    'admin@example.com': {
      'id': 3,
      'full_name': 'Maya Admin',
      'email': 'admin@example.com',
      'role': 'admin',
      'is_active': true,
      'is_email_verified': true,
      'created_at': '2026-12-01T00:00:00Z',
      'updated_at': '2026-12-01T00:00:00Z',
    },
  };

  final List<Map<String, dynamic>> tickets = [];
  int _nextTicketId = 501;

  Map<String, dynamic>? _userFromToken(http.Request req) {
    final auth = req.headers['Authorization'] ?? '';
    if (auth == 'Bearer tok-customer') return users['customer@example.com'];
    if (auth == 'Bearer tok-agent') return users['agent@example.com'];
    if (auth == 'Bearer tok-admin') return users['admin@example.com'];
    return null;
  }

  Map<String, dynamic> _summary(List<Map<String, dynamic>> rows) {
    return {
      'total': rows.length,
      'open': rows.where((t) => t['status'] == 'open').length,
      'in_progress': rows.where((t) => t['status'] == 'in_progress').length,
      'resolved': rows.where((t) => t['status'] == 'resolved').length,
      'closed': rows.where((t) => t['status'] == 'closed').length,
    };
  }

  http.Response handle(http.Request req) {
    final path = req.url.path;

    if (path == '/api/v1/auth/login' && req.method == 'POST') {
      final body = jsonDecode(req.body) as Map<String, dynamic>;
      final email = (body['email'] as String).trim().toLowerCase();
      final user = users[email];
      if (user == null) return http.Response('{"detail":"Invalid"}', 401);
      return http.Response(
        jsonEncode({
          'access_token': 'tok-${user['role']}',
          'token_type': 'bearer',
          'expires_in': 1800,
          'user': user,
        }),
        200,
      );
    }

    if (path == '/api/v1/auth/logout' && req.method == 'POST') {
      return http.Response('{"message":"ok"}', 200);
    }

    final actor = _userFromToken(req);
    if (actor == null) {
      return http.Response('{"detail":"Unauthorized"}', 401);
    }

    if (path == '/api/v1/auth/me' && req.method == 'GET') {
      return http.Response(jsonEncode(actor), 200);
    }

    if (path == '/api/v1/tickets/summary' && req.method == 'GET') {
      final visible = actor['role'] == 'customer'
          ? tickets.where((t) => t['created_by_id'] == actor['id']).toList()
          : tickets;
      return http.Response(jsonEncode(_summary(visible)), 200);
    }

    if (path == '/api/v1/tickets' && req.method == 'GET') {
      final visible = actor['role'] == 'customer'
          ? tickets.where((t) => t['created_by_id'] == actor['id']).toList()
          : tickets;
      return http.Response(jsonEncode(visible), 200);
    }

    if (path == '/api/v1/tickets' && req.method == 'POST') {
      final body = jsonDecode(req.body) as Map<String, dynamic>;
      final now = '2027-01-02T10:00:00Z';
      final row = <String, dynamic>{
        'id': _nextTicketId++,
        'subject': body['subject'],
        'description': body['description'],
        'status': 'open',
        'priority': body['priority'],
        'queue': body['queue'],
        'language': 'en',
        'sentiment': null,
        'resolution': null,
        'created_by_id': actor['id'],
        'created_by_name': actor['full_name'],
        'created_by_email': actor['email'],
        'assigned_to_id': null,
        'assigned_to_name': null,
        'incident_id': null,
        'created_at': now,
        'updated_at': now,
      };
      tickets.add(row);
      return http.Response(jsonEncode(row), 201);
    }

    final claimMatch = RegExp(r'^/api/v1/tickets/(\d+)/claim$').firstMatch(path);
    if (claimMatch != null && req.method == 'POST') {
      if (actor['role'] != 'agent') {
        return http.Response('{"detail":"Forbidden"}', 403);
      }
      final id = int.parse(claimMatch.group(1)!);
      final row = tickets.firstWhere((t) => t['id'] == id);
      if (row['assigned_to_id'] != null && row['assigned_to_id'] != actor['id']) {
        return http.Response('{"detail":"Already assigned"}', 409);
      }
      row['assigned_to_id'] = actor['id'];
      row['assigned_to_name'] = actor['full_name'];
      return http.Response(jsonEncode(row), 200);
    }

    final assignMatch = RegExp(r'^/api/v1/tickets/(\d+)/assign$').firstMatch(path);
    if (assignMatch != null && req.method == 'PATCH') {
      if (actor['role'] != 'admin') {
        return http.Response('{"detail":"Forbidden"}', 403);
      }
      final id = int.parse(assignMatch.group(1)!);
      final body = jsonDecode(req.body) as Map<String, dynamic>;
      final assigneeId = body['assigned_to_id'] as int?;
      final row = tickets.firstWhere((t) => t['id'] == id);
      row['assigned_to_id'] = assigneeId;
      row['assigned_to_name'] = assigneeId == 2 ? 'Jordan Agent' : null;
      return http.Response(jsonEncode(row), 200);
    }

    final patchMatch = RegExp(r'^/api/v1/tickets/(\d+)$').firstMatch(path);
    if (patchMatch != null && req.method == 'PATCH') {
      final id = int.parse(patchMatch.group(1)!);
      final row = tickets.firstWhere((t) => t['id'] == id);
      if (actor['role'] == 'customer') {
        return http.Response('{"detail":"Forbidden"}', 403);
      }
      if (actor['role'] == 'agent' && row['assigned_to_id'] != actor['id']) {
        return http.Response('{"detail":"Not assigned to you"}', 403);
      }
      final body = jsonDecode(req.body) as Map<String, dynamic>;
      for (final entry in body.entries) {
        row[entry.key] = entry.value;
      }
      return http.Response(jsonEncode(row), 200);
    }

    if (path == '/api/v1/users' && req.method == 'GET') {
      if (actor['role'] != 'admin') {
        return http.Response('{"detail":"Forbidden"}', 403);
      }
      return http.Response(jsonEncode([users['agent@example.com']]), 200);
    }

    if (path == '/api/v1/incidents/summary' && req.method == 'GET') {
      if (actor['role'] == 'customer') return http.Response('{}', 403);
      return http.Response(
        jsonEncode({
          'total': 0,
          'open': 0,
          'investigating': 0,
          'resolved': 0,
          'closed': 0,
          'by_severity': {
            'low': 0,
            'medium': 0,
            'high': 0,
            'critical': 0,
            'unset': 0,
          },
        }),
        200,
      );
    }

    if (path == '/api/v1/incidents' && req.method == 'GET') {
      if (actor['role'] == 'customer') return http.Response('{}', 403);
      return http.Response('[]', 200);
    }

    if (path == '/api/v1/intelligence/overview' && req.method == 'GET') {
      if (actor['role'] == 'customer') return http.Response('{}', 403);
      return http.Response(
        jsonEncode({
          'models': [],
          'tickets': {
            'total': tickets.length,
            'open': 0,
            'in_progress': 0,
            'resolved': 0,
            'closed': 0,
            'recent_7d_count': tickets.length,
            'unassigned_to_incident_count': tickets.length,
            'resolution_rate_pct': 0,
            'by_queue': [],
            'by_priority': [],
            'by_sentiment': [],
            'by_language': [],
          },
          'incidents': {
            'total': 0,
            'open': 0,
            'investigating': 0,
            'resolved': 0,
            'closed': 0,
            'discovered_cluster_count': 0,
          },
          'knowledge': {
            'total_documents': 0,
            'total_chunks': 0,
            'by_source_type': [],
          },
          'customer_intelligence': {
            'top_customers': [],
            'agent_workload': [],
            'recurring_subjects': [],
          },
          'retrieval_telemetry_available': false,
          'dataset_limitations': [],
        }),
        200,
      );
    }

    return http.Response('{}', 404);
  }
}

const _testConfig = AppConfig(
  environment: AppEnvironment.development,
  apiBaseUrl: 'https://api.test.intellidesk',
);

AuthController _buildController(
  _FakeBackend backend,
  _MemoryTokenStorage storage,
) {
  final apiClient = ApiClient(
    baseUrl: _testConfig.apiBaseUrl,
    httpClient: MockClient((req) async => backend.handle(req)),
  );
  final authApi = AuthApiService(apiClient: apiClient);
  final repo = AuthRepository(apiService: authApi, tokenStorage: storage);
  return AuthController(repository: repo);
}

void main() {
  testWidgets(
    'full E2E flow: customer creates ticket -> agent claims & resolves -> customer sees response',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1080, 1920);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final backend = _FakeBackend();
      final storage = _MemoryTokenStorage();
      final controller = _buildController(backend, storage);
      await controller.restoreSession();

      await tester.pumpWidget(
        IntelliDeskApp(config: _testConfig, authController: controller),
      );
      await tester.pumpAndSettle();

      // 1. Customer logs in and creates a real support ticket.
      await tester.enterText(
        find.byKey(const Key('login_email_field')),
        'customer@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('login_password_field')),
        'Password123!',
      );
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('dashboard_create_ticket_button')));
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byKey(const Key('create_ticket_subject_field')),
        'Cannot export invoice PDF',
      );
      await tester.enterText(
        find.byKey(const Key('create_ticket_description_field')),
        'Download button returns a blank screen.',
      );
      await tester.tap(find.byKey(const Key('create_ticket_submit_button')));
      await tester.pumpAndSettle();

      // Shows actual server-returned ticket ID.
      expect(find.text('Support Ticket Submitted'), findsOneWidget);
      expect(find.text('TICKET #501'), findsOneWidget);
      await tester.tap(find.byKey(const Key('create_ticket_done_button')));
      await tester.pumpAndSettle();

      // Customer sees ticket awaiting response and NO staff controls.
      expect(find.text('Cannot export invoice PDF'), findsOneWidget);
      await tester.tap(find.text('Cannot export invoice PDF'));
      await tester.pumpAndSettle();
      expect(
        find.text('Awaiting response from a support agent.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('claim_ticket_button')), findsNothing);
      expect(find.byKey(const Key('staff_save_update_button')), findsNothing);
      await tester.tap(find.byTooltip('Close'));
      await tester.pumpAndSettle();

      // Sign out customer.
      await tester.tap(find.byKey(const Key('logout_button')));
      await tester.pumpAndSettle();

      // 2. Support agent logs in separately, sees ticket, claims, responds & resolves.
      await tester.enterText(
        find.byKey(const Key('login_email_field')),
        'agent@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('login_password_field')),
        'Password123!',
      );
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pumpAndSettle();

      expect(find.text('Cannot export invoice PDF'), findsOneWidget);
      await tester.tap(find.text('Cannot export invoice PDF'));
      await tester.pumpAndSettle();

      // Customer info visible to staff; claim ticket first.
      expect(find.text('Alice Customer'), findsOneWidget);
      expect(find.text('customer@example.com'), findsOneWidget);
      await tester.tap(find.byKey(const Key('claim_ticket_button')));
      await tester.pumpAndSettle();
      expect(
        find.text('Ticket #501 is now assigned to you.'),
        findsOneWidget,
      );

      // Agent changes status to Resolved and sends response.
      await tester.tap(find.byKey(const Key('staff_status_dropdown')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Resolved').last);
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byKey(const Key('staff_resolution_field')),
        'Regenerated your invoice PDF cache. Please retry download.',
      );
      await tester.tap(find.byKey(const Key('staff_save_update_button')));
      await tester.pumpAndSettle();
      expect(
        find.text('Saved update — status is now Resolved.'),
        findsOneWidget,
      );
      await tester.tap(find.byTooltip('Close'));
      await tester.pumpAndSettle();

      // Sign out agent.
      await tester.tap(find.byKey(const Key('logout_button')));
      await tester.pumpAndSettle();

      // 3. Customer logs in again and sees updated status & official response.
      await tester.enterText(
        find.byKey(const Key('login_email_field')),
        'customer@example.com',
      );
      await tester.enterText(
        find.byKey(const Key('login_password_field')),
        'Password123!',
      );
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Cannot export invoice PDF'));
      await tester.pumpAndSettle();
      expect(
        find.text('Regenerated your invoice PDF cache. Please retry download.'),
        findsOneWidget,
      );
      expect(find.text('Jordan Agent'), findsWidgets);
    },
  );

  testWidgets('admin sees active agent assignment dropdown on ticket detail',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(1080, 1920);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final backend = _FakeBackend();
    backend.tickets.add({
      'id': 777,
      'subject': 'Enterprise SSO request',
      'description': 'Enable SAML metadata.',
      'status': 'open',
      'priority': 'high',
      'queue': 'IT Support',
      'language': 'en',
      'sentiment': null,
      'resolution': null,
      'created_by_id': 1,
      'created_by_name': 'Alice Customer',
      'created_by_email': 'customer@example.com',
      'assigned_to_id': null,
      'assigned_to_name': null,
      'incident_id': null,
      'created_at': '2027-01-02T10:00:00Z',
      'updated_at': '2027-01-02T10:00:00Z',
    });

    final storage = _MemoryTokenStorage();
    final controller = _buildController(backend, storage);
    await controller.restoreSession();

    await tester.pumpWidget(
      IntelliDeskApp(config: _testConfig, authController: controller),
    );
    await tester.pumpAndSettle();

    await tester.enterText(
      find.byKey(const Key('login_email_field')),
      'admin@example.com',
    );
    await tester.enterText(
      find.byKey(const Key('login_password_field')),
      'Password123!',
    );
    await tester.tap(find.byKey(const Key('login_submit_button')));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Enterprise SSO request'));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('assign_agent_dropdown')), findsOneWidget);
    expect(find.byKey(const Key('staff_save_update_button')), findsOneWidget);
  });
}
