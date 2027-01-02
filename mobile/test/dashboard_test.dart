import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/app.dart';
import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/data/models/incident_models.dart';
import 'package:intellidesk_x/data/models/intelligence_models.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/data/repositories/auth_repository.dart';
import 'package:intellidesk_x/data/services/api_client.dart';
import 'package:intellidesk_x/data/services/auth_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';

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
  String fullName = 'Maya Admin',
  String email = 'maya@intellidesk.example',
  String role = 'admin',
  bool isEmailVerified = true,
}) =>
    {
      'id': id,
      'full_name': fullName,
      'email': email,
      'role': role,
      'is_active': true,
      'is_email_verified': isEmailVerified,
      'created_at': '2026-12-01T10:00:00Z',
      'updated_at': '2026-12-20T10:00:00Z',
    };

Map<String, dynamic> _ticketSummaryJson({
  int total = 12,
  int open = 5,
  int inProgress = 3,
  int resolved = 3,
  int closed = 1,
}) =>
    {
      'total': total,
      'open': open,
      'in_progress': inProgress,
      'resolved': resolved,
      'closed': closed,
    };

List<Map<String, dynamic>> _ticketsListJson() => [
      {
        'id': 101,
        'subject': 'SSO login redirect loop',
        'description': 'Users redirected repeatedly after IdP callback.',
        'status': 'open',
        'priority': 'urgent',
        'queue': 'Technical Support',
        'language': 'en',
        'sentiment': 'negative',
        'resolution': null,
        'created_by_id': 9,
        'assigned_to_id': 2,
        'incident_id': 4,
        'created_at': '2026-12-30T09:00:00Z',
        'updated_at': '2026-12-31T08:00:00Z',
      },
      {
        'id': 102,
        'subject': 'Invoice PDF download blank',
        'description': 'December billing PDF shows blank page.',
        'status': 'resolved',
        'priority': 'low',
        'queue': 'Billing and Payments',
        'language': 'en',
        'sentiment': 'neutral',
        'resolution': 'Regenerated PDF cache.',
        'created_by_id': 10,
        'assigned_to_id': 2,
        'incident_id': null,
        'created_at': '2026-12-28T14:00:00Z',
        'updated_at': '2026-12-29T16:00:00Z',
      },
    ];

Map<String, dynamic> _incidentSummaryJson({
  int total = 3,
  int open = 1,
  int investigating = 1,
  int resolved = 1,
  int closed = 0,
}) =>
    {
      'total': total,
      'open': open,
      'investigating': investigating,
      'resolved': resolved,
      'closed': closed,
      'by_severity': {
        'low': 0,
        'medium': 1,
        'high': 1,
        'critical': 1,
        'unset': 0,
      },
    };

List<Map<String, dynamic>> _incidentsListJson() => [
      {
        'id': 4,
        'title': 'Identity Provider Latency Spike',
        'description': 'Elevated OAuth callback timeouts across EU region.',
        'status': 'investigating',
        'severity': 'critical',
        'cluster_label': 2,
        'first_seen_at': '2026-12-31T07:00:00Z',
        'last_seen_at': '2026-12-31T09:30:00Z',
        'created_at': '2026-12-31T07:05:00Z',
        'updated_at': '2026-12-31T09:30:00Z',
      },
    ];

Map<String, dynamic> _intelligenceOverviewJson() => {
      'models': [
        {
          'key': 'queue_classifier',
          'name': 'Queue Classification',
          'task': 'ticket_routing',
          'model_name': 'queue_tfidf_linear_svc_balanced',
          'available': true,
          'confidence_supported': false,
          'status_detail': 'Model artifact loaded successfully.',
          'notes': null,
        },
        {
          'key': 'rag_llm',
          'name': 'RAG Answer Generation',
          'task': 'answer_generation',
          'model_name': 'OpenAI-compatible LLM',
          'available': false,
          'confidence_supported': false,
          'status_detail': 'LLM_API_KEY is not configured.',
          'notes': null,
        },
      ],
      'tickets': {
        'total': 12,
        'open': 5,
        'in_progress': 3,
        'resolved': 3,
        'closed': 1,
        'recent_7d_count': 6,
        'unassigned_to_incident_count': 8,
        'resolution_rate_pct': 33.3,
        'by_queue': [
          {'label': 'Technical Support', 'count': 7},
          {'label': 'Billing and Payments', 'count': 5},
        ],
        'by_priority': [],
        'by_sentiment': [],
        'by_language': [],
      },
      'incidents': {
        'total': 3,
        'open': 1,
        'investigating': 1,
        'resolved': 1,
        'closed': 0,
        'discovered_cluster_count': 2,
      },
      'knowledge': {
        'total_documents': 4,
        'total_chunks': 18,
        'by_source_type': [
          {'label': 'knowledge_document', 'count': 18},
        ],
      },
      'customer_intelligence': {
        'top_customers': [],
        'agent_workload': [],
        'recurring_subjects': [],
      },
      'retrieval_telemetry_available': false,
      'dataset_limitations': ['LinearSVC does not emit calibrated probabilities.'],
    };

const _config = AppConfig(
  environment: AppEnvironment.staging,
  apiBaseUrl: 'https://api.test.intellidesk',
);

AuthController _buildController({
  required http.Client client,
  required _InMemoryTokenStorage storage,
}) {
  final apiClient = ApiClient(
    baseUrl: _config.apiBaseUrl,
    httpClient: client,
  );
  final authApi = AuthApiService(apiClient: apiClient);
  final repo = AuthRepository(apiService: authApi, tokenStorage: storage);
  return AuthController(repository: repo);
}

void main() {
  group('Dashboard model parsing', () {
    test('parses valid backend payloads and rejects malformed payloads', () {
      final summary = TicketSummary.fromJson(_ticketSummaryJson());
      expect(summary.total, 12);
      expect(summary.resolutionRatePct, closeTo(33.33, 0.1));

      final ticket = TicketItem.fromJson(_ticketsListJson().first);
      expect(ticket.id, 101);
      expect(ticket.displayPriority, 'Urgent');

      final incident = IncidentItem.fromJson(_incidentsListJson().first);
      expect(incident.id, 4);
      expect(incident.displaySeverity, 'Critical');

      final overview =
          IntelligenceOverview.fromJson(_intelligenceOverviewJson());
      expect(overview.availableModelsCount, 1);
      expect(overview.models.length, 2);

      expect(
        () => TicketSummary.fromJson({'total': 'bad'}),
        throwsFormatException,
      );
      expect(
        () => IncidentSummary.fromJson({'total': 1}),
        throwsFormatException,
      );
      expect(
        () => IntelligenceOverview.fromJson({
          ..._intelligenceOverviewJson(),
          'knowledge': {'total_documents': 'bad', 'total_chunks': 1},
        }),
        throwsFormatException,
      );
    });
  });

  group('Authenticated AppShell & Dashboard', () {
    testWidgets(
      'staff dashboard loads real backend data, sends Bearer token, and navigates all 5 tabs on compact width',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(390, 900);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);

        final storage = _InMemoryTokenStorage();
        await storage.saveSession(
          accessToken: 'staff-jwt-token',
          expiresInSeconds: 1800,
        );
        final capturedAuthHeaders = <String, String?>{};
        var logoutCalled = false;

        final client = MockClient((request) async {
          capturedAuthHeaders[request.url.path] =
              request.headers['Authorization'];
          switch (request.url.path) {
            case '/api/v1/auth/me':
              return http.Response(jsonEncode(_userJson()), 200);
            case '/api/v1/auth/logout':
              logoutCalled = true;
              return http.Response(jsonEncode({'message': 'ok'}), 200);
            case '/api/v1/tickets/summary':
              return http.Response(jsonEncode(_ticketSummaryJson()), 200);
            case '/api/v1/tickets':
              return http.Response(jsonEncode(_ticketsListJson()), 200);
            case '/api/v1/incidents/summary':
              return http.Response(jsonEncode(_incidentSummaryJson()), 200);
            case '/api/v1/incidents':
              return http.Response(jsonEncode(_incidentsListJson()), 200);
            case '/api/v1/intelligence/overview':
              return http.Response(
                jsonEncode(_intelligenceOverviewJson()),
                200,
              );
            default:
              return http.Response('{}', 404);
          }
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        await tester.pumpWidget(
          IntelliDeskApp(config: _config, authController: controller),
        );
        await tester.pumpAndSettle();

        // Real user and KPI data rendered.
        expect(find.text('Maya Admin'), findsOneWidget);
        expect(find.text('12'), findsOneWidget);
        expect(find.text('1/2'), findsOneWidget);
        expect(find.text('SSO login redirect loop'), findsOneWidget);

        // Bearer token sent on all dashboard calls.
        expect(
          capturedAuthHeaders['/api/v1/tickets/summary'],
          'Bearer staff-jwt-token',
        );
        expect(
          capturedAuthHeaders['/api/v1/incidents/summary'],
          'Bearer staff-jwt-token',
        );
        expect(
          capturedAuthHeaders['/api/v1/intelligence/overview'],
          'Bearer staff-jwt-token',
        );

        // Bottom NavigationBar has all 5 destinations.
        expect(find.byType(NavigationBar), findsOneWidget);

        // Tickets tab + search + status filter chip + detail bottom sheet.
        await tester.tap(find.text('Tickets').last);
        await tester.pumpAndSettle();
        expect(find.text('Support Tickets'), findsOneWidget);
        expect(find.text('Invoice PDF download blank'), findsOneWidget);

        // Local search over real loaded tickets.
        await tester.enterText(
          find.byKey(const Key('tickets_search_field')),
          'SSO',
        );
        await tester.pumpAndSettle();
        expect(find.text('SSO login redirect loop'), findsOneWidget);
        expect(find.text('Invoice PDF download blank'), findsNothing);
        await tester.tap(find.byTooltip('Clear search'));
        await tester.pumpAndSettle();
        expect(find.text('Invoice PDF download blank'), findsOneWidget);

        // Status filter chip.
        final resolvedChip = find.widgetWithText(ChoiceChip, 'Resolved');
        await tester.ensureVisible(resolvedChip);
        await tester.pumpAndSettle();
        await tester.tap(resolvedChip);
        await tester.pumpAndSettle();
        expect(find.text('Invoice PDF download blank'), findsOneWidget);
        expect(find.text('SSO login redirect loop'), findsNothing);

        // Open ticket detail bottom sheet.
        await tester.tap(find.text('Invoice PDF download blank'));
        await tester.pumpAndSettle();
        expect(find.text('Regenerated PDF cache.'), findsOneWidget);
        await tester.tap(find.byTooltip('Close'));
        await tester.pumpAndSettle();

        // Incidents tab + detail bottom sheet.
        await tester.tap(find.text('Incidents').last);
        await tester.pumpAndSettle();
        expect(find.text('Identity Provider Latency Spike'), findsWidgets);
        await tester.tap(find.text('Identity Provider Latency Spike').first);
        await tester.pumpAndSettle();
        expect(find.text('DBSCAN Cluster 2'), findsOneWidget);
        await tester.tap(find.byTooltip('Close'));
        await tester.pumpAndSettle();

        // AI Intelligence tab.
        await tester.tap(find.text('AI').last);
        await tester.pumpAndSettle();
        expect(find.text('Queue Classification'), findsOneWidget);
        expect(find.text('RAG Answer Generation'), findsOneWidget);
        expect(find.text('Available'), findsOneWidget);
        expect(find.text('Unavailable'), findsOneWidget);
        expect(find.text('DBSCAN Clusters'), findsOneWidget);
        expect(find.text('Unlinked Tickets'), findsOneWidget);
        expect(find.text('No probabilities'), findsOneWidget);

        // Profile tab + logout revokes session & clears storage.
        await tester.tap(find.text('Profile').last);
        await tester.pumpAndSettle();
        expect(find.text('maya@intellidesk.example'), findsOneWidget);
        await tester.tap(find.byKey(const Key('profile_logout_button')));
        await tester.pumpAndSettle();

        expect(logoutCalled, isTrue);
        expect(storage.token, isNull);
        expect(controller.isAuthenticated, isFalse);
        expect(find.text('Sign in to IntelliDesk X'), findsOneWidget);
      },
    );

    testWidgets(
      'expanded layout renders persistent obsidian sidebar with all 5 destinations',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(1280, 900);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);

        final storage = _InMemoryTokenStorage();
        await storage.saveSession(
          accessToken: 'desktop-jwt',
          expiresInSeconds: 1800,
        );
        final client = MockClient((request) async {
          switch (request.url.path) {
            case '/api/v1/auth/me':
              return http.Response(jsonEncode(_userJson()), 200);
            case '/api/v1/tickets/summary':
              return http.Response(jsonEncode(_ticketSummaryJson()), 200);
            case '/api/v1/tickets':
              return http.Response(jsonEncode(_ticketsListJson()), 200);
            case '/api/v1/incidents/summary':
              return http.Response(jsonEncode(_incidentSummaryJson()), 200);
            case '/api/v1/incidents':
              return http.Response(jsonEncode(_incidentsListJson()), 200);
            case '/api/v1/intelligence/overview':
              return http.Response(
                jsonEncode(_intelligenceOverviewJson()),
                200,
              );
            default:
              return http.Response('{}', 404);
          }
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        await tester.pumpWidget(
          IntelliDeskApp(config: _config, authController: controller),
        );
        await tester.pumpAndSettle();

        expect(find.byType(NavigationBar), findsNothing);
        expect(find.text('AI Intelligence'), findsOneWidget);
        expect(find.text('Profile'), findsOneWidget);
        expect(find.text('Identity Provider Latency Spike'), findsOneWidget);
      },
    );

    testWidgets(
      'customer role skips staff-only endpoints and displays RBAC notices',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(390, 900);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);

        final storage = _InMemoryTokenStorage();
        await storage.saveSession(
          accessToken: 'customer-jwt',
          expiresInSeconds: 1800,
        );
        final requestedPaths = <String>[];

        final client = MockClient((request) async {
          requestedPaths.add(request.url.path);
          switch (request.url.path) {
            case '/api/v1/auth/me':
              return http.Response(
                jsonEncode(_userJson(fullName: 'Sam Customer', role: 'customer')),
                200,
              );
            case '/api/v1/tickets/summary':
              return http.Response(
                jsonEncode(
                  _ticketSummaryJson(
                    total: 0,
                    open: 0,
                    inProgress: 0,
                    resolved: 0,
                    closed: 0,
                  ),
                ),
                200,
              );
            case '/api/v1/tickets':
              return http.Response(jsonEncode([]), 200);
            default:
              return http.Response('{}', 403);
          }
        });

        final controller = _buildController(client: client, storage: storage);
        await controller.restoreSession();

        await tester.pumpWidget(
          IntelliDeskApp(config: _config, authController: controller),
        );
        await tester.pumpAndSettle();

        expect(requestedPaths, isNot(contains('/api/v1/incidents/summary')));
        expect(requestedPaths, isNot(contains('/api/v1/incidents')));
        expect(
          requestedPaths,
          isNot(contains('/api/v1/intelligence/overview')),
        );
        expect(find.text('No tickets yet'), findsOneWidget);

        // Staff-only tabs show honest RBAC messages.
        await tester.tap(find.text('Incidents').last);
        await tester.pumpAndSettle();
        expect(find.text('Staff access required'), findsOneWidget);

        await tester.tap(find.text('AI').last);
        await tester.pumpAndSettle();
        expect(find.text('Staff access required'), findsOneWidget);
      },
    );

    testWidgets('shows loading, error with retry, and unauthorized banner states',
        (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1200, 1200);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final storage = _InMemoryTokenStorage();
      await storage.saveSession(
        accessToken: 'flaky-jwt',
        expiresInSeconds: 1800,
      );
      final gate = Completer<http.Response>();
      var failMode = true;
      var return401 = false;

      final client = MockClient((request) async {
        if (request.url.path == '/api/v1/auth/me') {
          return http.Response(jsonEncode(_userJson()), 200);
        }
        if (request.url.path == '/api/v1/auth/logout') {
          return http.Response(jsonEncode({'message': 'ok'}), 200);
        }
        if (request.url.path == '/api/v1/tickets/summary') {
          if (!gate.isCompleted) return gate.future;
          if (return401) {
            return http.Response(jsonEncode({'detail': 'Token expired.'}), 401);
          }
          if (failMode) {
            return http.Response(jsonEncode({'detail': 'db down'}), 500);
          }
          return http.Response(jsonEncode(_ticketSummaryJson()), 200);
        }
        if (request.url.path == '/api/v1/tickets') {
          return http.Response(jsonEncode(_ticketsListJson()), 200);
        }
        if (request.url.path == '/api/v1/incidents/summary') {
          return http.Response(jsonEncode(_incidentSummaryJson()), 200);
        }
        if (request.url.path == '/api/v1/incidents') {
          return http.Response(jsonEncode(_incidentsListJson()), 200);
        }
        if (request.url.path == '/api/v1/intelligence/overview') {
          return http.Response(jsonEncode(_intelligenceOverviewJson()), 200);
        }
        return http.Response('{}', 404);
      });

      final controller = _buildController(client: client, storage: storage);
      await controller.restoreSession();

      await tester.pumpWidget(
        IntelliDeskApp(config: _config, authController: controller),
      );
      await tester.pump();

      // Loading state.
      expect(find.text('Loading ticket metrics…'), findsOneWidget);

      // Complete with 500 -> safe error card with Retry.
      gate.complete(http.Response(jsonEncode({'detail': 'secret db error'}), 500));
      await tester.pumpAndSettle();
      expect(find.text('Ticket metrics unavailable'), findsOneWidget);
      expect(find.text('secret db error'), findsNothing);

      // Retry succeeds with real data.
      failMode = false;
      await tester.tap(find.text('Retry').first);
      await tester.pumpAndSettle();
      expect(find.text('12'), findsOneWidget);

      // Subsequent 401 displays unauthorized banner with sign-in-again button.
      return401 = true;
      await tester.tap(find.byKey(const Key('shell_refresh_button')));
      await tester.pumpAndSettle();
      expect(find.text('Session expired or unauthorized'), findsOneWidget);

      await tester.tap(find.byKey(const Key('unauthorized_sign_in_button')));
      await tester.pumpAndSettle();
      expect(controller.isAuthenticated, isFalse);
      expect(storage.token, isNull);
    });
  });
}
