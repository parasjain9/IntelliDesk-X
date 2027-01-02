/// Matches backend `app.schemas.incident.IncidentSeverityBreakdown`.
class IncidentSeverityBreakdown {
  const IncidentSeverityBreakdown({
    required this.low,
    required this.medium,
    required this.high,
    required this.critical,
    required this.unset,
  });

  final int low;
  final int medium;
  final int high;
  final int critical;
  final int unset;

  factory IncidentSeverityBreakdown.fromJson(Map<String, dynamic> json) {
    final low = json['low'];
    final medium = json['medium'];
    final high = json['high'];
    final critical = json['critical'];
    final unset = json['unset'];

    if (low is! int ||
        medium is! int ||
        high is! int ||
        critical is! int ||
        unset is! int) {
      throw const FormatException('Invalid IncidentSeverityBreakdown payload.');
    }

    return IncidentSeverityBreakdown(
      low: low,
      medium: medium,
      high: high,
      critical: critical,
      unset: unset,
    );
  }
}

/// Matches backend `app.schemas.incident.IncidentSummaryResponse`.
class IncidentSummary {
  const IncidentSummary({
    required this.total,
    required this.open,
    required this.investigating,
    required this.resolved,
    required this.closed,
    required this.bySeverity,
  });

  final int total;
  final int open;
  final int investigating;
  final int resolved;
  final int closed;
  final IncidentSeverityBreakdown bySeverity;

  int get activeCount => open + investigating;

  factory IncidentSummary.fromJson(Map<String, dynamic> json) {
    final total = json['total'];
    final open = json['open'];
    final investigating = json['investigating'];
    final resolved = json['resolved'];
    final closed = json['closed'];
    final bySeverity = json['by_severity'];

    if (total is! int ||
        open is! int ||
        investigating is! int ||
        resolved is! int ||
        closed is! int ||
        bySeverity is! Map<String, dynamic>) {
      throw const FormatException('Invalid IncidentSummaryResponse payload.');
    }

    return IncidentSummary(
      total: total,
      open: open,
      investigating: investigating,
      resolved: resolved,
      closed: closed,
      bySeverity: IncidentSeverityBreakdown.fromJson(bySeverity),
    );
  }
}

/// Matches backend `app.schemas.incident.IncidentResponse`.
class IncidentItem {
  const IncidentItem({
    required this.id,
    required this.title,
    this.description,
    required this.status,
    this.severity,
    this.clusterLabel,
    required this.firstSeenAt,
    required this.lastSeenAt,
    required this.createdAt,
    required this.updatedAt,
  });

  final int id;
  final String title;
  final String? description;
  final String status;
  final String? severity;
  final int? clusterLabel;
  final DateTime firstSeenAt;
  final DateTime lastSeenAt;
  final DateTime createdAt;
  final DateTime updatedAt;

  String get displayStatus => switch (status.toLowerCase()) {
        'open' => 'Open',
        'investigating' => 'Investigating',
        'resolved' => 'Resolved',
        'closed' => 'Closed',
        _ => status,
      };

  String get displaySeverity => switch (severity?.toLowerCase()) {
        'low' => 'Low',
        'medium' => 'Medium',
        'high' => 'High',
        'critical' => 'Critical',
        null => 'Unset',
        _ => severity!,
      };

  factory IncidentItem.fromJson(Map<String, dynamic> json) {
    final id = json['id'];
    final title = json['title'];
    final status = json['status'];
    final firstSeenAt = json['first_seen_at'];
    final lastSeenAt = json['last_seen_at'];
    final createdAt = json['created_at'];
    final updatedAt = json['updated_at'];

    if (id is! int ||
        title is! String ||
        status is! String ||
        firstSeenAt is! String ||
        lastSeenAt is! String ||
        createdAt is! String ||
        updatedAt is! String) {
      throw const FormatException('Invalid IncidentResponse payload.');
    }

    return IncidentItem(
      id: id,
      title: title,
      description: json['description'] as String?,
      status: status,
      severity: json['severity'] as String?,
      clusterLabel: json['cluster_label'] as int?,
      firstSeenAt: DateTime.parse(firstSeenAt),
      lastSeenAt: DateTime.parse(lastSeenAt),
      createdAt: DateTime.parse(createdAt),
      updatedAt: DateTime.parse(updatedAt),
    );
  }
}
