import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/utils/date_format.dart';
import 'package:intellidesk_x/core/widgets/status_badge.dart';
import 'package:intellidesk_x/data/models/user_model.dart';

/// Displays authenticated account details, runtime info, and sign-out action.
class ProfileTabScreen extends StatelessWidget {
  const ProfileTabScreen({
    super.key,
    required this.config,
    required this.user,
    required this.onLogout,
  });

  final AppConfig config;
  final UserModel user;
  final VoidCallback onLogout;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final apiHost = Uri.tryParse(config.apiBaseUrl)?.host;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 680),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Container(
                  decoration: BoxDecoration(
                    color: AppColors.obsidian,
                    borderRadius: BorderRadius.circular(AppConstants.radiusLg),
                    border: Border.all(color: AppColors.obsidianBorder),
                  ),
                  clipBehavior: Clip.antiAlias,
                  child: Stack(
                    children: [
                      Positioned(
                        top: -40,
                        right: -30,
                        child: Container(
                          width: 140,
                          height: 140,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: AppColors.indigo.withValues(alpha: 0.25),
                          ),
                        ),
                      ),
                      Positioned(
                        bottom: -50,
                        left: -20,
                        child: Container(
                          width: 120,
                          height: 120,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: AppColors.cyan.withValues(alpha: 0.14),
                          ),
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.all(20),
                        child: Row(
                          children: [
                            Container(
                              width: 58,
                              height: 58,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                gradient: const LinearGradient(
                                  begin: Alignment.topLeft,
                                  end: Alignment.bottomRight,
                                  colors: [AppColors.indigo, AppColors.cyan],
                                ),
                                border: Border.all(
                                  color: Colors.white.withValues(alpha: 0.25),
                                  width: 1.5,
                                ),
                              ),
                              alignment: Alignment.center,
                              child: Text(
                                user.initials,
                                style: const TextStyle(
                                  fontSize: 19,
                                  fontWeight: FontWeight.w700,
                                  color: Colors.white,
                                ),
                              ),
                            ),
                            const SizedBox(width: 16),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    user.fullName,
                                    style: const TextStyle(
                                      fontSize: 19,
                                      fontWeight: FontWeight.w700,
                                      letterSpacing: -0.3,
                                      color: Colors.white,
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    user.email,
                                    style: const TextStyle(
                                      fontSize: 13,
                                      color: Color(0xFFCBD5E1),
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                  const SizedBox(height: 10),
                                  Wrap(
                                    spacing: 6,
                                    runSpacing: 6,
                                    children: [
                                      StatusBadge(
                                        label: user.displayRole,
                                        color: const Color(0xFFA5B4FC),
                                        backgroundColor:
                                            Colors.white.withValues(alpha: 0.08),
                                        borderColor:
                                            Colors.white.withValues(alpha: 0.14),
                                      ),
                                      StatusBadge(
                                        label: user.isEmailVerified
                                            ? 'Verified'
                                            : 'Unverified',
                                        color: user.isEmailVerified
                                            ? const Color(0xFF67E8F9)
                                            : const Color(0xFFFCD34D),
                                        backgroundColor: user.isEmailVerified
                                            ? AppColors.cyan
                                                .withValues(alpha: 0.14)
                                            : AppColors.warning
                                                .withValues(alpha: 0.18),
                                        dot: true,
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: AppConstants.spaceMd),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(18),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Account & Session',
                          style: theme.textTheme.titleMedium,
                        ),
                        const SizedBox(height: 12),
                        const Divider(),
                        const SizedBox(height: 12),
                        _DetailRow(
                          label: 'Status',
                          value: user.isActive ? 'Active' : 'Inactive',
                        ),
                        const SizedBox(height: 10),
                        _DetailRow(
                          label: 'Member since',
                          value: DateFormatUtils.shortDate(user.createdAt),
                        ),
                        const SizedBox(height: 10),
                        _DetailRow(
                          label: 'Environment',
                          value: config.environment.displayName,
                        ),
                        const SizedBox(height: 10),
                        _DetailRow(
                          label: 'API Host',
                          value: (apiHost != null && apiHost.isNotEmpty)
                              ? apiHost
                              : 'Not configured',
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppConstants.spaceLg),
                OutlinedButton.icon(
                  key: const Key('profile_logout_button'),
                  onPressed: onLogout,
                  icon: const Icon(Icons.logout_rounded, size: 18),
                  label: const Text('Sign out of IntelliDesk X'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppColors.danger,
                    side: BorderSide(
                      color: AppColors.danger.withValues(alpha: 0.35),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 14),
                  ),
                ),
                const SizedBox(height: AppConstants.spaceMd),
                Center(
                  child: Text(
                    '${AppConstants.appName} · 1.0.0',
                    style: theme.textTheme.labelMedium,
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _DetailRow extends StatelessWidget {
  const _DetailRow({
    required this.label,
    required this.value,
  });

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Text(
            label,
            style: const TextStyle(
              fontSize: 13,
              color: AppColors.inkMuted,
            ),
          ),
        ),
        Text(
          value,
          style: const TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w600,
            color: AppColors.ink,
          ),
        ),
      ],
    );
  }
}
