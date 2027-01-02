import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/models/incident_models.dart';
import 'package:intellidesk_x/data/models/intelligence_models.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/data/services/dashboard_api_service.dart';
import 'package:intellidesk_x/data/services/secure_token_storage.dart';

/// Coordinates authenticated dashboard and ticket-operation API calls using encrypted JWT storage.
class DashboardRepository {
  const DashboardRepository({
    required this._apiService,
    required this._tokenStorage,
  });

  final DashboardApiService _apiService;
  final TokenStorage _tokenStorage;

  Future<String> _requireToken() async {
    final token = await _tokenStorage.readAccessToken();
    if (token == null || token.trim().isEmpty) {
      throw const AuthFailure(
        'Your session has expired. Please sign in again.',
        statusCode: 401,
      );
    }
    if (await _tokenStorage.isTokenExpired()) {
      await _tokenStorage.clear();
      throw const AuthFailure(
        'Your session has expired. Please sign in again.',
        statusCode: 401,
      );
    }
    return token;
  }

  Future<TicketSummary> getTicketSummary() async {
    final token = await _requireToken();
    return _apiService.getTicketSummary(token);
  }

  Future<List<TicketItem>> getTickets({int limit = 20, int skip = 0}) async {
    final token = await _requireToken();
    return _apiService.getTickets(token, limit: limit, skip: skip);
  }

  Future<TicketItem> getTicketById(int ticketId) async {
    final token = await _requireToken();
    return _apiService.getTicketById(token, ticketId);
  }

  Future<TicketItem> createTicket({
    required String subject,
    required String description,
    String? priority,
    String? queue,
  }) async {
    final token = await _requireToken();
    return _apiService.createTicket(
      token,
      subject: subject,
      description: description,
      priority: priority,
      queue: queue,
    );
  }

  Future<TicketItem> updateTicket({
    required int ticketId,
    String? status,
    String? priority,
    String? queue,
    String? resolution,
  }) async {
    final token = await _requireToken();
    return _apiService.updateTicket(
      token,
      ticketId: ticketId,
      status: status,
      priority: priority,
      queue: queue,
      resolution: resolution,
    );
  }

  Future<TicketItem> claimTicket(int ticketId) async {
    final token = await _requireToken();
    return _apiService.claimTicket(token, ticketId);
  }

  Future<TicketItem> assignTicket({
    required int ticketId,
    required int? assignedToId,
  }) async {
    final token = await _requireToken();
    return _apiService.assignTicket(
      token,
      ticketId: ticketId,
      assignedToId: assignedToId,
    );
  }

  Future<List<AgentOption>> getActiveAgents() async {
    final token = await _requireToken();
    return _apiService.getActiveAgents(token);
  }

  Future<IncidentSummary> getIncidentSummary() async {
    final token = await _requireToken();
    return _apiService.getIncidentSummary(token);
  }

  Future<List<IncidentItem>> getIncidents({
    int limit = 20,
    int skip = 0,
  }) async {
    final token = await _requireToken();
    return _apiService.getIncidents(token, limit: limit, skip: skip);
  }

  Future<IntelligenceOverview> getIntelligenceOverview() async {
    final token = await _requireToken();
    return _apiService.getIntelligenceOverview(token);
  }
}
