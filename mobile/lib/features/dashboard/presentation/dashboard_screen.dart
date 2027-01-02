import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/utils/date_format.dart';
import 'package:intellidesk_x/core/widgets/detail_sheets.dart';
import 'package:intellidesk_x/core/widgets/metric_card.dart';
import 'package:intellidesk_x/core/widgets/progress_bar.dart';
import 'package:intellidesk_x/core/widgets/responsive_layout.dart';
import 'package:intellidesk_x/core/widgets/section_header.dart';
import 'package:intellidesk_x/core/widgets/state_views.dart';
import 'package:intellidesk_x/core/widgets/status_badge.dart';
import 'package:intellidesk_x/data/models/incident_models.dart';
import 'package:intellidesk_x/data/models/intelligence_models.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';
import 'package:intellidesk_x/features/tickets/presentation/create_ticket_sheet.dart';

/// Real backend-backed overview dashboard for IntelliDesk X mobile.
class DashboardScreen extends StatelessWidget {
  const DashboardScreen({
    super.key,
    required this.config,
    required this.user,
    required this.controller,
    required this.onNavigateToTab,
    required this.onSignInAgain,
  });

  final AppConfig config;
  final UserModel user;
  final DashboardController controller;
  final ValueChanged<int> onNavigateToTab;
  final VoidCallback onSignInAgain;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        return ResponsiveLayout(
          builder: (context, sizeClass, _) {
            final isCompact = sizeClass == ScreenSizeClass.compact;
            final isExpanded = sizeClass == ScreenSizeClass.expanded;
            final padding = isCompact ? 16.0 : 24.0;

            return RefreshIndicator(
              color: AppColors.indigo,
              onRefresh: controller.refresh,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: EdgeInsets.all(padding),
                children: [
                  Center(
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(
                        maxWidth: AppConstants.maxContentWidth,
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          if (controller.hasUnauthorizedError) ...[
                            UnauthorizedBanner(
                              message: controller.unauthorizedMessage ??
                                  'Your access token is no longer valid. Please sign in again.',
                              onSignInAgain: onSignInAgain,
                            ),
                            const SizedBox(height: AppConstants.spaceMd),
                          ],
                          _WelcomeBanner(
                            user: user,
                            config: config,
                            lastUpdatedAt: controller.lastUpdatedAt,
                            isCompact: isCompact,
                            onCreateTicket: () => showCreateTicketSheet(
                              context,
                              controller: controller,
                            ),
                          ),
                          const SizedBox(height: AppConstants.spaceLg),
                          SectionHeader(
                            title: 'Operational Overview',
                            subtitle: controller.isStaff
                                ? 'Live workspace metrics from FastAPI'
                                : 'Your personal support ticket activity',
                            actionLabel:
                                controller.isRefreshing ? 'Refreshing…' : 'Refresh',
                            onAction: controller.isRefreshing
                                ? null
                                : controller.refresh,
                          ),
                          const SizedBox(height: 12),
                          _TicketKpiSection(
                            state: controller.ticketSummary,
                            crossAxisCount: isExpanded
                                ? 4
                                : isCompact
                                    ? 2
                                    : 2,
                            onRetry: controller.refresh,
                            onViewTickets: () => onNavigateToTab(1),
                          ),
                          if (controller.isStaff) ...[
                            const SizedBox(height: 12),
                            _StaffHighlightRow(
                              incidentState: controller.incidentSummary,
                              intelligenceState: controller.intelligenceOverview,
                              isCompact: isCompact,
                              onViewIncidents: () => onNavigateToTab(2),
                              onViewIntelligence: () => onNavigateToTab(3),
                            ),
                          ],
                          const SizedBox(height: AppConstants.spaceLg),
                          _BreakdownSection(
                            controller: controller,
                            isWide: !isCompact,
                          ),
                          const SizedBox(height: AppConstants.spaceLg),
                          SectionHeader(
                            title: 'Recent Tickets',
                            subtitle: controller.isStaff
                                ? 'Latest tickets submitted across your workspace'
                                : 'Your latest submitted support requests',
                            actionLabel: 'View all',
                            onAction: () => onNavigateToTab(1),
                          ),
                          const SizedBox(height: 10),
                          _RecentTicketsSection(
                            state: controller.tickets,
                            controller: controller,
                            currentUser: user,
                            onRetry: controller.refresh,
                          ),
                          if (controller.isStaff) ...[
                            const SizedBox(height: AppConstants.spaceLg),
                            SectionHeader(
                              title: 'Recent Incidents',
                              subtitle:
                                  'Clustered outages and active operational incidents',
                              actionLabel: 'View all',
                              onAction: () => onNavigateToTab(2),
                            ),
                            const SizedBox(height: 10),
                            _RecentIncidentsSection(
                              state: controller.incidents,
                              onRetry: controller.refresh,
                            ),
                          ],
                          const SizedBox(height: AppConstants.spaceLg),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }
}

class _WelcomeBanner extends StatelessWidget {
  const _WelcomeBanner({
    required this.user,
    required this.config,
    required this.lastUpdatedAt,
    required this.isCompact,
    required this.onCreateTicket,
  });

  final UserModel user;
  final AppConfig config;
  final DateTime? lastUpdatedAt;
  final bool isCompact;
  final VoidCallback onCreateTicket;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.obsidian,
        borderRadius: BorderRadius.circular(AppConstants.radiusLg),
        border: Border.all(color: AppColors.obsidianBorder),
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          Positioned(
            top: -48,
            right: -32,
            child: Container(
              width: 170,
              height: 170,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: AppColors.indigo.withValues(alpha: 0.24),
              ),
            ),
          ),
          Positioned(
            bottom: -54,
            left: -24,
            child: Container(
              width: 140,
              height: 140,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: AppColors.cyan.withValues(alpha: 0.14),
              ),
            ),
          ),
          Padding(
            padding: EdgeInsets.all(isCompact ? 18 : 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    StatusBadge(
                      label: user.displayRole.toUpperCase(),
                      color: const Color(0xFFA5B4FC),
                      backgroundColor: Colors.white.withValues(alpha: 0.08),
                      borderColor: Colors.white.withValues(alpha: 0.14),
                    ),
                    StatusBadge(
                      label: config.environment.displayName.toUpperCase(),
                      color: const Color(0xFF67E8F9),
                      backgroundColor: Colors.white.withValues(alpha: 0.06),
                      borderColor: Colors.white.withValues(alpha: 0.12),
                    ),
                    StatusBadge(
                      label: lastUpdatedAt == null ? 'Syncing' : 'Live',
                      color: const Color(0xFF67E8F9),
                      backgroundColor: AppColors.cyan.withValues(alpha: 0.12),
                      borderColor: AppColors.cyan.withValues(alpha: 0.28),
                      dot: true,
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Text(
                  user.fullName,
                  style: TextStyle(
                    fontSize: isCompact ? 22 : 26,
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.5,
                    color: Colors.white,
                    height: 1.15,
                  ),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 6),
                Text(
                  lastUpdatedAt == null
                      ? 'Connecting to live IntelliDesk X support intelligence…'
                      : 'Signed in as ${user.email} · Synced at ${DateFormatUtils.clockTime(lastUpdatedAt!)}',
                  style: const TextStyle(
                    fontSize: 12.5,
                    color: Color(0xFFCBD5E1),
                  ),
                ),
                const SizedBox(height: 16),
                FilledButton.icon(
                  key: const Key('dashboard_create_ticket_button'),
                  onPressed: onCreateTicket,
                  style: FilledButton.styleFrom(
                    backgroundColor: AppColors.indigo,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(
                      horizontal: 16,
                      vertical: 10,
                    ),
                  ),
                  icon: const Icon(Icons.add_rounded, size: 18),
                  label: const Text('Create Support Ticket'),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _TicketKpiSection extends StatelessWidget {
  const _TicketKpiSection({
    required this.state,
    required this.crossAxisCount,
    required this.onRetry,
    required this.onViewTickets,
  });

  final SectionState<TicketSummary> state;
  final int crossAxisCount;
  final VoidCallback onRetry;
  final VoidCallback onViewTickets;

  @override
  Widget build(BuildContext context) {
    if (state.isLoading || state.status == SectionStatus.idle) {
      return const SectionLoadingCard(label: 'Loading ticket metrics…');
    }

    if (state.status == SectionStatus.error) {
      return InlineErrorCard(
        title: 'Ticket metrics unavailable',
        message: state.errorMessage ?? 'Unable to load ticket summary.',
        onRetry: onRetry,
      );
    }

    if (state.isUnauthorized) {
      return const SizedBox.shrink();
    }

    final summary = state.data;
    if (summary == null) {
      return const EmptyStateCard(
        icon: Icons.confirmation_number_outlined,
        title: 'No ticket summary available',
        message: 'Ticket counts will appear once returned by the backend.',
      );
    }

    final cards = [
      MetricCard(
        label: 'Total Tickets',
        value: '${summary.total}',
        icon: Icons.confirmation_number_outlined,
        accentColor: AppColors.indigo,
        accentBackground: AppColors.indigoSoft,
        caption: '${summary.closed} closed',
        onTap: onViewTickets,
      ),
      MetricCard(
        label: 'Open',
        value: '${summary.open}',
        icon: Icons.mark_email_unread_outlined,
        accentColor: AppColors.info,
        accentBackground: AppColors.infoSoft,
        caption: 'Awaiting triage',
        onTap: onViewTickets,
      ),
      MetricCard(
        label: 'In Progress',
        value: '${summary.inProgress}',
        icon: Icons.pending_actions_rounded,
        accentColor: AppColors.warning,
        accentBackground: AppColors.warningSoft,
        caption: 'Active handling',
        onTap: onViewTickets,
      ),
      MetricCard(
        label: 'Resolved',
        value: '${summary.resolved}',
        icon: Icons.task_alt_rounded,
        accentColor: AppColors.success,
        accentBackground: AppColors.successSoft,
        caption: '${summary.resolutionRatePct.toStringAsFixed(0)}% resolved',
        onTap: onViewTickets,
      ),
    ];

    return _MetricGrid(cards: cards, columns: crossAxisCount);
  }
}

class _StaffHighlightRow extends StatelessWidget {
  const _StaffHighlightRow({
    required this.incidentState,
    required this.intelligenceState,
    required this.isCompact,
    required this.onViewIncidents,
    required this.onViewIntelligence,
  });

  final SectionState<IncidentSummary> incidentState;
  final SectionState<IntelligenceOverview> intelligenceState;
  final bool isCompact;
  final VoidCallback onViewIncidents;
  final VoidCallback onViewIntelligence;

  @override
  Widget build(BuildContext context) {
    final incidentSummary = incidentState.data;
    final overview = intelligenceState.data;

    final cards = <Widget>[
      MetricCard(
        label: 'Active Incidents',
        value: incidentSummary != null ? '${incidentSummary.activeCount}' : '—',
        icon: Icons.hub_outlined,
        accentColor: AppColors.danger,
        accentBackground: AppColors.dangerSoft,
        caption: incidentState.isLoading
            ? 'Loading…'
            : incidentSummary != null
                ? '${incidentSummary.bySeverity.critical} critical · ${incidentSummary.total} total'
                : 'Unavailable',
        onTap: onViewIncidents,
      ),
      MetricCard(
        label: 'AI Models Ready',
        value: overview != null
            ? '${overview.availableModelsCount}/${overview.models.length}'
            : '—',
        icon: Icons.auto_awesome_outlined,
        accentColor: AppColors.cyan,
        accentBackground: AppColors.cyanSoft,
        caption: intelligenceState.isLoading
            ? 'Checking status…'
            : overview != null
                ? '${overview.knowledge.totalChunks} knowledge chunks'
                : 'Unavailable',
        onTap: onViewIntelligence,
      ),
    ];

    return _MetricGrid(cards: cards, columns: isCompact ? 1 : 2);
  }
}

class _MetricGrid extends StatelessWidget {
  const _MetricGrid({
    required this.cards,
    required this.columns,
  });

  final List<Widget> cards;
  final int columns;

  @override
  Widget build(BuildContext context) {
    if (columns <= 1) {
      return Column(
        children: [
          for (var i = 0; i < cards.length; i++) ...[
            cards[i],
            if (i < cards.length - 1) const SizedBox(height: 12),
          ],
        ],
      );
    }

    final rows = <Widget>[];
    for (var i = 0; i < cards.length; i += columns) {
      final slice = cards.skip(i).take(columns).toList();
      rows.add(
        IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (var j = 0; j < columns; j++) ...[
                Expanded(
                  child: j < slice.length ? slice[j] : const SizedBox.shrink(),
                ),
                if (j < columns - 1) const SizedBox(width: 12),
              ],
            ],
          ),
        ),
      );
      if (i + columns < cards.length) {
        rows.add(const SizedBox(height: 12));
      }
    }
    return Column(children: rows);
  }
}

class _BreakdownSection extends StatelessWidget {
  const _BreakdownSection({
    required this.controller,
    required this.isWide,
  });

  final DashboardController controller;
  final bool isWide;

  @override
  Widget build(BuildContext context) {
    final ticketSummary = controller.ticketSummary.data;
    final incidentSummary = controller.incidentSummary.data;

    final ticketCard = ticketSummary == null
        ? null
        : _TicketDistributionCard(summary: ticketSummary);
    final incidentCard = controller.isStaff && incidentSummary != null
        ? _IncidentSeverityCard(summary: incidentSummary)
        : null;

    if (ticketCard == null && incidentCard == null) {
      return const SizedBox.shrink();
    }

    if (isWide && ticketCard != null && incidentCard != null) {
      return IntrinsicHeight(
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(child: ticketCard),
            const SizedBox(width: 12),
            Expanded(child: incidentCard),
          ],
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ?ticketCard,
        if (ticketCard != null && incidentCard != null)
          const SizedBox(height: 12),
        ?incidentCard,
      ],
    );
  }
}

class _TicketDistributionCard extends StatelessWidget {
  const _TicketDistributionCard({required this.summary});

  final TicketSummary summary;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Ticket Status Breakdown', style: theme.textTheme.titleMedium),
            const SizedBox(height: 4),
            Text(
              summary.total == 0
                  ? 'No tickets recorded yet.'
                  : 'Distribution across ${summary.total} ticket${summary.total == 1 ? '' : 's'}',
              style: theme.textTheme.bodyMedium?.copyWith(fontSize: 12),
            ),
            const SizedBox(height: 14),
            DistributionBar(
              label: 'Open',
              count: summary.open,
              total: summary.total,
              color: AppColors.info,
            ),
            const SizedBox(height: 10),
            DistributionBar(
              label: 'In Progress',
              count: summary.inProgress,
              total: summary.total,
              color: AppColors.warning,
            ),
            const SizedBox(height: 10),
            DistributionBar(
              label: 'Resolved',
              count: summary.resolved,
              total: summary.total,
              color: AppColors.success,
            ),
            const SizedBox(height: 10),
            DistributionBar(
              label: 'Closed',
              count: summary.closed,
              total: summary.total,
              color: AppColors.inkMuted,
            ),
          ],
        ),
      ),
    );
  }
}

class _IncidentSeverityCard extends StatelessWidget {
  const _IncidentSeverityCard({required this.summary});

  final IncidentSummary summary;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final severity = summary.bySeverity;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Incident Severity Breakdown', style: theme.textTheme.titleMedium),
            const SizedBox(height: 4),
            Text(
              summary.total == 0
                  ? 'No incidents discovered yet.'
                  : 'Grouped across ${summary.total} incident${summary.total == 1 ? '' : 's'}',
              style: theme.textTheme.bodyMedium?.copyWith(fontSize: 12),
            ),
            const SizedBox(height: 14),
            DistributionBar(
              label: 'Critical',
              count: severity.critical,
              total: summary.total,
              color: AppColors.danger,
            ),
            const SizedBox(height: 10),
            DistributionBar(
              label: 'High',
              count: severity.high,
              total: summary.total,
              color: AppColors.warning,
            ),
            const SizedBox(height: 10),
            DistributionBar(
              label: 'Medium',
              count: severity.medium,
              total: summary.total,
              color: AppColors.info,
            ),
            const SizedBox(height: 10),
            DistributionBar(
              label: 'Low',
              count: severity.low,
              total: summary.total,
              color: AppColors.inkMuted,
            ),
          ],
        ),
      ),
    );
  }
}

class _RecentTicketsSection extends StatelessWidget {
  const _RecentTicketsSection({
    required this.state,
    required this.controller,
    required this.currentUser,
    required this.onRetry,
  });

  final SectionState<List<TicketItem>> state;
  final DashboardController controller;
  final UserModel currentUser;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    if (state.isLoading || state.status == SectionStatus.idle) {
      return const SectionLoadingCard(label: 'Loading recent tickets…');
    }
    if (state.isUnauthorized) {
      return const SizedBox.shrink();
    }
    if (state.status == SectionStatus.error) {
      return InlineErrorCard(
        title: 'Unable to load recent tickets',
        message: state.errorMessage ?? 'Please try again shortly.',
        onRetry: onRetry,
      );
    }
    if (state.status == SectionStatus.empty || (state.data ?? []).isEmpty) {
      return const EmptyStateCard(
        icon: Icons.inbox_outlined,
        title: 'No tickets yet',
        message: 'Real support tickets from your IntelliDesk X workspace will appear here.',
      );
    }

    final items = state.data!.take(5).toList(growable: false);
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          for (var i = 0; i < items.length; i++) ...[
            _TicketRow(
              ticket: items[i],
              controller: controller,
              currentUser: currentUser,
            ),
            if (i < items.length - 1) const Divider(),
          ],
        ],
      ),
    );
  }
}

class _TicketRow extends StatelessWidget {
  const _TicketRow({
    required this.ticket,
    required this.controller,
    required this.currentUser,
  });

  final TicketItem ticket;
  final DashboardController controller;
  final UserModel currentUser;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: () => showTicketDetailSheet(
        context,
        ticket,
        controller: controller,
        currentUser: currentUser,
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  '#${ticket.id}',
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: AppColors.indigo,
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    ticket.subject,
                    style: const TextStyle(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w600,
                      color: AppColors.ink,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                const SizedBox(width: 8),
                Text(
                  DateFormatUtils.relativeTime(ticket.updatedAt),
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: AppColors.inkMuted,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                StatusBadge.ticketStatus(ticket.status),
                StatusBadge.priority(ticket.priority),
                if (ticket.queue != null && ticket.queue!.isNotEmpty)
                  StatusBadge(
                    label: ticket.queue!,
                    color: AppColors.inkSecondary,
                    backgroundColor: AppColors.surfaceSubtle,
                    borderColor: AppColors.line,
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _RecentIncidentsSection extends StatelessWidget {
  const _RecentIncidentsSection({
    required this.state,
    required this.onRetry,
  });

  final SectionState<List<IncidentItem>> state;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    if (state.isLoading || state.status == SectionStatus.idle) {
      return const SectionLoadingCard(label: 'Loading recent incidents…');
    }
    if (state.isUnauthorized || state.isRestricted) {
      return const SizedBox.shrink();
    }
    if (state.status == SectionStatus.error) {
      return InlineErrorCard(
        title: 'Unable to load recent incidents',
        message: state.errorMessage ?? 'Please try again shortly.',
        onRetry: onRetry,
      );
    }
    if (state.status == SectionStatus.empty || (state.data ?? []).isEmpty) {
      return const EmptyStateCard(
        icon: Icons.hub_outlined,
        title: 'No incidents reported',
        message: 'When incidents are created or discovered via DBSCAN clustering, they will appear here.',
      );
    }

    final items = state.data!.take(5).toList(growable: false);
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          for (var i = 0; i < items.length; i++) ...[
            _IncidentRow(incident: items[i]),
            if (i < items.length - 1) const Divider(),
          ],
        ],
      ),
    );
  }
}

class _IncidentRow extends StatelessWidget {
  const _IncidentRow({required this.incident});

  final IncidentItem incident;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: () => showIncidentDetailSheet(context, incident),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  'INC-${incident.id}',
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: AppColors.danger,
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    incident.title,
                    style: const TextStyle(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w600,
                      color: AppColors.ink,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                const SizedBox(width: 8),
                Text(
                  DateFormatUtils.relativeTime(incident.lastSeenAt),
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: AppColors.inkMuted,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                StatusBadge.incidentStatus(incident.status),
                StatusBadge.severity(incident.severity),
                if (incident.clusterLabel != null)
                  StatusBadge(
                    label: 'Cluster ${incident.clusterLabel}',
                    color: AppColors.indigo,
                    backgroundColor: AppColors.indigoSoft,
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
