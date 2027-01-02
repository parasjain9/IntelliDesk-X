import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/widgets/brand_mark.dart';
import 'package:intellidesk_x/core/widgets/responsive_layout.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/data/repositories/dashboard_repository.dart';
import 'package:intellidesk_x/features/dashboard/presentation/dashboard_screen.dart';
import 'package:intellidesk_x/features/dashboard/state/dashboard_controller.dart';
import 'package:intellidesk_x/features/incidents/presentation/incidents_tab_screen.dart';
import 'package:intellidesk_x/features/intelligence/presentation/intelligence_tab_screen.dart';
import 'package:intellidesk_x/features/profile/presentation/profile_tab_screen.dart';
import 'package:intellidesk_x/features/tickets/presentation/tickets_tab_screen.dart';

class _NavItem {
  const _NavItem({
    required this.title,
    required this.shortLabel,
    required this.icon,
    required this.selectedIcon,
  });

  final String title;
  final String shortLabel;
  final IconData icon;
  final IconData selectedIcon;
}

const List<_NavItem> _navItems = [
  _NavItem(
    title: 'Dashboard',
    shortLabel: 'Dashboard',
    icon: Icons.dashboard_outlined,
    selectedIcon: Icons.dashboard_rounded,
  ),
  _NavItem(
    title: 'Tickets',
    shortLabel: 'Tickets',
    icon: Icons.confirmation_number_outlined,
    selectedIcon: Icons.confirmation_number_rounded,
  ),
  _NavItem(
    title: 'Incidents',
    shortLabel: 'Incidents',
    icon: Icons.hub_outlined,
    selectedIcon: Icons.hub_rounded,
  ),
  _NavItem(
    title: 'AI Intelligence',
    shortLabel: 'AI',
    icon: Icons.auto_awesome_outlined,
    selectedIcon: Icons.auto_awesome_rounded,
  ),
  _NavItem(
    title: 'Profile',
    shortLabel: 'Profile',
    icon: Icons.person_outline_rounded,
    selectedIcon: Icons.person_rounded,
  ),
];

/// Responsive authenticated application shell hosting all 5 primary destinations.
class AppShell extends StatefulWidget {
  const AppShell({
    super.key,
    required this.config,
    required this.user,
    required this.dashboardRepository,
    required this.onLogout,
    this.initialIndex = 0,
  });

  final AppConfig config;
  final UserModel user;
  final DashboardRepository dashboardRepository;
  final VoidCallback onLogout;
  final int initialIndex;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  late int _selectedIndex;
  late DashboardController _controller;

  @override
  void initState() {
    super.initState();
    _selectedIndex = widget.initialIndex.clamp(0, _navItems.length - 1);
    _controller = DashboardController(
      repository: widget.dashboardRepository,
      userRole: widget.user.role,
    );
    _controller.load();
  }

  @override
  void didUpdateWidget(covariant AppShell oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.user.id != widget.user.id ||
        oldWidget.user.role != widget.user.role ||
        oldWidget.dashboardRepository != widget.dashboardRepository) {
      _controller.dispose();
      _controller = DashboardController(
        repository: widget.dashboardRepository,
        userRole: widget.user.role,
      );
      _controller.load();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _selectTab(int index) {
    if (index == _selectedIndex) return;
    setState(() => _selectedIndex = index);
  }

  @override
  Widget build(BuildContext context) {
    final current = _navItems[_selectedIndex];

    final pages = [
      DashboardScreen(
        config: widget.config,
        user: widget.user,
        controller: _controller,
        onNavigateToTab: _selectTab,
        onSignInAgain: widget.onLogout,
      ),
      TicketsTabScreen(
        controller: _controller,
        currentUser: widget.user,
        onSignInAgain: widget.onLogout,
      ),
      IncidentsTabScreen(
        controller: _controller,
        onSignInAgain: widget.onLogout,
      ),
      IntelligenceTabScreen(
        controller: _controller,
        onSignInAgain: widget.onLogout,
      ),
      ProfileTabScreen(
        config: widget.config,
        user: widget.user,
        onLogout: widget.onLogout,
      ),
    ];

    return ResponsiveLayout(
      builder: (context, sizeClass, _) {
        final isExpanded = sizeClass == ScreenSizeClass.expanded;
        final isMedium = sizeClass == ScreenSizeClass.medium;

        final topBar = AppBar(
          titleSpacing: isExpanded ? 24 : 16,
          title: Row(
            children: [
              if (!isExpanded) ...[
                const BrandMark(size: 30),
                const SizedBox(width: 10),
              ],
              Flexible(
                child: Text(
                  current.title,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.3,
                    color: AppColors.ink,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
          actions: [
            ListenableBuilder(
              listenable: _controller,
              builder: (context, _) => IconButton(
                key: const Key('shell_refresh_button'),
                tooltip: 'Refresh data',
                onPressed: _controller.isRefreshing ? null : _controller.refresh,
                icon: _controller.isRefreshing
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: AppColors.indigo,
                        ),
                      )
                    : const Icon(Icons.refresh_rounded),
              ),
            ),
            IconButton(
              key: const Key('logout_button'),
              tooltip: 'Sign out',
              onPressed: widget.onLogout,
              icon: const Icon(Icons.logout_rounded),
            ),
            const SizedBox(width: 4),
          ],
          bottom: const PreferredSize(
            preferredSize: Size.fromHeight(1),
            child: Divider(),
          ),
        );

        final bodyStack = IndexedStack(
          index: _selectedIndex,
          children: pages,
        );

        if (isExpanded) {
          return Scaffold(
            body: Row(
              children: [
                _ExpandedSidebar(
                  selectedIndex: _selectedIndex,
                  onSelect: _selectTab,
                  environmentLabel: widget.config.environment.displayName,
                  roleLabel: widget.user.displayRole,
                ),
                Expanded(
                  child: Scaffold(
                    appBar: topBar,
                    body: bodyStack,
                  ),
                ),
              ],
            ),
          );
        }

        if (isMedium) {
          return Scaffold(
            appBar: topBar,
            body: Row(
              children: [
                NavigationRail(
                  selectedIndex: _selectedIndex,
                  onDestinationSelected: _selectTab,
                  backgroundColor: AppColors.surface,
                  indicatorColor: AppColors.indigoSoft,
                  labelType: NavigationRailLabelType.all,
                  destinations: [
                    for (final item in _navItems)
                      NavigationRailDestination(
                        icon: Icon(item.icon, color: AppColors.inkMuted),
                        selectedIcon: Icon(
                          item.selectedIcon,
                          color: AppColors.indigo,
                        ),
                        label: Text(item.shortLabel),
                      ),
                  ],
                ),
                const VerticalDivider(width: 1),
                Expanded(child: bodyStack),
              ],
            ),
          );
        }

        return Scaffold(
          appBar: topBar,
          body: bodyStack,
          bottomNavigationBar: NavigationBar(
            selectedIndex: _selectedIndex,
            onDestinationSelected: _selectTab,
            backgroundColor: AppColors.surface,
            indicatorColor: AppColors.indigoSoft,
            surfaceTintColor: Colors.transparent,
            destinations: [
              for (final item in _navItems)
                NavigationDestination(
                  icon: Icon(item.icon, color: AppColors.inkMuted),
                  selectedIcon: Icon(
                    item.selectedIcon,
                    color: AppColors.indigo,
                  ),
                  label: item.shortLabel,
                  tooltip: item.title,
                ),
            ],
          ),
        );
      },
    );
  }
}

class _ExpandedSidebar extends StatelessWidget {
  const _ExpandedSidebar({
    required this.selectedIndex,
    required this.onSelect,
    required this.environmentLabel,
    required this.roleLabel,
  });

  final int selectedIndex;
  final ValueChanged<int> onSelect;
  final String environmentLabel;
  final String roleLabel;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 248,
      decoration: const BoxDecoration(
        color: AppColors.obsidian,
        border: Border(
          right: BorderSide(color: AppColors.obsidianBorder),
        ),
      ),
      child: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Padding(
              padding: EdgeInsets.fromLTRB(20, 20, 20, 18),
              child: BrandMark(size: 36, showWordmark: true, inverted: true),
            ),
            const Divider(color: AppColors.obsidianBorder),
            const SizedBox(height: 14),
            const Padding(
              padding: EdgeInsets.symmetric(horizontal: 20),
              child: Text(
                'WORKSPACE',
                style: TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 1.2,
                  color: AppColors.inkMuted,
                ),
              ),
            ),
            const SizedBox(height: 8),
            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(horizontal: 12),
                children: [
                  for (var i = 0; i < _navItems.length; i++) ...[
                    _SidebarTile(
                      item: _navItems[i],
                      selected: i == selectedIndex,
                      onTap: () => onSelect(i),
                    ),
                    const SizedBox(height: 4),
                  ],
                ],
              ),
            ),
            const Divider(color: AppColors.obsidianBorder),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                decoration: BoxDecoration(
                  color: AppColors.obsidianElevated,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: AppColors.obsidianBorder),
                ),
                child: Row(
                  children: [
                    Container(
                      width: 8,
                      height: 8,
                      decoration: const BoxDecoration(
                        color: Color(0xFF67E8F9),
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            roleLabel,
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: Colors.white,
                            ),
                          ),
                          Text(
                            environmentLabel,
                            style: const TextStyle(
                              fontSize: 10.5,
                              color: AppColors.inkSubtle,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SidebarTile extends StatelessWidget {
  const _SidebarTile({
    required this.item,
    required this.selected,
    required this.onTap,
  });

  final _NavItem item;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: selected
          ? AppColors.indigo.withValues(alpha: 0.22)
          : Colors.transparent,
      borderRadius: BorderRadius.circular(10),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(10),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
          child: Row(
            children: [
              Icon(
                selected ? item.selectedIcon : item.icon,
                size: 20,
                color: selected ? const Color(0xFFA5B4FC) : AppColors.inkSubtle,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  item.title,
                  style: TextStyle(
                    fontSize: 13.5,
                    fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
                    color: selected ? Colors.white : const Color(0xFFCBD5E1),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
