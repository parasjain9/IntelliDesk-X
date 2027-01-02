/// Matches backend `app.schemas.ticket.TicketSummaryResponse`.
class TicketSummary {
  const TicketSummary({
    required this.total,
    required this.open,
    required this.inProgress,
    required this.resolved,
    required this.closed,
  });

  final int total;
  final int open;
  final int inProgress;
  final int resolved;
  final int closed;

  double get resolutionRatePct {
    if (total <= 0) return 0;
    return ((resolved + closed) / total) * 100;
  }

  factory TicketSummary.fromJson(Map<String, dynamic> json) {
    final total = json['total'];
    final open = json['open'];
    final inProgress = json['in_progress'];
    final resolved = json['resolved'];
    final closed = json['closed'];

    if (total is! int ||
        open is! int ||
        inProgress is! int ||
        resolved is! int ||
        closed is! int) {
      throw const FormatException('Invalid TicketSummaryResponse payload.');
    }

    return TicketSummary(
      total: total,
      open: open,
      inProgress: inProgress,
      resolved: resolved,
      closed: closed,
    );
  }
}

/// Supported backend ticket categories/queues matching ML training queues.
const List<String> kTicketQueues = [
  'Technical Support',
  'IT Support',
  'Billing and Payments',
  'Customer Service',
  'Product Support',
  'Sales and Pre-Sales',
  'Returns and Exchanges',
  'Service Outages and Maintenance',
  'Human Resources',
  'General Inquiry',
];

/// Supported backend ticket statuses.
const List<String> kTicketStatuses = [
  'open',
  'in_progress',
  'resolved',
  'closed',
];

/// Supported backend ticket priorities.
const List<String> kTicketPriorities = [
  'low',
  'medium',
  'high',
  'urgent',
];

/// Matches backend `app.schemas.ticket.TicketResponse`.
class TicketItem {
  const TicketItem({
    required this.id,
    required this.subject,
    required this.description,
    required this.status,
    this.priority,
    this.queue,
    this.language,
    this.sentiment,
    this.resolution,
    this.createdById,
    this.createdByName,
    this.createdByEmail,
    this.assignedToId,
    this.assignedToName,
    this.incidentId,
    required this.createdAt,
    required this.updatedAt,
  });

  final int id;
  final String subject;
  final String description;
  final String status;
  final String? priority;
  final String? queue;
  final String? language;
  final String? sentiment;
  final String? resolution;
  final int? createdById;
  final String? createdByName;
  final String? createdByEmail;
  final int? assignedToId;
  final String? assignedToName;
  final int? incidentId;
  final DateTime createdAt;
  final DateTime updatedAt;

  String get displayStatus => switch (status.toLowerCase()) {
        'open' => 'Open',
        'in_progress' => 'In Progress',
        'resolved' => 'Resolved',
        'closed' => 'Closed',
        _ => status,
      };

  String get displayPriority => switch (priority?.toLowerCase()) {
        'low' => 'Low',
        'medium' => 'Medium',
        'high' => 'High',
        'urgent' => 'Urgent',
        null => 'Unset',
        _ => priority!,
      };

  String get customerLabel {
    if (createdByName != null && createdByName!.trim().isNotEmpty) {
      return createdByName!.trim();
    }
    if (createdById != null) return 'Customer #$createdById';
    return 'Unknown customer';
  }

  String get assigneeLabel {
    if (assignedToName != null && assignedToName!.trim().isNotEmpty) {
      return assignedToName!.trim();
    }
    if (assignedToId != null) return 'Agent #$assignedToId';
    return 'Unassigned';
  }

  bool get hasResolution =>
      resolution != null && resolution!.trim().isNotEmpty;

  factory TicketItem.fromJson(Map<String, dynamic> json) {
    final id = json['id'];
    final subject = json['subject'];
    final description = json['description'];
    final status = json['status'];
    final createdAt = json['created_at'];
    final updatedAt = json['updated_at'];

    if (id is! int ||
        subject is! String ||
        description is! String ||
        status is! String ||
        createdAt is! String ||
        updatedAt is! String) {
      throw const FormatException('Invalid TicketResponse payload.');
    }

    return TicketItem(
      id: id,
      subject: subject,
      description: description,
      status: status,
      priority: json['priority'] as String?,
      queue: json['queue'] as String?,
      language: json['language'] as String?,
      sentiment: json['sentiment'] as String?,
      resolution: json['resolution'] as String?,
      createdById: json['created_by_id'] as int?,
      createdByName: json['created_by_name'] as String?,
      createdByEmail: json['created_by_email'] as String?,
      assignedToId: json['assigned_to_id'] as int?,
      assignedToName: json['assigned_to_name'] as String?,
      incidentId: json['incident_id'] as int?,
      createdAt: DateTime.parse(createdAt),
      updatedAt: DateTime.parse(updatedAt),
    );
  }
}

/// Non-sensitive summary of an active agent returned by `GET /api/v1/users`.
class AgentOption {
  const AgentOption({
    required this.id,
    required this.fullName,
    required this.email,
  });

  final int id;
  final String fullName;
  final String email;

  factory AgentOption.fromJson(Map<String, dynamic> json) {
    final id = json['id'];
    final fullName = json['full_name'];
    final email = json['email'];
    if (id is! int || fullName is! String || email is! String) {
      throw const FormatException('Invalid UserResponse payload.');
    }
    return AgentOption(id: id, fullName: fullName, email: email);
  }
}
