import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/widgets/brand_mark.dart';
import 'package:intellidesk_x/core/widgets/responsive_layout.dart';
import 'package:intellidesk_x/data/models/user_model.dart';

/// Enterprise foundation landing screen for IntelliDesk X Milestone 1.
///
/// Intentionally avoids fake metrics, simulated API calls, or inert buttons.
/// Upcoming modules are clearly labeled as planned milestones.
class FoundationScreen extends StatelessWidget {
  const FoundationScreen({
    super.key,
    required this.config,
    this.user,
    this.onLogout,
  });

  final AppConfig config;
  final UserModel? user;
  final VoidCallback? onLogout;

  static const List<_ModuleSpec> _plannedModules = [
    _ModuleSpec(
      icon: Icons.verified_user_outlined,
      accentColor: AppColors.indigo,
      accentBg: AppColors.indigoSoft,
      title: 'Authentication & RBAC',
      milestone: 'Milestone 2',
      description:
          'Secure JWT sign-in, session handling, and role-aware views for customers, agents, and admins.',
    ),
    _ModuleSpec(
      icon: Icons.confirmation_number_outlined,
      accentColor: AppColors.info,
      accentBg: AppColors.infoSoft,
      title: 'Ticket Management',
      milestone: 'Planned',
      description:
          'Browse, filter, create, and update customer support tickets directly against the FastAPI backend.',
    ),
    _ModuleSpec(
      icon: Icons.hub_outlined,
      accentColor: AppColors.warning,
      accentBg: AppColors.warningSoft,
      title: 'Incident Discovery',
      milestone: 'Planned',
      description:
          'Review DBSCAN-clustered outages, inspect linked tickets, and track incident severity.',
    ),
    _ModuleSpec(
      icon: Icons.auto_awesome_outlined,
      accentColor: AppColors.success,
      accentBg: AppColors.successSoft,
      title: 'Intelligence & RAG',
      milestone: 'Planned',
      description:
          'Queue routing, priority prediction, multilingual sentiment, similar tickets, and grounded Q&A.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      body: ResponsiveLayout(
        builder: (context, sizeClass, _) {
          final isCompact = sizeClass == ScreenSizeClass.compact;
          final horizontalPadding = isCompact ? 16.0 : 28.0;
          final verticalPadding = isCompact ? 16.0 : 28.0;

          return SafeArea(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(
                  maxWidth: AppConstants.maxContentWidth,
                ),
                child: ListView(
                  padding: EdgeInsets.symmetric(
                    horizontal: horizontalPadding,
                    vertical: verticalPadding,
                  ),
                  children: [
                    _HeroBanner(isCompact: isCompact, config: config),
                    if (user != null) ...[
                      const SizedBox(height: AppConstants.spaceMd),
                      _SessionCard(user: user!, onLogout: onLogout),
                    ],
                    const SizedBox(height: AppConstants.spaceLg),
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            'Platform Architecture',
                            style: theme.textTheme.titleLarge,
                          ),
                        ),
                        const _StatusPill(
                          label: 'Clean Foundation',
                          color: AppColors.indigo,
                          backgroundColor: AppColors.indigoSoft,
                        ),
                      ],
                    ),
                    const SizedBox(height: AppConstants.spaceXs),
                    Text(
                      'Feature modules are scaffolded cleanly and will be enabled in upcoming milestones as live API integration is added.',
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: AppConstants.spaceMd),
                    _ModulesGrid(
                      modules: _plannedModules,
                      crossAxisCount: isCompact ? 1 : 2,
                    ),
                    const SizedBox(height: AppConstants.spaceLg),
                    _EnvironmentCard(config: config),
                    const SizedBox(height: AppConstants.spaceLg),
                    Center(
                      child: Text(
                        '${AppConstants.appName} · ${AppConstants.appVersionLabel}',
                        style: theme.textTheme.labelMedium,
                        textAlign: TextAlign.center,
                      ),
                    ),
                    const SizedBox(height: AppConstants.spaceSm),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _HeroBanner extends StatelessWidget {
  const _HeroBanner({
    required this.isCompact,
    required this.config,
  });

  final bool isCompact;
  final AppConfig config;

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
            top: -50,
            right: -40,
            child: Container(
              width: 190,
              height: 190,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: AppColors.indigo.withValues(alpha: 0.22),
              ),
            ),
          ),
          Positioned(
            bottom: -60,
            left: -30,
            child: Container(
              width: 160,
              height: 160,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: AppColors.cyan.withValues(alpha: 0.14),
              ),
            ),
          ),
          Padding(
            padding: EdgeInsets.all(isCompact ? 22 : 30),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  alignment: WrapAlignment.spaceBetween,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  spacing: 12,
                  runSpacing: 10,
                  children: [
                    const BrandMark(
                      size: 40,
                      showWordmark: true,
                      inverted: true,
                    ),
                    _StatusPill(
                      label: config.environment.displayName.toUpperCase(),
                      color: const Color(0xFF67E8F9),
                      backgroundColor: Colors.white.withValues(alpha: 0.08),
                      borderColor: Colors.white.withValues(alpha: 0.14),
                    ),
                  ],
                ),
                const SizedBox(height: 24),
                Text(
                  'Support intelligence,\nengineered for mobile.',
                  style: TextStyle(
                    fontSize: isCompact ? 26 : 32,
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.7,
                    height: 1.15,
                    color: Colors.white,
                  ),
                ),
                const SizedBox(height: 12),
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
                  child: const Text(
                    'This milestone establishes the Flutter Material 3 design system, responsive layout foundation, environment configuration, and scalable feature architecture for IntelliDesk X.',
                    style: TextStyle(
                      fontSize: 14,
                      height: 1.55,
                      color: Color(0xFFCBD5E1),
                    ),
                  ),
                ),
                const SizedBox(height: 20),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: const [
                    _HeroChip(icon: Icons.layers_outlined, label: 'Material 3'),
                    _HeroChip(
                      icon: Icons.devices_outlined,
                      label: 'Responsive Layouts',
                    ),
                    _HeroChip(
                      icon: Icons.shield_outlined,
                      label: 'Zero Hardcoded Secrets',
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _HeroChip extends StatelessWidget {
  const _HeroChip({
    required this.icon,
    required this.label,
  });

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.07),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: const Color(0xFFA5B4FC)),
          const SizedBox(width: 6),
          Text(
            label,
            style: const TextStyle(
              fontSize: 11.5,
              fontWeight: FontWeight.w500,
              color: Color(0xFFE2E8F0),
            ),
          ),
        ],
      ),
    );
  }
}

class _ModulesGrid extends StatelessWidget {
  const _ModulesGrid({
    required this.modules,
    required this.crossAxisCount,
  });

  final List<_ModuleSpec> modules;
  final int crossAxisCount;

  @override
  Widget build(BuildContext context) {
    if (crossAxisCount == 1) {
      return Column(
        children: [
          for (var i = 0; i < modules.length; i++) ...[
            _ModuleCard(spec: modules[i]),
            if (i < modules.length - 1) const SizedBox(height: 12),
          ],
        ],
      );
    }

    final rows = <Widget>[];
    for (var i = 0; i < modules.length; i += 2) {
      final first = modules[i];
      final second = i + 1 < modules.length ? modules[i + 1] : null;
      rows.add(
        IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Expanded(child: _ModuleCard(spec: first)),
              const SizedBox(width: 12),
              Expanded(
                child: second != null
                    ? _ModuleCard(spec: second)
                    : const SizedBox.shrink(),
              ),
            ],
          ),
        ),
      );
      if (i + 2 < modules.length) {
        rows.add(const SizedBox(height: 12));
      }
    }
    return Column(children: rows);
  }
}

class _ModuleCard extends StatelessWidget {
  const _ModuleCard({required this.spec});

  final _ModuleSpec spec;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: spec.accentBg,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(spec.icon, color: spec.accentColor, size: 20),
                ),
                const Spacer(),
                _StatusPill(
                  label: spec.milestone,
                  color: AppColors.inkSecondary,
                  backgroundColor: AppColors.surfaceSubtle,
                  borderColor: AppColors.line,
                ),
              ],
            ),
            const SizedBox(height: 14),
            Text(spec.title, style: theme.textTheme.titleMedium),
            const SizedBox(height: 6),
            Text(spec.description, style: theme.textTheme.bodyMedium),
          ],
        ),
      ),
    );
  }
}

class _SessionCard extends StatelessWidget {
  const _SessionCard({
    required this.user,
    this.onLogout,
  });

  final UserModel user;
  final VoidCallback? onLogout;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 12,
          runSpacing: 12,
          children: [
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                CircleAvatar(
                  radius: 20,
                  backgroundColor: AppColors.indigoSoft,
                  child: Text(
                    user.initials,
                    style: const TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: AppColors.indigo,
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Flexible(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        user.fullName,
                        style: theme.textTheme.titleMedium,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      Text(
                        '${user.email} · ${user.displayRole}',
                        style: theme.textTheme.bodyMedium?.copyWith(fontSize: 12),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
              ],
            ),
            if (onLogout != null)
              OutlinedButton.icon(
                key: const Key('logout_button'),
                onPressed: onLogout,
                icon: const Icon(Icons.logout_rounded, size: 16),
                label: const Text('Sign out'),
              ),
          ],
        ),
      ),
    );
  }
}

class _EnvironmentCard extends StatelessWidget {
  const _EnvironmentCard({required this.config});

  final AppConfig config;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final apiConfigured = config.apiBaseUrl.isNotEmpty;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(
                  Icons.tune_rounded,
                  size: 18,
                  color: AppColors.inkSecondary,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Runtime Configuration',
                    style: theme.textTheme.titleMedium,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            const Divider(),
            const SizedBox(height: 12),
            _ConfigRow(
              label: 'Environment (APP_ENV)',
              value: config.environment.displayName,
            ),
            const SizedBox(height: 8),
            _ConfigRow(
              label: 'API Base URL (API_BASE_URL)',
              value: apiConfigured
                  ? config.apiBaseUrl
                  : 'Not configured (no network calls in Milestone 1)',
            ),
          ],
        ),
      ),
    );
  }
}

class _ConfigRow extends StatelessWidget {
  const _ConfigRow({
    required this.label,
    required this.value,
  });

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 12,
      runSpacing: 4,
      children: [
        Text(label, style: theme.textTheme.labelMedium),
        Text(
          value,
          style: theme.textTheme.bodyMedium?.copyWith(
            color: AppColors.ink,
            fontWeight: FontWeight.w500,
          ),
        ),
      ],
    );
  }
}

class _StatusPill extends StatelessWidget {
  const _StatusPill({
    required this.label,
    required this.color,
    required this.backgroundColor,
    this.borderColor,
  });

  final String label;
  final Color color;
  final Color backgroundColor;
  final Color? borderColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(999),
        border: borderColor != null ? Border.all(color: borderColor!) : null,
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 10.5,
          fontWeight: FontWeight.w600,
          letterSpacing: 0.4,
          color: color,
        ),
      ),
    );
  }
}

class _ModuleSpec {
  const _ModuleSpec({
    required this.icon,
    required this.accentColor,
    required this.accentBg,
    required this.title,
    required this.milestone,
    required this.description,
  });

  final IconData icon;
  final Color accentColor;
  final Color accentBg;
  final String title;
  final String milestone;
  final String description;
}
