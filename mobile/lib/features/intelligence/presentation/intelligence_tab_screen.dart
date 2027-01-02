import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/widgets/metric_card.dart';
import 'package:intellidesk_x/core/widgets/progress_bar.dart';
import 'package:intellidesk_x/core/widgets/section_header.dart';
import 'package:intellidesk_x/core/widgets/state_views.dart';
import 'package:intellidesk_x/core/widgets/status_badge.dart';
import 'package:intellidesk_x/data/models/intelligence_models.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';

/// Displays real AI model availability and support intelligence overview for staff.
class IntelligenceTabScreen extends StatelessWidget {
  const IntelligenceTabScreen({
    super.key,
    required this.controller,
    required this.onSignInAgain,
  });

  final DashboardController controller;
  final VoidCallback onSignInAgain;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        if (!controller.isStaff || controller.intelligenceOverview.isRestricted) {
          return ListView(
            padding: const EdgeInsets.all(20),
            children: const [
              EmptyStateCard(
                icon: Icons.auto_awesome_outlined,
                title: 'Staff access required',
                message:
                    'AI model status, RAG knowledge insights, and queue intelligence are available to Support Agents and Administrators.',
              ),
            ],
          );
        }

        final state = controller.intelligenceOverview;
        final overview = state.data;

        return RefreshIndicator(
          color: AppColors.indigo,
          onRefresh: controller.refresh,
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
                              'Please sign in again to view AI Intelligence.',
                          onSignInAgain: onSignInAgain,
                        ),
                        const SizedBox(height: AppConstants.spaceMd),
                      ],
                      SectionHeader(
                        title: 'AI Intelligence',
                        subtitle: overview != null
                            ? '${overview.availableModelsCount} of ${overview.models.length} ML/RAG capabilities ready'
                            : 'Live model availability and knowledge insights',
                        actionLabel: 'Refresh',
                        onAction: controller.isRefreshing
                            ? null
                            : controller.refresh,
                      ),
                      const SizedBox(height: 14),
                      if (state.isLoading || state.status == SectionStatus.idle)
                        const SectionLoadingCard(
                          label: 'Checking AI services & analytics…',
                        )
                      else if (state.status == SectionStatus.error)
                        InlineErrorCard(
                          title: 'Could not load AI Intelligence',
                          message: state.errorMessage ?? 'Please try again.',
                          onRetry: controller.refresh,
                        )
                      else if (state.isUnauthorized || overview == null)
                        const SizedBox.shrink()
                      else ...[
                        Row(
                          children: [
                            Expanded(
                              child: MetricCard(
                                label: '7-Day Volume',
                                value: '${overview.tickets.recent7dCount}',
                                icon: Icons.trending_up_rounded,
                                accentColor: AppColors.indigo,
                                accentBackground: AppColors.indigoSoft,
                                caption:
                                    '${overview.tickets.resolutionRatePct.toStringAsFixed(0)}% resolved',
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: MetricCard(
                                label: 'Knowledge Base',
                                value: '${overview.knowledge.totalDocuments}',
                                icon: Icons.menu_book_outlined,
                                accentColor: AppColors.cyan,
                                accentBackground: AppColors.cyanSoft,
                                caption:
                                    '${overview.knowledge.totalChunks} indexed chunks',
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: MetricCard(
                                label: 'DBSCAN Clusters',
                                value:
                                    '${overview.incidents.discoveredClusterCount}',
                                icon: Icons.hub_outlined,
                                accentColor: AppColors.warning,
                                accentBackground: AppColors.warningSoft,
                                caption:
                                    '${overview.incidents.total} total incidents',
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: MetricCard(
                                label: 'Unlinked Tickets',
                                value:
                                    '${overview.tickets.unassignedToIncidentCount}',
                                icon: Icons.link_off_rounded,
                                accentColor: AppColors.info,
                                accentBackground: AppColors.infoSoft,
                                caption: 'Eligible for clustering',
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: AppConstants.spaceLg),
                        const SectionHeader(
                          title: 'Model Availability',
                          subtitle: 'Reported directly by backend service checks',
                        ),
                        const SizedBox(height: 10),
                        Card(
                          clipBehavior: Clip.antiAlias,
                          child: Column(
                            children: [
                              for (var i = 0; i < overview.models.length; i++) ...[
                                Padding(
                                  padding: const EdgeInsets.all(14),
                                  child: Row(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Expanded(
                                        child: Column(
                                          crossAxisAlignment:
                                              CrossAxisAlignment.start,
                                          children: [
                                            Text(
                                              overview.models[i].name,
                                              style: const TextStyle(
                                                fontSize: 13.5,
                                                fontWeight: FontWeight.w600,
                                                color: AppColors.ink,
                                              ),
                                            ),
                                            const SizedBox(height: 3),
                                            Text(
                                              overview.models[i].modelName,
                                              style: const TextStyle(
                                                fontSize: 11.5,
                                                color: AppColors.inkMuted,
                                              ),
                                            ),
                                            const SizedBox(height: 4),
                                            Text(
                                              overview.models[i].statusDetail,
                                              style: const TextStyle(
                                                fontSize: 12,
                                                color: AppColors.inkSecondary,
                                              ),
                                            ),
                                            if (overview.models[i].available) ...[
                                              const SizedBox(height: 6),
                                              StatusBadge(
                                                label: overview.models[i]
                                                        .confidenceSupported
                                                    ? 'Calibrated probabilities'
                                                    : 'No probabilities',
                                                color: overview.models[i]
                                                        .confidenceSupported
                                                    ? AppColors.info
                                                    : AppColors.inkMuted,
                                                backgroundColor: overview
                                                        .models[i]
                                                        .confidenceSupported
                                                    ? AppColors.infoSoft
                                                    : AppColors.surfaceSubtle,
                                                borderColor: overview
                                                        .models[i]
                                                        .confidenceSupported
                                                    ? null
                                                    : AppColors.line,
                                              ),
                                            ],
                                          ],
                                        ),
                                      ),
                                      const SizedBox(width: 10),
                                      StatusBadge(
                                        label: overview.models[i].available
                                            ? 'Available'
                                            : 'Unavailable',
                                        color: overview.models[i].available
                                            ? AppColors.success
                                            : AppColors.warning,
                                        backgroundColor:
                                            overview.models[i].available
                                                ? AppColors.successSoft
                                                : AppColors.warningSoft,
                                        dot: true,
                                      ),
                                    ],
                                  ),
                                ),
                                if (i < overview.models.length - 1)
                                  const Divider(),
                              ],
                            ],
                          ),
                        ),
                        if (overview.tickets.byQueue.isNotEmpty) ...[
                          const SizedBox(height: AppConstants.spaceLg),
                          _BreakdownCard(
                            title: 'Tickets by Queue',
                            items: overview.tickets.byQueue,
                            total: overview.tickets.total,
                            color: AppColors.indigo,
                          ),
                        ],
                        if (overview.tickets.byPriority.isNotEmpty) ...[
                          const SizedBox(height: 12),
                          _BreakdownCard(
                            title: 'Tickets by Priority',
                            items: overview.tickets.byPriority,
                            total: overview.tickets.total,
                            color: AppColors.warning,
                          ),
                        ],
                        if (overview.tickets.bySentiment.isNotEmpty) ...[
                          const SizedBox(height: 12),
                          _BreakdownCard(
                            title: 'Tickets by Sentiment',
                            items: overview.tickets.bySentiment,
                            total: overview.tickets.total,
                            color: AppColors.cyan,
                          ),
                        ],
                        if (overview.tickets.byLanguage.isNotEmpty) ...[
                          const SizedBox(height: 12),
                          _BreakdownCard(
                            title: 'Tickets by Language',
                            items: overview.tickets.byLanguage,
                            total: overview.tickets.total,
                            color: AppColors.success,
                          ),
                        ],
                        if (overview.datasetLimitations.isNotEmpty) ...[
                          const SizedBox(height: AppConstants.spaceLg),
                          Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Row(
                                    children: [
                                      Icon(
                                        Icons.info_outline_rounded,
                                        size: 17,
                                        color: AppColors.inkMuted,
                                      ),
                                      SizedBox(width: 8),
                                      Text(
                                        'Known Model Notes',
                                        style: TextStyle(
                                          fontSize: 13.5,
                                          fontWeight: FontWeight.w600,
                                          color: AppColors.ink,
                                        ),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 8),
                                  for (final note
                                      in overview.datasetLimitations) ...[
                                    Padding(
                                      padding: const EdgeInsets.only(bottom: 6),
                                      child: Text(
                                        '• $note',
                                        style: const TextStyle(
                                          fontSize: 12.5,
                                          color: AppColors.inkSecondary,
                                          height: 1.4,
                                        ),
                                      ),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ),
                        ],
                      ],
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

class _BreakdownCard extends StatelessWidget {
  const _BreakdownCard({
    required this.title,
    required this.items,
    required this.total,
    required this.color,
  });

  final String title;
  final List<CountBreakdown> items;
  final int total;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.w600,
                color: AppColors.ink,
              ),
            ),
            const SizedBox(height: 12),
            for (var i = 0; i < items.length; i++) ...[
              DistributionBar(
                label: items[i].label,
                count: items[i].count,
                total: total,
                color: color,
              ),
              if (i < items.length - 1) const SizedBox(height: 10),
            ],
          ],
        ),
      ),
    );
  }
}
