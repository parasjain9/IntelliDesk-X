import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/core/utils/date_format.dart';
import 'package:intellidesk_x/core/widgets/status_badge.dart';
import 'package:intellidesk_x/data/models/incident_models.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';

/// Opens a polished bottom sheet displaying real backend ticket details and
/// role-authorized staff operations (claim, assign, status update, response).
Future<void> showTicketDetailSheet(
  BuildContext context,
  TicketItem ticket, {
  DashboardController? controller,
  UserModel? currentUser,
}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (context) => DraggableScrollableSheet(
      initialChildSize: 0.72,
      minChildSize: 0.45,
      maxChildSize: 0.94,
      expand: false,
      builder: (context, scrollController) => _TicketDetailBody(
        initialTicket: ticket,
        scrollController: scrollController,
        controller: controller,
        currentUser: currentUser,
      ),
    ),
  );
}

/// Opens a polished bottom sheet displaying real backend incident details.
Future<void> showIncidentDetailSheet(
  BuildContext context,
  IncidentItem incident,
) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (context) => DraggableScrollableSheet(
      initialChildSize: 0.56,
      minChildSize: 0.35,
      maxChildSize: 0.88,
      expand: false,
      builder: (context, scrollController) => _IncidentDetailBody(
        incident: incident,
        scrollController: scrollController,
      ),
    ),
  );
}

class _TicketDetailBody extends StatefulWidget {
  const _TicketDetailBody({
    required this.initialTicket,
    required this.scrollController,
    this.controller,
    this.currentUser,
  });

  final TicketItem initialTicket;
  final ScrollController scrollController;
  final DashboardController? controller;
  final UserModel? currentUser;

  @override
  State<_TicketDetailBody> createState() => _TicketDetailBodyState();
}

class _TicketDetailBodyState extends State<_TicketDetailBody> {
  late TicketItem _ticket;
  late String _status;
  late String _priority;
  late String _queue;
  late final TextEditingController _resolutionController;

  bool _isSaving = false;
  String? _actionError;
  String? _actionSuccess;

  List<AgentOption> _agents = const [];
  bool _loadingAgents = false;
  int? _selectedAgentId;

  bool get _isStaff {
    final role = widget.currentUser?.role.toLowerCase();
    return role == 'agent' || role == 'admin';
  }

  bool get _isAdmin => widget.currentUser?.role.toLowerCase() == 'admin';
  bool get _isAgent => widget.currentUser?.role.toLowerCase() == 'agent';

  bool get _canClaimUnassigned =>
      widget.controller != null && _isAgent && _ticket.assignedToId == null;

  bool get _canEditTicket {
    if (widget.controller == null) return false;
    if (_isAdmin) return true;
    return _isAgent && _ticket.assignedToId == widget.currentUser?.id;
  }

  bool get _assignedToOtherAgent =>
      _isAgent &&
      _ticket.assignedToId != null &&
      _ticket.assignedToId != widget.currentUser?.id;

  @override
  void initState() {
    super.initState();
    _ticket = widget.initialTicket;
    _status = _ticket.status;
    _priority = _ticket.priority ?? 'medium';
    _queue = (_ticket.queue != null && _ticket.queue!.isNotEmpty)
        ? _ticket.queue!
        : kTicketQueues.first;
    _selectedAgentId = _ticket.assignedToId;
    _resolutionController =
        TextEditingController(text: _ticket.resolution ?? '');

    if (_isAdmin && widget.controller != null) {
      _loadAgents();
    }
  }

  @override
  void dispose() {
    _resolutionController.dispose();
    super.dispose();
  }

  Future<void> _loadAgents() async {
    setState(() => _loadingAgents = true);
    try {
      final list = await widget.controller!.getActiveAgents();
      if (!mounted) return;
      setState(() {
        _agents = list;
        _loadingAgents = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() => _loadingAgents = false);
    }
  }

  Future<void> _claimTicket() async {
    final ctrl = widget.controller;
    if (ctrl == null) return;
    setState(() {
      _isSaving = true;
      _actionError = null;
      _actionSuccess = null;
    });
    try {
      final updated = await ctrl.claimTicket(_ticket.id);
      if (!mounted) return;
      setState(() {
        _ticket = updated;
        _selectedAgentId = updated.assignedToId;
        _isSaving = false;
        _actionSuccess = 'Ticket #${updated.id} is now assigned to you.';
      });
    } on AppFailure catch (err) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _actionError = err.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _actionError = 'Unable to claim this ticket right now.';
      });
    }
  }

  Future<void> _assignTicket(int? agentId) async {
    final ctrl = widget.controller;
    if (ctrl == null) return;
    setState(() {
      _isSaving = true;
      _actionError = null;
      _actionSuccess = null;
    });
    try {
      final updated = await ctrl.assignTicket(
        ticketId: _ticket.id,
        assignedToId: agentId,
      );
      if (!mounted) return;
      setState(() {
        _ticket = updated;
        _selectedAgentId = updated.assignedToId;
        _isSaving = false;
        _actionSuccess = updated.assignedToId == null
            ? 'Ticket unassigned.'
            : 'Assigned to ${updated.assigneeLabel}.';
      });
    } on AppFailure catch (err) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _actionError = err.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _actionError = 'Unable to update assignment right now.';
      });
    }
  }

  Future<void> _saveStaffUpdate() async {
    final ctrl = widget.controller;
    if (ctrl == null) return;
    setState(() {
      _isSaving = true;
      _actionError = null;
      _actionSuccess = null;
    });
    try {
      final updated = await ctrl.updateTicket(
        ticketId: _ticket.id,
        status: _status,
        priority: _priority,
        queue: _queue,
        resolution: _resolutionController.text.trim(),
      );
      if (!mounted) return;
      setState(() {
        _ticket = updated;
        _status = updated.status;
        _priority = updated.priority ?? _priority;
        _queue = updated.queue ?? _queue;
        _resolutionController.text = updated.resolution ?? '';
        _isSaving = false;
        _actionSuccess =
            'Saved update — status is now ${updated.displayStatus}.';
      });
    } on AppFailure catch (err) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _actionError = err.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _actionError = 'Unable to save ticket update right now.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final queueOptions = kTicketQueues.contains(_queue)
        ? kTicketQueues
        : [...kTicketQueues, _queue];

    return ListView(
      controller: widget.scrollController,
      padding: EdgeInsets.fromLTRB(
        20,
        12,
        20,
        28 + MediaQuery.of(context).viewInsets.bottom,
      ),
      children: [
        const _SheetHandle(),
        const SizedBox(height: 16),
        Row(
          children: [
            StatusBadge(
              label: 'TICKET #${_ticket.id}',
              color: AppColors.indigo,
              backgroundColor: AppColors.indigoSoft,
            ),
            const Spacer(),
            IconButton(
              tooltip: 'Close',
              onPressed: () => Navigator.of(context).pop(),
              icon: const Icon(Icons.close_rounded, size: 20),
            ),
          ],
        ),
        const SizedBox(height: 10),
        Text(_ticket.subject, style: theme.textTheme.titleLarge),
        const SizedBox(height: 10),
        Wrap(
          spacing: 6,
          runSpacing: 6,
          children: [
            StatusBadge.ticketStatus(_ticket.status),
            StatusBadge.priority(_ticket.priority),
            if (_ticket.queue != null && _ticket.queue!.isNotEmpty)
              StatusBadge(
                label: _ticket.queue!,
                color: AppColors.inkSecondary,
                backgroundColor: AppColors.surfaceSubtle,
                borderColor: AppColors.line,
              ),
            if (_ticket.sentiment != null && _ticket.sentiment!.isNotEmpty)
              StatusBadge(
                label: 'Sentiment: ${_ticket.sentiment!}',
                color: AppColors.info,
                backgroundColor: AppColors.infoSoft,
              ),
          ],
        ),
        const SizedBox(height: 18),
        _StatusTracker(status: _ticket.status),
        const SizedBox(height: 18),
        const _DetailSectionLabel('Description'),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: AppColors.canvas,
            borderRadius: BorderRadius.circular(AppConstants.radiusSm),
            border: Border.all(color: AppColors.line),
          ),
          child: Text(
            _ticket.description,
            style: const TextStyle(
              fontSize: 13.5,
              height: 1.5,
              color: AppColors.inkSecondary,
            ),
          ),
        ),
        const SizedBox(height: 16),
        const _DetailSectionLabel('Support Team Response'),
        const SizedBox(height: 6),
        if (_ticket.hasResolution)
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.successSoft,
              borderRadius: BorderRadius.circular(AppConstants.radiusSm),
              border: Border.all(color: const Color(0xFF99F6E4)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(
                      Icons.support_agent_rounded,
                      size: 16,
                      color: AppColors.success,
                    ),
                    const SizedBox(width: 6),
                    Text(
                      _ticket.assigneeLabel,
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: AppColors.success,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  _ticket.resolution!,
                  style: const TextStyle(
                    fontSize: 13.5,
                    height: 1.5,
                    color: AppColors.ink,
                  ),
                ),
              ],
            ),
          )
        else
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.surfaceSubtle,
              borderRadius: BorderRadius.circular(AppConstants.radiusSm),
              border: Border.all(color: AppColors.line),
            ),
            child: const Row(
              children: [
                Icon(
                  Icons.hourglass_empty_rounded,
                  size: 16,
                  color: AppColors.inkMuted,
                ),
                SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Awaiting response from a support agent.',
                    style: TextStyle(
                      fontSize: 13,
                      color: AppColors.inkMuted,
                    ),
                  ),
                ),
              ],
            ),
          ),
        if (_actionError != null) ...[
          const SizedBox(height: 14),
          _InlineNotice(message: _actionError!, isError: true),
        ] else if (_actionSuccess != null) ...[
          const SizedBox(height: 14),
          _InlineNotice(message: _actionSuccess!, isError: false),
        ],
        if (_canClaimUnassigned) ...[
          const SizedBox(height: 18),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.indigoSoft,
              borderRadius: BorderRadius.circular(AppConstants.radiusSm),
              border: Border.all(color: AppColors.indigo.withValues(alpha: 0.2)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'Unassigned incoming ticket',
                  style: TextStyle(
                    fontSize: 13.5,
                    fontWeight: FontWeight.w600,
                    color: AppColors.ink,
                  ),
                ),
                const SizedBox(height: 4),
                const Text(
                  'Claim this ticket to update its status and send an official response.',
                  style: TextStyle(
                    fontSize: 12.5,
                    color: AppColors.inkSecondary,
                  ),
                ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  key: const Key('claim_ticket_button'),
                  onPressed: _isSaving ? null : _claimTicket,
                  icon: _isSaving
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        )
                      : const Icon(Icons.assignment_ind_outlined, size: 18),
                  label: const Text('Claim & Assign to Me'),
                ),
              ],
            ),
          ),
        ],
        if (_assignedToOtherAgent) ...[
          const SizedBox(height: 16),
          _InlineNotice(
            message:
                'This ticket is assigned to ${_ticket.assigneeLabel}. Only the assigned agent or an admin can update it.',
            isError: false,
            neutral: true,
          ),
        ],
        if (_isAdmin && widget.controller != null) ...[
          const SizedBox(height: 18),
          const _DetailSectionLabel('Assign Agent (Admin)'),
          const SizedBox(height: 8),
          if (_loadingAgents)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 8),
              child: LinearProgressIndicator(color: AppColors.indigo),
            )
          else
            DropdownButtonFormField<int?>(
              key: const Key('assign_agent_dropdown'),
              isExpanded: true,
              initialValue: _agents.any((a) => a.id == _selectedAgentId)
                  ? _selectedAgentId
                  : null,
              decoration: const InputDecoration(
                hintText: 'Select an active agent',
                prefixIcon: Icon(Icons.support_agent_outlined, size: 19),
              ),
              items: [
                const DropdownMenuItem<int?>(
                  value: null,
                  child: Text('Unassigned'),
                ),
                for (final agent in _agents)
                  DropdownMenuItem<int?>(
                    value: agent.id,
                    child: Text(
                      '${agent.fullName} (${agent.email})',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
              ],
              onChanged: _isSaving ? null : _assignTicket,
            ),
        ],
        if (_canEditTicket) ...[
          const SizedBox(height: 20),
          const _DetailSectionLabel('Staff Response & Status Update'),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Status',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: AppColors.inkSecondary,
                      ),
                    ),
                    const SizedBox(height: 5),
                    DropdownButtonFormField<String>(
                      key: const Key('staff_status_dropdown'),
                      isExpanded: true,
                      initialValue: _status,
                      items: const [
                        DropdownMenuItem(value: 'open', child: Text('Open')),
                        DropdownMenuItem(
                          value: 'in_progress',
                          child: Text('In Progress'),
                        ),
                        DropdownMenuItem(
                          value: 'resolved',
                          child: Text('Resolved'),
                        ),
                        DropdownMenuItem(value: 'closed', child: Text('Closed')),
                      ],
                      onChanged: _isSaving
                          ? null
                          : (value) {
                              if (value != null) setState(() => _status = value);
                            },
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Priority',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: AppColors.inkSecondary,
                      ),
                    ),
                    const SizedBox(height: 5),
                    DropdownButtonFormField<String>(
                      key: const Key('staff_priority_dropdown'),
                      isExpanded: true,
                      initialValue: _priority,
                      items: const [
                        DropdownMenuItem(value: 'low', child: Text('Low')),
                        DropdownMenuItem(value: 'medium', child: Text('Medium')),
                        DropdownMenuItem(value: 'high', child: Text('High')),
                        DropdownMenuItem(value: 'urgent', child: Text('Urgent')),
                      ],
                      onChanged: _isSaving
                          ? null
                          : (value) {
                              if (value != null) {
                                setState(() => _priority = value);
                              }
                            },
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          const Text(
            'Queue / Category',
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: AppColors.inkSecondary,
            ),
          ),
          const SizedBox(height: 5),
          DropdownButtonFormField<String>(
            key: const Key('staff_queue_dropdown'),
            isExpanded: true,
            initialValue: _queue,
            items: [
              for (final q in queueOptions)
                DropdownMenuItem(
                  value: q,
                  child: Text(q, maxLines: 1, overflow: TextOverflow.ellipsis),
                ),
            ],
            onChanged: _isSaving
                ? null
                : (value) {
                    if (value != null) setState(() => _queue = value);
                  },
          ),
          const SizedBox(height: 12),
          const Text(
            'Response / Resolution',
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: AppColors.inkSecondary,
            ),
          ),
          const SizedBox(height: 5),
          TextField(
            key: const Key('staff_resolution_field'),
            controller: _resolutionController,
            enabled: !_isSaving,
            minLines: 3,
            maxLines: 5,
            decoration: const InputDecoration(
              hintText: 'Write an official reply or resolution for the customer…',
            ),
          ),
          const SizedBox(height: 14),
          SizedBox(
            height: 46,
            child: FilledButton.icon(
              key: const Key('staff_save_update_button'),
              onPressed: _isSaving ? null : _saveStaffUpdate,
              icon: _isSaving
                  ? const SizedBox(
                      width: 17,
                      height: 17,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: Colors.white,
                      ),
                    )
                  : const Icon(Icons.save_outlined, size: 18),
              label: Text(_isSaving ? 'Saving…' : 'Save Update'),
            ),
          ),
        ],
        const SizedBox(height: 18),
        const _DetailSectionLabel('Metadata'),
        const SizedBox(height: 8),
        _MetaGrid(
          items: [
            if (_isStaff) ('Customer', _ticket.customerLabel),
            if (_isStaff &&
                _ticket.createdByEmail != null &&
                _ticket.createdByEmail!.isNotEmpty)
              ('Customer Email', _ticket.createdByEmail!),
            ('Assigned Agent', _ticket.assigneeLabel),
            ('Created', DateFormatUtils.shortDate(_ticket.createdAt)),
            ('Updated', DateFormatUtils.relativeTime(_ticket.updatedAt)),
            ('Language', _ticket.language?.toUpperCase() ?? 'Not specified'),
            (
              'Incident Link',
              _ticket.incidentId != null ? 'INC-${_ticket.incidentId}' : 'None',
            ),
          ],
        ),
      ],
    );
  }
}

class _StatusTracker extends StatelessWidget {
  const _StatusTracker({required this.status});

  final String status;

  @override
  Widget build(BuildContext context) {
    final currentIndex = switch (status.toLowerCase()) {
      'open' => 0,
      'in_progress' => 1,
      'resolved' => 2,
      'closed' => 3,
      _ => 0,
    };
    const steps = ['Open', 'In Progress', 'Resolved', 'Closed'];

    return Row(
      children: [
        for (var i = 0; i < steps.length; i++) ...[
          Expanded(
            child: Column(
              children: [
                Container(
                  height: 5,
                  decoration: BoxDecoration(
                    color: i <= currentIndex
                        ? AppColors.indigo
                        : AppColors.surfaceSubtle,
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
                const SizedBox(height: 5),
                Text(
                  steps[i],
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 10.5,
                    fontWeight: i == currentIndex
                        ? FontWeight.w700
                        : FontWeight.w500,
                    color: i <= currentIndex
                        ? AppColors.ink
                        : AppColors.inkSubtle,
                  ),
                ),
              ],
            ),
          ),
          if (i < steps.length - 1) const SizedBox(width: 6),
        ],
      ],
    );
  }
}

class _InlineNotice extends StatelessWidget {
  const _InlineNotice({
    required this.message,
    required this.isError,
    this.neutral = false,
  });

  final String message;
  final bool isError;
  final bool neutral;

  @override
  Widget build(BuildContext context) {
    final (bg, fg, icon) = neutral
        ? (
            AppColors.surfaceSubtle,
            AppColors.inkSecondary,
            Icons.info_outline_rounded,
          )
        : isError
            ? (
                AppColors.dangerSoft,
                AppColors.danger,
                Icons.error_outline_rounded,
              )
            : (
                AppColors.successSoft,
                AppColors.success,
                Icons.check_circle_outline_rounded,
              );

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AppConstants.radiusSm),
        border: Border.all(color: fg.withValues(alpha: 0.25)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 17, color: fg),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message,
              style: TextStyle(
                fontSize: 12.5,
                fontWeight: FontWeight.w500,
                color: fg,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _IncidentDetailBody extends StatelessWidget {
  const _IncidentDetailBody({
    required this.incident,
    required this.scrollController,
  });

  final IncidentItem incident;
  final ScrollController scrollController;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return ListView(
      controller: scrollController,
      padding: const EdgeInsets.fromLTRB(20, 12, 20, 28),
      children: [
        const _SheetHandle(),
        const SizedBox(height: 16),
        Row(
          children: [
            StatusBadge(
              label: 'INC-${incident.id}',
              color: AppColors.danger,
              backgroundColor: AppColors.dangerSoft,
            ),
            const Spacer(),
            IconButton(
              tooltip: 'Close',
              onPressed: () => Navigator.of(context).pop(),
              icon: const Icon(Icons.close_rounded, size: 20),
            ),
          ],
        ),
        const SizedBox(height: 10),
        Text(incident.title, style: theme.textTheme.titleLarge),
        const SizedBox(height: 10),
        Wrap(
          spacing: 6,
          runSpacing: 6,
          children: [
            StatusBadge.incidentStatus(incident.status),
            StatusBadge.severity(incident.severity),
            if (incident.clusterLabel != null)
              StatusBadge(
                label: 'DBSCAN Cluster ${incident.clusterLabel}',
                color: AppColors.indigo,
                backgroundColor: AppColors.indigoSoft,
              ),
          ],
        ),
        if (incident.description != null &&
            incident.description!.trim().isNotEmpty) ...[
          const SizedBox(height: 18),
          const _DetailSectionLabel('Summary'),
          const SizedBox(height: 6),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.canvas,
              borderRadius: BorderRadius.circular(AppConstants.radiusSm),
              border: Border.all(color: AppColors.line),
            ),
            child: Text(
              incident.description!,
              style: const TextStyle(
                fontSize: 13.5,
                height: 1.5,
                color: AppColors.inkSecondary,
              ),
            ),
          ),
        ],
        const SizedBox(height: 18),
        const _DetailSectionLabel('Timeline & Metadata'),
        const SizedBox(height: 8),
        _MetaGrid(
          items: [
            ('First seen', DateFormatUtils.shortDate(incident.firstSeenAt)),
            ('Last seen', DateFormatUtils.relativeTime(incident.lastSeenAt)),
            ('Created', DateFormatUtils.shortDate(incident.createdAt)),
            ('Updated', DateFormatUtils.relativeTime(incident.updatedAt)),
          ],
        ),
      ],
    );
  }
}

class _SheetHandle extends StatelessWidget {
  const _SheetHandle();

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Container(
        width: 38,
        height: 4,
        decoration: BoxDecoration(
          color: AppColors.lineStrong,
          borderRadius: BorderRadius.circular(999),
        ),
      ),
    );
  }
}

class _DetailSectionLabel extends StatelessWidget {
  const _DetailSectionLabel(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Text(
      text.toUpperCase(),
      style: const TextStyle(
        fontSize: 11,
        fontWeight: FontWeight.w700,
        letterSpacing: 0.7,
        color: AppColors.inkMuted,
      ),
    );
  }
}

class _MetaGrid extends StatelessWidget {
  const _MetaGrid({required this.items});

  final List<(String, String)> items;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppConstants.radiusSm),
        border: Border.all(color: AppColors.line),
      ),
      child: Column(
        children: [
          for (var i = 0; i < items.length; i++) ...[
            Row(
              children: [
                Expanded(
                  child: Text(
                    items[i].$1,
                    style: const TextStyle(
                      fontSize: 12.5,
                      color: AppColors.inkMuted,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Flexible(
                  child: Text(
                    items[i].$2,
                    textAlign: TextAlign.right,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                      color: AppColors.ink,
                    ),
                  ),
                ),
              ],
            ),
            if (i < items.length - 1) ...[
              const SizedBox(height: 10),
              const Divider(),
              const SizedBox(height: 10),
            ],
          ],
        ],
      ),
    );
  }
}
