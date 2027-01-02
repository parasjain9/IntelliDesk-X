import 'package:intellidesk_x/data/models/incident_models.dart';
import 'package:intellidesk_x/data/models/intelligence_models.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/data/services/api_client.dart';

/// Direct wrapper around verified FastAPI dashboard, ticket, incident, and intelligence routes.
class DashboardApiService {
  const DashboardApiService({required this._apiClient});

  static const String ticketSummaryPath = '/api/v1/tickets/summary';
  static const String ticketsPath = '/api/v1/tickets';
  static const String incidentSummaryPath = '/api/v1/incidents/summary';
  static const String incidentsPath = '/api/v1/incidents';
  static const String intelligenceOverviewPath = '/api/v1/intelligence/overview';
  static const String usersPath = '/api/v1/users';

  final ApiClient _apiClient;

  Future<TicketSummary> getTicketSummary(String accessToken) async {
    final json = await _apiClient.getJson(
      ticketSummaryPath,
      bearerToken: accessToken,
    );
    return TicketSummary.fromJson(json);
  }

  Future<List<TicketItem>> getTickets(
    String accessToken, {
    int limit = 20,
    int skip = 0,
  }) async {
    final list = await _apiClient.getJsonList(
      '$ticketsPath?skip=$skip&limit=$limit',
      bearerToken: accessToken,
    );
    return list
        .map((item) => TicketItem.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<TicketItem> getTicketById(String accessToken, int ticketId) async {
    final json = await _apiClient.getJson(
      '$ticketsPath/$ticketId',
      bearerToken: accessToken,
    );
    return TicketItem.fromJson(json);
  }

  Future<TicketItem> createTicket(
    String accessToken, {
    required String subject,
    required String description,
    String? priority,
    String? queue,
  }) async {
    final body = <String, dynamic>{
      'subject': subject.trim(),
      'description': description.trim(),
      if (priority != null && priority.trim().isNotEmpty)
        'priority': priority.trim().toLowerCase(),
      if (queue != null && queue.trim().isNotEmpty) 'queue': queue.trim(),
    };
    final json = await _apiClient.postJson(
      ticketsPath,
      body: body,
      bearerToken: accessToken,
    );
    return TicketItem.fromJson(json);
  }

  Future<TicketItem> updateTicket(
    String accessToken, {
    required int ticketId,
    String? status,
    String? priority,
    String? queue,
    String? resolution,
  }) async {
    final body = <String, dynamic>{
      'status': ?status,
      'priority': ?priority,
      'queue': ?queue,
      'resolution': ?resolution,
    };
    final json = await _apiClient.patchJson(
      '$ticketsPath/$ticketId',
      body: body,
      bearerToken: accessToken,
    );
    return TicketItem.fromJson(json);
  }

  Future<TicketItem> claimTicket(String accessToken, int ticketId) async {
    final json = await _apiClient.postJson(
      '$ticketsPath/$ticketId/claim',
      body: const {},
      bearerToken: accessToken,
    );
    return TicketItem.fromJson(json);
  }

  Future<TicketItem> assignTicket(
    String accessToken, {
    required int ticketId,
    required int? assignedToId,
  }) async {
    final json = await _apiClient.patchJson(
      '$ticketsPath/$ticketId/assign',
      body: {'assigned_to_id': assignedToId},
      bearerToken: accessToken,
    );
    return TicketItem.fromJson(json);
  }

  Future<List<AgentOption>> getActiveAgents(String accessToken) async {
    final list = await _apiClient.getJsonList(
      '$usersPath?role=agent&is_active=true&limit=100',
      bearerToken: accessToken,
    );
    return list
        .map((item) => AgentOption.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<IncidentSummary> getIncidentSummary(String accessToken) async {
    final json = await _apiClient.getJson(
      incidentSummaryPath,
      bearerToken: accessToken,
    );
    return IncidentSummary.fromJson(json);
  }

  Future<List<IncidentItem>> getIncidents(
    String accessToken, {
    int limit = 20,
    int skip = 0,
  }) async {
    final list = await _apiClient.getJsonList(
      '$incidentsPath?skip=$skip&limit=$limit',
      bearerToken: accessToken,
    );
    return list
        .map((item) => IncidentItem.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<IntelligenceOverview> getIntelligenceOverview(
    String accessToken,
  ) async {
    final json = await _apiClient.getJson(
      intelligenceOverviewPath,
      bearerToken: accessToken,
    );
    return IntelligenceOverview.fromJson(json);
  }
}
