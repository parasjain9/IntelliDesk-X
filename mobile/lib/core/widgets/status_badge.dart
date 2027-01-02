import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/theme/app_colors.dart';

/// Compact semantic badge used across tickets, incidents, roles, and models.
class StatusBadge extends StatelessWidget {
  const StatusBadge({
    super.key,
    required this.label,
    required this.color,
    required this.backgroundColor,
    this.borderColor,
    this.dot = false,
  });

  final String label;
  final Color color;
  final Color backgroundColor;
  final Color? borderColor;
  final bool dot;

  factory StatusBadge.ticketStatus(String status) {
    return switch (status.toLowerCase()) {
      'open' => const StatusBadge(
          label: 'Open',
          color: AppColors.info,
          backgroundColor: AppColors.infoSoft,
          dot: true,
        ),
      'in_progress' => const StatusBadge(
          label: 'In Progress',
          color: AppColors.warning,
          backgroundColor: AppColors.warningSoft,
          dot: true,
        ),
      'resolved' => const StatusBadge(
          label: 'Resolved',
          color: AppColors.success,
          backgroundColor: AppColors.successSoft,
          dot: true,
        ),
      'closed' => const StatusBadge(
          label: 'Closed',
          color: AppColors.inkMuted,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
      _ => StatusBadge(
          label: status,
          color: AppColors.inkSecondary,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
    };
  }

  factory StatusBadge.priority(String? priority) {
    return switch (priority?.toLowerCase()) {
      'urgent' => const StatusBadge(
          label: 'Urgent',
          color: AppColors.danger,
          backgroundColor: AppColors.dangerSoft,
        ),
      'high' => const StatusBadge(
          label: 'High',
          color: AppColors.warning,
          backgroundColor: AppColors.warningSoft,
        ),
      'medium' => const StatusBadge(
          label: 'Medium',
          color: AppColors.indigo,
          backgroundColor: AppColors.indigoSoft,
        ),
      'low' => const StatusBadge(
          label: 'Low',
          color: AppColors.inkSecondary,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
      _ => const StatusBadge(
          label: 'Unset',
          color: AppColors.inkMuted,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
    };
  }

  factory StatusBadge.incidentStatus(String status) {
    return switch (status.toLowerCase()) {
      'open' => const StatusBadge(
          label: 'Open',
          color: AppColors.danger,
          backgroundColor: AppColors.dangerSoft,
          dot: true,
        ),
      'investigating' => const StatusBadge(
          label: 'Investigating',
          color: AppColors.warning,
          backgroundColor: AppColors.warningSoft,
          dot: true,
        ),
      'resolved' => const StatusBadge(
          label: 'Resolved',
          color: AppColors.success,
          backgroundColor: AppColors.successSoft,
          dot: true,
        ),
      'closed' => const StatusBadge(
          label: 'Closed',
          color: AppColors.inkMuted,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
      _ => StatusBadge(
          label: status,
          color: AppColors.inkSecondary,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
    };
  }

  factory StatusBadge.severity(String? severity) {
    return switch (severity?.toLowerCase()) {
      'critical' => const StatusBadge(
          label: 'Critical',
          color: AppColors.danger,
          backgroundColor: AppColors.dangerSoft,
        ),
      'high' => const StatusBadge(
          label: 'High',
          color: AppColors.warning,
          backgroundColor: AppColors.warningSoft,
        ),
      'medium' => const StatusBadge(
          label: 'Medium',
          color: AppColors.info,
          backgroundColor: AppColors.infoSoft,
        ),
      'low' => const StatusBadge(
          label: 'Low',
          color: AppColors.inkSecondary,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
      _ => const StatusBadge(
          label: 'Unset',
          color: AppColors.inkMuted,
          backgroundColor: AppColors.surfaceSubtle,
          borderColor: AppColors.line,
        ),
    };
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(999),
        border: borderColor != null ? Border.all(color: borderColor!) : null,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (dot) ...[
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(
                color: color,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 5),
          ],
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w600,
                letterSpacing: 0.2,
                color: color,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
