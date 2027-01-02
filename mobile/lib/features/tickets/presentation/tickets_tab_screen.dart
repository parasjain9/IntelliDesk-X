import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/utils/date_format.dart';
import 'package:intellidesk_x/core/widgets/detail_sheets.dart';
import 'package:intellidesk_x/core/widgets/section_header.dart';
import 'package:intellidesk_x/core/widgets/state_views.dart';
import 'package:intellidesk_x/core/widgets/status_badge.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';
import 'package:intellidesk_x/features/tickets/presentation/create_ticket_sheet.dart';

/// Displays real support tickets fetched from `GET /api/v1/tickets` with
/// creation, search, status filtering, and role-authorized detail operations.
class TicketsTabScreen extends StatefulWidget {
  const TicketsTabScreen({
    super.key,
    required this.controller,
    required this.currentUser,
    required this.onSignInAgain,
  });

  final DashboardController controller;
  final UserModel currentUser;
  final VoidCallback onSignInAgain;

  @override
  State<TicketsTabScreen> createState() => _TicketsTabScreenState();
}

class _TicketsTabScreenState extends State<TicketsTabScreen> {
  String _selectedStatus = 'all';
  final _searchController = TextEditingController();
  String _query = '';

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  void _openCreateTicket() {
    showCreateTicketSheet(context, controller: widget.controller);
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final state = widget.controller.tickets;
        final summary = widget.controller.ticketSummary.data;
        final allTickets = state.data ?? const [];
        final normalizedQuery = _query.trim().toLowerCase();

        final filtered = allTickets.where((ticket) {
          final statusMatches = _selectedStatus == 'all' ||
              ticket.status.toLowerCase() == _selectedStatus;
          if (!statusMatches) return false;
          if (normalizedQuery.isEmpty) return true;
          return ticket.subject.toLowerCase().contains(normalizedQuery) ||
              ticket.description.toLowerCase().contains(normalizedQuery) ||
              (ticket.queue?.toLowerCase().contains(normalizedQuery) ?? false) ||
              (ticket.createdByName?.toLowerCase().contains(normalizedQuery) ??
                  false) ||
              '#${ticket.id}'.contains(normalizedQuery) ||
              '${ticket.id}'.contains(normalizedQuery);
        }).toList(growable: false);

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
                              'Please sign in again to access tickets.',
                          onSignInAgain: widget.onSignInAgain,
                        ),
                        const SizedBox(height: AppConstants.spaceMd),
                      ],
                      SectionHeader(
                        title: widget.controller.isStaff
                            ? 'Support Tickets'
                            : 'My Tickets',
                        subtitle: summary != null
                            ? '${summary.total} total · ${summary.open} open · ${summary.inProgress} in progress'
                            : 'Synced with IntelliDesk X backend',
                        actionLabel: 'Refresh',
                        onAction: widget.controller.isRefreshing
                            ? null
                            : widget.controller.refresh,
                      ),
                      const SizedBox(height: 12),
                      SizedBox(
                        height: 44,
                        child: FilledButton.icon(
                          key: const Key('tickets_create_button'),
                          onPressed: _openCreateTicket,
                          icon: const Icon(Icons.add_rounded, size: 18),
                          label: const Text('Create Support Ticket'),
                        ),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        key: const Key('tickets_search_field'),
                        controller: _searchController,
                        onChanged: (value) => setState(() => _query = value),
                        textInputAction: TextInputAction.search,
                        decoration: InputDecoration(
                          hintText: 'Search by subject, queue, or #ID',
                          prefixIcon: const Icon(
                            Icons.search_rounded,
                            size: 20,
                            color: AppColors.inkMuted,
                          ),
                          suffixIcon: _query.isEmpty
                              ? null
                              : IconButton(
                                  tooltip: 'Clear search',
                                  onPressed: () {
                                    _searchController.clear();
                                    setState(() => _query = '');
                                  },
                                  icon: const Icon(
                                    Icons.close_rounded,
                                    size: 18,
                                  ),
                                ),
                        ),
                      ),
                      const SizedBox(height: 10),
                      SingleChildScrollView(
                        scrollDirection: Axis.horizontal,
                        child: Row(
                          children: [
                            for (final filter in const [
                              ('all', 'All'),
                              ('open', 'Open'),
                              ('in_progress', 'In Progress'),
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
                        const SectionLoadingCard(label: 'Loading tickets…')
                      else if (state.status == SectionStatus.error)
                        InlineErrorCard(
                          title: 'Could not load tickets',
                          message: state.errorMessage ?? 'Please try again.',
                          onRetry: widget.controller.refresh,
                        )
                      else if (state.isUnauthorized)
                        const SizedBox.shrink()
                      else if (filtered.isEmpty)
                        EmptyStateCard(
                          icon: Icons.confirmation_number_outlined,
                          title: (_selectedStatus == 'all' &&
                                  normalizedQuery.isEmpty)
                              ? 'No tickets found'
                              : 'No matching tickets',
                          message: (_selectedStatus == 'all' &&
                                  normalizedQuery.isEmpty)
                              ? 'Create your first support ticket to get help from our team.'
                              : 'No loaded tickets match your current search or status filter.',
                          actionLabel: (_selectedStatus == 'all' &&
                                  normalizedQuery.isEmpty)
                              ? 'Create Support Ticket'
                              : null,
                          onAction: (_selectedStatus == 'all' &&
                                  normalizedQuery.isEmpty)
                              ? _openCreateTicket
                              : null,
                        )
                      else
                        Card(
                          clipBehavior: Clip.antiAlias,
                          child: Column(
                            children: [
                              for (var i = 0; i < filtered.length; i++) ...[
                                InkWell(
                                  onTap: () => showTicketDetailSheet(
                                    context,
                                    filtered[i],
                                    controller: widget.controller,
                                    currentUser: widget.currentUser,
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
                                              '#${filtered[i].id}',
                                              style: const TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w700,
                                                color: AppColors.indigo,
                                              ),
                                            ),
                                            const SizedBox(width: 8),
                                            Expanded(
                                              child: Text(
                                                filtered[i].subject,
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
                                              DateFormatUtils.shortDate(
                                                filtered[i].createdAt,
                                              ),
                                              style: const TextStyle(
                                                fontSize: 11.5,
                                                color: AppColors.inkMuted,
                                              ),
                                            ),
                                          ],
                                        ),
                                        if (widget.controller.isStaff) ...[
                                          const SizedBox(height: 4),
                                          Text(
                                            'From ${filtered[i].customerLabel} · ${filtered[i].assigneeLabel}',
                                            style: const TextStyle(
                                              fontSize: 12,
                                              color: AppColors.inkMuted,
                                            ),
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                          ),
                                        ],
                                        const SizedBox(height: 6),
                                        Text(
                                          filtered[i].description,
                                          maxLines: 2,
                                          overflow: TextOverflow.ellipsis,
                                          style: const TextStyle(
                                            fontSize: 13,
                                            color: AppColors.inkSecondary,
                                            height: 1.4,
                                          ),
                                        ),
                                        const SizedBox(height: 10),
                                        Row(
                                          children: [
                                            Expanded(
                                              child: Wrap(
                                                spacing: 6,
                                                runSpacing: 6,
                                                children: [
                                                  StatusBadge.ticketStatus(
                                                    filtered[i].status,
                                                  ),
                                                  StatusBadge.priority(
                                                    filtered[i].priority,
                                                  ),
                                                  if (filtered[i].queue != null &&
                                                      filtered[i]
                                                          .queue!
                                                          .isNotEmpty)
                                                    StatusBadge(
                                                      label: filtered[i].queue!,
                                                      color: AppColors
                                                          .inkSecondary,
                                                      backgroundColor: AppColors
                                                          .surfaceSubtle,
                                                      borderColor:
                                                          AppColors.line,
                                                    ),
                                                  if (filtered[i].hasResolution)
                                                    const StatusBadge(
                                                      label: 'Responded',
                                                      color: AppColors.success,
                                                      backgroundColor:
                                                          AppColors.successSoft,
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
                                if (i < filtered.length - 1) const Divider(),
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
