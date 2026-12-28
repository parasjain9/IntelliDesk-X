import 'dart:ui' show Color;

/// Centralized color tokens aligned with the IntelliDesk X web design system.
abstract final class AppColors {
  // Brand / Obsidian dark surfaces
  static const Color obsidian = Color(0xFF0B1120);
  static const Color obsidianElevated = Color(0xFF11192E);
  static const Color obsidianBorder = Color(0xFF1E293B);

  // Light workspace surfaces
  static const Color canvas = Color(0xFFF8FAFC);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSubtle = Color(0xFFF1F5F9);

  // Ink / Typography
  static const Color ink = Color(0xFF0F172A);
  static const Color inkSecondary = Color(0xFF475569);
  static const Color inkMuted = Color(0xFF64748B);
  static const Color inkSubtle = Color(0xFF94A3B8);

  // Borders
  static const Color line = Color(0xFFE2E8F0);
  static const Color lineStrong = Color(0xFFCBD5E1);

  // Brand accents
  static const Color indigo = Color(0xFF4F46E5);
  static const Color indigoHover = Color(0xFF4338CA);
  static const Color indigoLight = Color(0xFF818CF8);
  static const Color indigoSoft = Color(0xFFEEF2FF);
  static const Color cyan = Color(0xFF06B6D4);
  static const Color cyanSoft = Color(0xFFECFEFF);

  // Semantic tokens
  static const Color success = Color(0xFF0D9488);
  static const Color successSoft = Color(0xFFF0FDFA);
  static const Color warning = Color(0xFFD97706);
  static const Color warningSoft = Color(0xFFFFFBEB);
  static const Color danger = Color(0xFFE11D48);
  static const Color dangerSoft = Color(0xFFFFF1F2);
  static const Color info = Color(0xFF0284C7);
  static const Color infoSoft = Color(0xFFF0F9FF);
}
