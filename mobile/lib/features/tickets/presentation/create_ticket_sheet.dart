import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/utils/app_error.dart';
import 'package:intellidesk_x/data/models/ticket_models.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';

/// Opens a validated bottom sheet to submit a real support ticket to `POST /api/v1/tickets`.
Future<TicketItem?> showCreateTicketSheet(
  BuildContext context, {
  required DashboardController controller,
}) {
  return showModalBottomSheet<TicketItem>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (context) => Padding(
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
      ),
      child: _CreateTicketForm(controller: controller),
    ),
  );
}

class _CreateTicketForm extends StatefulWidget {
  const _CreateTicketForm({required this.controller});

  final DashboardController controller;

  @override
  State<_CreateTicketForm> createState() => _CreateTicketFormState();
}

class _CreateTicketFormState extends State<_CreateTicketForm> {
  final _formKey = GlobalKey<FormState>();
  final _subjectController = TextEditingController();
  final _descriptionController = TextEditingController();

  String _selectedQueue = kTicketQueues.first;
  String _selectedPriority = 'medium';
  bool _submitting = false;
  String? _errorMessage;
  TicketItem? _createdTicket;

  @override
  void dispose() {
    _subjectController.dispose();
    _descriptionController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() => _errorMessage = null);
    if (!(_formKey.currentState?.validate() ?? false)) return;

    setState(() => _submitting = true);
    try {
      final created = await widget.controller.createTicket(
        subject: _subjectController.text.trim(),
        description: _descriptionController.text.trim(),
        queue: _selectedQueue,
        priority: _selectedPriority,
      );
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _createdTicket = created;
      });
    } on AppFailure catch (err) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _errorMessage = err.message;
      });
    } on FormatException {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _errorMessage = 'Received an invalid response from the server.';
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _errorMessage = 'Unable to submit your ticket right now. Please try again.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final created = _createdTicket;

    if (created != null) {
      return Padding(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const _DragHandle(),
            const SizedBox(height: 22),
            Center(
              child: Container(
                width: 56,
                height: 56,
                decoration: BoxDecoration(
                  color: AppColors.successSoft,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: const Color(0xFF99F6E4)),
                ),
                child: const Icon(
                  Icons.check_circle_rounded,
                  color: AppColors.success,
                  size: 30,
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              'Support Ticket Submitted',
              style: theme.textTheme.titleLarge,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 6),
            Text(
              'Ticket #${created.id} has been saved and routed to ${created.queue ?? 'support'}.',
              style: theme.textTheme.bodyMedium,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: AppColors.canvas,
                borderRadius: BorderRadius.circular(AppConstants.radiusSm),
                border: Border.all(color: AppColors.line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'TICKET #${created.id}',
                    style: const TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.6,
                      color: AppColors.indigo,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    created.subject,
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                      color: AppColors.ink,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Status: ${created.displayStatus} · Priority: ${created.displayPriority}',
                    style: const TextStyle(
                      fontSize: 12.5,
                      color: AppColors.inkMuted,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),
            SizedBox(
              height: 46,
              child: FilledButton(
                key: const Key('create_ticket_done_button'),
                onPressed: () => Navigator.of(context).pop(created),
                child: const Text('Done'),
              ),
            ),
          ],
        ),
      );
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
      child: Form(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const _DragHandle(),
            const SizedBox(height: 14),
            Row(
              children: [
                Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: AppColors.indigoSoft,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Icon(
                    Icons.add_task_rounded,
                    color: AppColors.indigo,
                    size: 20,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Create Support Ticket',
                        style: theme.textTheme.titleLarge,
                      ),
                      const Text(
                        'Describe your issue and our team will review it.',
                        style: TextStyle(
                          fontSize: 12.5,
                          color: AppColors.inkMuted,
                        ),
                      ),
                    ],
                  ),
                ),
                IconButton(
                  tooltip: 'Close',
                  onPressed: _submitting ? null : () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close_rounded, size: 20),
                ),
              ],
            ),
            const SizedBox(height: 18),
            if (_errorMessage != null) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.dangerSoft,
                  borderRadius: BorderRadius.circular(AppConstants.radiusSm),
                  border: Border.all(
                    color: AppColors.danger.withValues(alpha: 0.28),
                  ),
                ),
                child: Row(
                  children: [
                    const Icon(
                      Icons.error_outline_rounded,
                      size: 18,
                      color: AppColors.danger,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        _errorMessage!,
                        style: const TextStyle(
                          fontSize: 12.5,
                          color: AppColors.danger,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
            ],
            Text('Subject', style: theme.textTheme.labelLarge),
            const SizedBox(height: 6),
            TextFormField(
              key: const Key('create_ticket_subject_field'),
              controller: _subjectController,
              enabled: !_submitting,
              maxLength: 255,
              textInputAction: TextInputAction.next,
              decoration: const InputDecoration(
                hintText: 'Short summary of your issue',
                counterText: '',
              ),
              validator: (value) {
                final cleaned = value?.trim() ?? '';
                if (cleaned.isEmpty) return 'Enter a ticket subject.';
                if (cleaned.length > 255) {
                  return 'Subject must be 255 characters or fewer.';
                }
                return null;
              },
            ),
            const SizedBox(height: 14),
            Text('Description', style: theme.textTheme.labelLarge),
            const SizedBox(height: 6),
            TextFormField(
              key: const Key('create_ticket_description_field'),
              controller: _descriptionController,
              enabled: !_submitting,
              minLines: 3,
              maxLines: 5,
              textInputAction: TextInputAction.newline,
              decoration: const InputDecoration(
                hintText: 'Include steps, error messages, or relevant details…',
                alignLabelWithHint: true,
              ),
              validator: (value) {
                if ((value?.trim() ?? '').isEmpty) {
                  return 'Enter a description of your issue.';
                }
                return null;
              },
            ),
            const SizedBox(height: 14),
            Text('Category / Queue', style: theme.textTheme.labelLarge),
            const SizedBox(height: 6),
            DropdownButtonFormField<String>(
              key: const Key('create_ticket_queue_field'),
              isExpanded: true,
              initialValue: _selectedQueue,
              items: [
                for (final queue in kTicketQueues)
                  DropdownMenuItem(
                    value: queue,
                    child: Text(
                      queue,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
              ],
              onChanged: _submitting
                  ? null
                  : (value) {
                      if (value != null) setState(() => _selectedQueue = value);
                    },
            ),
            const SizedBox(height: 14),
            Text('Priority', style: theme.textTheme.labelLarge),
            const SizedBox(height: 6),
            DropdownButtonFormField<String>(
              key: const Key('create_ticket_priority_field'),
              isExpanded: true,
              initialValue: _selectedPriority,
              items: const [
                DropdownMenuItem(value: 'low', child: Text('Low')),
                DropdownMenuItem(value: 'medium', child: Text('Medium')),
                DropdownMenuItem(value: 'high', child: Text('High')),
                DropdownMenuItem(value: 'urgent', child: Text('Urgent')),
              ],
              onChanged: _submitting
                  ? null
                  : (value) {
                      if (value != null) {
                        setState(() => _selectedPriority = value);
                      }
                    },
            ),
            const SizedBox(height: 20),
            SizedBox(
              height: 46,
              child: FilledButton.icon(
                key: const Key('create_ticket_submit_button'),
                onPressed: _submitting ? null : _submit,
                icon: _submitting
                    ? const SizedBox(
                        width: 17,
                        height: 17,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.send_rounded, size: 17),
                label: Text(_submitting ? 'Submitting…' : 'Submit ticket'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DragHandle extends StatelessWidget {
  const _DragHandle();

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
