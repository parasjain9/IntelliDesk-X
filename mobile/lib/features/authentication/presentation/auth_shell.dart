import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/core/widgets/brand_mark.dart';
import 'package:intellidesk_x/core/widgets/responsive_layout.dart';

/// Shared responsive obsidian-branded layout for login and registration screens.
class AuthShell extends StatelessWidget {
  const AuthShell({
    super.key,
    required this.child,
  });

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.canvas,
      body: ResponsiveLayout(
        builder: (context, sizeClass, _) {
          final isExpanded = sizeClass != ScreenSizeClass.compact;

          if (isExpanded) {
            return Row(
              children: [
                const Expanded(flex: 5, child: _BrandSidePanel()),
                Expanded(
                  flex: 7,
                  child: SafeArea(
                    child: Center(
                      child: SingleChildScrollView(
                        padding: const EdgeInsets.all(AppConstants.spaceXl),
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 420),
                          child: child,
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            );
          }

          return SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(
                    child: BrandMark(size: 42, showWordmark: true),
                  ),
                  const SizedBox(height: 24),
                  child,
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class _BrandSidePanel extends StatelessWidget {
  const _BrandSidePanel();

  @override
  Widget build(BuildContext context) {
    return Container(
      color: AppColors.obsidian,
      padding: const EdgeInsets.all(40),
      child: Stack(
        children: [
          Positioned(
            top: -80,
            right: -80,
            child: Container(
              width: 240,
              height: 240,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: AppColors.indigo.withValues(alpha: 0.2),
              ),
            ),
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const BrandMark(size: 42, showWordmark: true, inverted: true),
              const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Turn support volume\ninto clear intelligence.',
                    style: TextStyle(
                      fontSize: 30,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -0.6,
                      height: 1.18,
                      color: Colors.white,
                    ),
                  ),
                  SizedBox(height: 14),
                  Text(
                    'Sign in to access ticket triage, DBSCAN incident discovery, multilingual sentiment analysis, and grounded RAG assistance.',
                    style: TextStyle(
                      fontSize: 14,
                      height: 1.55,
                      color: Color(0xFF94A3B8),
                    ),
                  ),
                ],
              ),
              Text(
                '${AppConstants.appName} · Secure JWT Authentication',
                style: const TextStyle(fontSize: 12, color: Color(0xFF64748B)),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
