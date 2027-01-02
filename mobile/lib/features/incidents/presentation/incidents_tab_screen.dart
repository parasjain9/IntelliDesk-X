import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/utils/date_format.dart';
import 'package:intellidesk_x/core/widgets/detail_sheets.dart';
import 'package:intellidesk_x/core/widgets/section_header.dart';
import 'package:intellidesk_x/core/widgets/state_views.dart';
import 'package:intellidesk_x/core/widgets/status_badge.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';

/// Displays real incidents for agent/admin users with status filter chips and
/// detail sheets, or a clear RBAC state for customers.
class IncidentsTabScreen extends StatefulWidget {
  const IncidentsTabScreen({
    super.key,
    required this.controller,
    required this.onSignInAgain,
  });

  final DashboardController controller;
  final VoidCallback onSignInAgain;

  @override
  State<IncidentsTabScreen> createState() => _IncidentsTabScreenState();
}

class _IncidentsTabScreenState extends State<IncidentsTabScreen> {
  String _selectedStatus = 'all';

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        if (!widget.controller.isStaff ||
            widget.controller.incidents.isRestricted) {
          return ListView(
            padding: const EdgeInsets.all(20),
            children: const [
              EmptyStateCard(
                icon: Icons.admin_panel_settings_outlined,
                title: 'Staff access required',
                message:
                    'Incident discovery and operational outages are restricted to Support Agents and Administrators.',
              ),
            ],
          );
        }

        final state = widget.controller.incidents;
        final summary = widget.controller.incidentSummary.data;
        final allItems = state.data ?? const [];
        final items = _selectedStatus == 'all'
            ? allItems
            : allItems
                .where((i) => i.status.toLowerCase() == _selectedStatus)
                .toList(growable: false);

        return RefreshIndicator(
          color: AppColors.indigo,
          onRefresh: widget.controller.refresh,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(
                    maxWidth: AppConstants.maxContentWidth,
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (state.isUnauthorized) ...[
                        UnauthorizedBanner(
                          message: state.errorMessage ??
                              'Please sign in again to access incidents.',
                          onSignInAgain: widget.onSignInAgain,
                        ),
                        const SizedBox(height: AppConstants.spaceMd),
                      ],
                      SectionHeader(
                        title: 'Incidents',
                        subtitle: summary != null
                            ? '${summary.total} total · ${summary.open} open · ${summary.investigating} investigating'
                            : 'DBSCAN-clustered and tracked operational incidents',
                        actionLabel: 'Refresh',
                        onAction: widget.controller.isRefreshing
                            ? null
                            : widget.controller.refresh,
                      ),
                      const SizedBox(height: 12),
                      SingleChildScrollView(
                        scrollDirection: Axis.horizontal,
                        child: Row(
                          children: [
                            for (final filter in const [
                              ('all', 'All'),
                              ('open', 'Open'),
                              ('investigating', 'Investigating'),
                              ('resolved', 'Resolved'),
                              ('closed', 'Closed'),
                            ]) ...[
                              ChoiceChip(
                                label: Text(filter.$2),
                                selected: _selectedStatus == filter.$1,
                                onSelected: (_) => setState(
                                  () => _selectedStatus = filter.$1,
                                ),
                              ),
                              const SizedBox(width: 8),
                            ],
                          ],
                        ),
                      ),
                      const SizedBox(height: 14),
                      if (state.isLoading || state.status == SectionStatus.idle)
                        const SectionLoadingCard(label: 'Loading incidents…')
                      else if (state.status == SectionStatus.error)
                        InlineErrorCard(
                          title: 'Could not load incidents',
                          message: state.errorMessage ?? 'Please try again.',
                          onRetry: widget.controller.refresh,
                        )
                      else if (state.isUnauthorized)
                        const SizedBox.shrink()
                      else if (items.isEmpty)
                        EmptyStateCard(
                          icon: Icons.hub_outlined,
                          title: _selectedStatus == 'all'
                              ? 'No incidents found'
                              : 'No matching incidents',
                          message: _selectedStatus == 'all'
                              ? 'No operational incidents are currently recorded in PostgreSQL.'
                              : 'No loaded incidents match the selected status filter.',
                        )
                      else
                        Card(
                          clipBehavior: Clip.antiAlias,
                          child: Column(
                            children: [
                              for (var i = 0; i < items.length; i++) ...[
                                InkWell(
                                  onTap: () => showIncidentDetailSheet(
                                    context,
                                    items[i],
                                  ),
                                  child: Padding(
                                    padding: const EdgeInsets.all(16),
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Row(
                                          children: [
                                            Text(
                                              'INC-${items[i].id}',
                                              style: const TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w700,
                                                color: AppColors.danger,
                                              ),
                                            ),
                                            const SizedBox(width: 8),
                                            Expanded(
                                              child: Text(
                                                items[i].title,
                                                style: const TextStyle(
                                                  fontSize: 14,
                                                  fontWeight: FontWeight.w600,
                                                  color: AppColors.ink,
                                                ),
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                              ),
                                            ),
                                            const SizedBox(width: 8),
                                            Text(
                                              DateFormatUtils.relativeTime(
                                                items[i].lastSeenAt,
                                              ),
                                              style: const TextStyle(
                                                fontSize: 11.5,
                                                color: AppColors.inkMuted,
                                              ),
                                            ),
                                          ],
                                        ),
                                        if (items[i].description != null &&
                                            items[i]
                                                .description!
                                                .trim()
                                                .isNotEmpty) ...[
                                          const SizedBox(height: 6),
                                          Text(
                                            items[i].description!,
                                            maxLines: 2,
                                            overflow: TextOverflow.ellipsis,
                                            style: const TextStyle(
                                              fontSize: 13,
                                              color: AppColors.inkSecondary,
                                              height: 1.4,
                                            ),
                                          ),
                                        ],
                                        const SizedBox(height: 10),
                                        Row(
                                          children: [
                                            Expanded(
                                              child: Wrap(
                                                spacing: 6,
                                                runSpacing: 6,
                                                children: [
                                                  StatusBadge.incidentStatus(
                                                    items[i].status,
                                                  ),
                                                  StatusBadge.severity(
                                                    items[i].severity,
                                                  ),
                                                  if (items[i].clusterLabel !=
                                                      null)
                                                    StatusBadge(
                                                      label:
                                                          'Cluster ${items[i].clusterLabel}',
                                                      color: AppColors.indigo,
                                                      backgroundColor:
                                                          AppColors.indigoSoft,
                                                    ),
                                                ],
                                              ),
                                            ),
                                            const Icon(
                                              Icons.chevron_right_rounded,
                                              size: 18,
                                              color: AppColors.inkSubtle,
                                            ),
                                          ],
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                                if (i < items.length - 1) const Divider(),
                              ],
                            ],
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}
