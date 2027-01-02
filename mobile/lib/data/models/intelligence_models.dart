/// Matches backend `app.schemas.intelligence.CountBreakdownItem`.
class CountBreakdown {
  const CountBreakdown({
    required this.label,
    required this.count,
  });

  final String label;
  final int count;

  factory CountBreakdown.fromJson(Map<String, dynamic> json) {
    final label = json['label'];
    final count = json['count'];
    if (label is! String || count is! int) {
      throw const FormatException('Invalid CountBreakdownItem payload.');
    }
    return CountBreakdown(label: label, count: count);
  }
}

/// Matches backend `app.schemas.intelligence.ModelAvailabilityItem`.
class ModelAvailability {
  const ModelAvailability({
    required this.key,
    required this.name,
    required this.task,
    required this.modelName,
    required this.available,
    required this.confidenceSupported,
    required this.statusDetail,
    this.notes,
  });

  final String key;
  final String name;
  final String task;
  final String modelName;
  final bool available;
  final bool confidenceSupported;
  final String statusDetail;
  final String? notes;

  factory ModelAvailability.fromJson(Map<String, dynamic> json) {
    final key = json['key'];
    final name = json['name'];
    final task = json['task'];
    final modelName = json['model_name'];
    final available = json['available'];
    final confidenceSupported = json['confidence_supported'];
    final statusDetail = json['status_detail'];

    if (key is! String ||
        name is! String ||
        task is! String ||
        modelName is! String ||
        available is! bool ||
        confidenceSupported is! bool ||
        statusDetail is! String) {
      throw const FormatException('Invalid ModelAvailabilityItem payload.');
    }

    return ModelAvailability(
      key: key,
      name: name,
      task: task,
      modelName: modelName,
      available: available,
      confidenceSupported: confidenceSupported,
      statusDetail: statusDetail,
      notes: json['notes'] as String?,
    );
  }
}

int _requireInt(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is! int) {
    throw FormatException('Invalid integer field "$key" in intelligence payload.');
  }
  return value;
}

/// Matches backend `app.schemas.intelligence.TicketInsightsSummary`.
class TicketInsights {
  const TicketInsights({
    required this.total,
    required this.open,
    required this.inProgress,
    required this.resolved,
    required this.closed,
    required this.recent7dCount,
    required this.unassignedToIncidentCount,
    required this.resolutionRatePct,
    required this.byQueue,
    required this.byPriority,
    required this.bySentiment,
    required this.byLanguage,
  });

  final int total;
  final int open;
  final int inProgress;
  final int resolved;
  final int closed;
  final int recent7dCount;
  final int unassignedToIncidentCount;
  final double resolutionRatePct;
  final List<CountBreakdown> byQueue;
  final List<CountBreakdown> byPriority;
  final List<CountBreakdown> bySentiment;
  final List<CountBreakdown> byLanguage;

  static List<CountBreakdown> _parseBreakdownList(dynamic raw) {
    if (raw is! List<dynamic>) {
      throw const FormatException('Expected list of CountBreakdownItem.');
    }
    return raw
        .map((e) => CountBreakdown.fromJson(e as Map<String, dynamic>))
        .toList(growable: false);
  }

  factory TicketInsights.fromJson(Map<String, dynamic> json) {
    final rate = json['resolution_rate_pct'];
    return TicketInsights(
      total: _requireInt(json, 'total'),
      open: _requireInt(json, 'open'),
      inProgress: _requireInt(json, 'in_progress'),
      resolved: _requireInt(json, 'resolved'),
      closed: _requireInt(json, 'closed'),
      recent7dCount: _requireInt(json, 'recent_7d_count'),
      unassignedToIncidentCount: _requireInt(json, 'unassigned_to_incident_count'),
      resolutionRatePct: rate is num ? rate.toDouble() : 0,
      byQueue: _parseBreakdownList(json['by_queue']),
      byPriority: _parseBreakdownList(json['by_priority']),
      bySentiment: _parseBreakdownList(json['by_sentiment']),
      byLanguage: _parseBreakdownList(json['by_language']),
    );
  }
}

/// Matches backend `app.schemas.intelligence.IncidentInsightsSummary`.
class IncidentInsights {
  const IncidentInsights({
    required this.total,
    required this.open,
    required this.investigating,
    required this.resolved,
    required this.closed,
    required this.discoveredClusterCount,
  });

  final int total;
  final int open;
  final int investigating;
  final int resolved;
  final int closed;
  final int discoveredClusterCount;

  factory IncidentInsights.fromJson(Map<String, dynamic> json) {
    return IncidentInsights(
      total: _requireInt(json, 'total'),
      open: _requireInt(json, 'open'),
      investigating: _requireInt(json, 'investigating'),
      resolved: _requireInt(json, 'resolved'),
      closed: _requireInt(json, 'closed'),
      discoveredClusterCount: _requireInt(json, 'discovered_cluster_count'),
    );
  }
}

/// Matches backend `app.schemas.intelligence.KnowledgeInsightsSummary`.
class KnowledgeInsights {
  const KnowledgeInsights({
    required this.totalDocuments,
    required this.totalChunks,
    required this.bySourceType,
  });

  final int totalDocuments;
  final int totalChunks;
  final List<CountBreakdown> bySourceType;

  factory KnowledgeInsights.fromJson(Map<String, dynamic> json) {
    final raw = json['by_source_type'];
    return KnowledgeInsights(
      totalDocuments: _requireInt(json, 'total_documents'),
      totalChunks: _requireInt(json, 'total_chunks'),
      bySourceType: raw is List<dynamic>
          ? raw
              .map((e) => CountBreakdown.fromJson(e as Map<String, dynamic>))
              .toList(growable: false)
          : const [],
    );
  }
}

/// Matches backend `app.schemas.intelligence.IntelligenceOverviewResponse`.
class IntelligenceOverview {
  const IntelligenceOverview({
    required this.models,
    required this.tickets,
    required this.incidents,
    required this.knowledge,
    required this.retrievalTelemetryAvailable,
    required this.datasetLimitations,
  });

  final List<ModelAvailability> models;
  final TicketInsights tickets;
  final IncidentInsights incidents;
  final KnowledgeInsights knowledge;
  final bool retrievalTelemetryAvailable;
  final List<String> datasetLimitations;

  int get availableModelsCount => models.where((m) => m.available).length;

  factory IntelligenceOverview.fromJson(Map<String, dynamic> json) {
    final modelsRaw = json['models'];
    final ticketsRaw = json['tickets'];
    final incidentsRaw = json['incidents'];
    final knowledgeRaw = json['knowledge'];
    final limitationsRaw = json['dataset_limitations'];

    if (modelsRaw is! List<dynamic> ||
        ticketsRaw is! Map<String, dynamic> ||
        incidentsRaw is! Map<String, dynamic> ||
        knowledgeRaw is! Map<String, dynamic>) {
      throw const FormatException(
        'Invalid IntelligenceOverviewResponse payload.',
      );
    }

    return IntelligenceOverview(
      models: modelsRaw
          .map((e) => ModelAvailability.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      tickets: TicketInsights.fromJson(ticketsRaw),
      incidents: IncidentInsights.fromJson(incidentsRaw),
      knowledge: KnowledgeInsights.fromJson(knowledgeRaw),
      retrievalTelemetryAvailable:
          json['retrieval_telemetry_available'] is bool
              ? json['retrieval_telemetry_available'] as bool
              : false,
      datasetLimitations: limitationsRaw is List<dynamic>
          ? limitationsRaw.whereType<String>().toList(growable: false)
          : const [],
    );
  }
}
