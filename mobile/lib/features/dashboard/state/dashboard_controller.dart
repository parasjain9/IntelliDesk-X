import 'package:flutter/foundation.dart';

import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/models/incident_models.dart';
import 'package:intellidesk_x/data/models/intelligence_models.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/data/repositories/dashboard_repository.dart';

enum SectionStatus {
  idle,
  loading,
  loaded,
  empty,
  error,
  unauthorized,
  restricted,
}

class SectionState<T> {
  const SectionState({
    required this.status,
    this.data,
    this.errorMessage,
  });

  const SectionState.idle() : this(status: SectionStatus.idle);
  const SectionState.loading() : this(status: SectionStatus.loading);
  const SectionState.restricted() : this(status: SectionStatus.restricted);
  const SectionState.unauthorized(String message)
      : this(status: SectionStatus.unauthorized, errorMessage: message);
  const SectionState.error(String message)
      : this(status: SectionStatus.error, errorMessage: message);
  const SectionState.loaded(T value)
      : this(status: SectionStatus.loaded, data: value);
  const SectionState.empty() : this(status: SectionStatus.empty);

  final SectionStatus status;
  final T? data;
  final String? errorMessage;

  bool get isLoading => status == SectionStatus.loading;
  bool get hasData => status == SectionStatus.loaded && data != null;
  bool get isUnauthorized => status == SectionStatus.unauthorized;
  bool get isRestricted => status == SectionStatus.restricted;
}

/// Manages real backend-backed dashboard, tickets, incidents, and AI overview state.
class DashboardController extends ChangeNotifier {
  DashboardController({
    required this._repository,
    required this.userRole,
  });

  final DashboardRepository _repository;
  final String userRole;

  bool get isStaff =>
      userRole.toLowerCase() == 'agent' || userRole.toLowerCase() == 'admin';

  bool get isAdmin => userRole.toLowerCase() == 'admin';

  bool get isAgent => userRole.toLowerCase() == 'agent';

  bool _disposed = false;
  bool _isRefreshing = false;
  DateTime? _lastUpdatedAt;

  SectionState<TicketSummary> _ticketSummary = const SectionState.idle();
  SectionState<List<TicketItem>> _tickets = const SectionState.idle();
  SectionState<IncidentSummary> _incidentSummary = const SectionState.idle();
  SectionState<List<IncidentItem>> _incidents = const SectionState.idle();
  SectionState<IntelligenceOverview> _intelligenceOverview =
      const SectionState.idle();

  bool get isRefreshing => _isRefreshing;
  DateTime? get lastUpdatedAt => _lastUpdatedAt;

  SectionState<TicketSummary> get ticketSummary => _ticketSummary;
  SectionState<List<TicketItem>> get tickets => _tickets;
  SectionState<IncidentSummary> get incidentSummary => _incidentSummary;
  SectionState<List<IncidentItem>> get incidents => _incidents;
  SectionState<IntelligenceOverview> get intelligenceOverview =>
      _intelligenceOverview;

  bool get hasUnauthorizedError =>
      _ticketSummary.isUnauthorized ||
      _tickets.isUnauthorized ||
      _incidentSummary.isUnauthorized ||
      _incidents.isUnauthorized ||
      _intelligenceOverview.isUnauthorized;

  String? get unauthorizedMessage =>
      _ticketSummary.isUnauthorized
          ? _ticketSummary.errorMessage
          : _tickets.isUnauthorized
              ? _tickets.errorMessage
              : _incidentSummary.isUnauthorized
                  ? _incidentSummary.errorMessage
                  : _incidents.isUnauthorized
                      ? _incidents.errorMessage
                      : _intelligenceOverview.errorMessage;

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  void _safeNotify() {
    if (!_disposed) notifyListeners();
  }

  Future<void> load({bool isRefresh = false}) async {
    if (_isRefreshing) return;
    _isRefreshing = true;

    if (!isRefresh) {
      _ticketSummary = const SectionState.loading();
      _tickets = const SectionState.loading();
      if (isStaff) {
        _incidentSummary = const SectionState.loading();
        _incidents = const SectionState.loading();
        _intelligenceOverview = const SectionState.loading();
      } else {
        _incidentSummary = const SectionState.restricted();
        _incidents = const SectionState.restricted();
        _intelligenceOverview = const SectionState.restricted();
      }
      _safeNotify();
    }

    final futures = <Future<void>>[
      _loadTicketSummary(),
      _loadTickets(),
    ];

    if (isStaff) {
      futures.addAll([
        _loadIncidentSummary(),
        _loadIncidents(),
        _loadIntelligenceOverview(),
      ]);
    } else {
      _incidentSummary = const SectionState.restricted();
      _incidents = const SectionState.restricted();
      _intelligenceOverview = const SectionState.restricted();
    }

    await Future.wait(futures);
    _lastUpdatedAt = DateTime.now();
    _isRefreshing = false;
    _safeNotify();
  }

  Future<void> refresh() => load(isRefresh: true);

  /// Creates a real support ticket and refreshes ticket summary and list.
  Future<TicketItem> createTicket({
    required String subject,
    required String description,
    String? priority,
    String? queue,
  }) async {
    final created = await _repository.createTicket(
      subject: subject,
      description: description,
      priority: priority,
      queue: queue,
    );
    await refresh();
    return created;
  }

  /// Claims an unassigned ticket for the authenticated support agent.
  Future<TicketItem> claimTicket(int ticketId) async {
    final updated = await _repository.claimTicket(ticketId);
    await refresh();
    return updated;
  }

  /// Updates a ticket's status, priority, queue, or staff response/resolution.
  Future<TicketItem> updateTicket({
    required int ticketId,
    String? status,
    String? priority,
    String? queue,
    String? resolution,
  }) async {
    final updated = await _repository.updateTicket(
      ticketId: ticketId,
      status: status,
      priority: priority,
      queue: queue,
      resolution: resolution,
    );
    await refresh();
    return updated;
  }

  /// Assigns or unassigns a ticket to an active agent (admin only).
  Future<TicketItem> assignTicket({
    required int ticketId,
    required int? assignedToId,
  }) async {
    final updated = await _repository.assignTicket(
      ticketId: ticketId,
      assignedToId: assignedToId,
    );
    await refresh();
    return updated;
  }

  /// Loads active support agents for admin assignment dropdowns.
  Future<List<AgentOption>> getActiveAgents() => _repository.getActiveAgents();

  Future<void> _loadTicketSummary() async {
    try {
      final summary = await _repository.getTicketSummary();
      _ticketSummary = SectionState.loaded(summary);
    } on AuthFailure catch (err) {
      _ticketSummary = err.isUnauthorized
          ? SectionState.unauthorized(err.message)
          : SectionState.error(err.message);
    } on AppFailure catch (err) {
      _ticketSummary = SectionState.error(err.message);
    } on FormatException {
      _ticketSummary =
          const SectionState.error('Received an invalid ticket summary format.');
    } catch (_) {
      _ticketSummary =
          const SectionState.error('Unable to load ticket summary.');
    }
  }

  Future<void> _loadTickets() async {
    try {
      final list = await _repository.getTickets(limit: 20, skip: 0);
      _tickets =
          list.isEmpty ? const SectionState.empty() : SectionState.loaded(list);
    } on AuthFailure catch (err) {
      _tickets = err.isUnauthorized
          ? SectionState.unauthorized(err.message)
          : SectionState.error(err.message);
    } on AppFailure catch (err) {
      _tickets = SectionState.error(err.message);
    } on FormatException {
      _tickets =
          const SectionState.error('Received an invalid tickets response.');
    } catch (_) {
      _tickets = const SectionState.error('Unable to load tickets.');
    }
  }

  Future<void> _loadIncidentSummary() async {
    try {
      final summary = await _repository.getIncidentSummary();
      _incidentSummary = SectionState.loaded(summary);
    } on AuthFailure catch (err) {
      if (err.isForbidden) {
        _incidentSummary = const SectionState.restricted();
      } else if (err.isUnauthorized) {
        _incidentSummary = SectionState.unauthorized(err.message);
      } else {
        _incidentSummary = SectionState.error(err.message);
      }
    } on AppFailure catch (err) {
      _incidentSummary = SectionState.error(err.message);
    } on FormatException {
      _incidentSummary = const SectionState.error(
        'Received an invalid incident summary format.',
      );
    } catch (_) {
      _incidentSummary =
          const SectionState.error('Unable to load incident summary.');
    }
  }

  Future<void> _loadIncidents() async {
    try {
      final list = await _repository.getIncidents(limit: 20, skip: 0);
      _incidents =
          list.isEmpty ? const SectionState.empty() : SectionState.loaded(list);
    } on AuthFailure catch (err) {
      if (err.isForbidden) {
        _incidents = const SectionState.restricted();
      } else if (err.isUnauthorized) {
        _incidents = SectionState.unauthorized(err.message);
      } else {
        _incidents = SectionState.error(err.message);
      }
    } on AppFailure catch (err) {
      _incidents = SectionState.error(err.message);
    } on FormatException {
      _incidents =
          const SectionState.error('Received an invalid incidents response.');
    } catch (_) {
      _incidents = const SectionState.error('Unable to load incidents.');
    }
  }

  Future<void> _loadIntelligenceOverview() async {
    try {
      final overview = await _repository.getIntelligenceOverview();
      _intelligenceOverview = SectionState.loaded(overview);
    } on AuthFailure catch (err) {
      if (err.isForbidden) {
        _intelligenceOverview = const SectionState.restricted();
      } else if (err.isUnauthorized) {
        _intelligenceOverview = SectionState.unauthorized(err.message);
      } else {
        _intelligenceOverview = SectionState.error(err.message);
      }
    } on AppFailure catch (err) {
      _intelligenceOverview = SectionState.error(err.message);
    } on FormatException {
      _intelligenceOverview = const SectionState.error(
        'Received an invalid AI intelligence overview.',
      );
    } catch (_) {
      _intelligenceOverview =
          const SectionState.error('Unable to load AI intelligence overview.');
    }
  }
}
