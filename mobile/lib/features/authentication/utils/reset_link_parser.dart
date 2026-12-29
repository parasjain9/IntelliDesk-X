/// Extracts a password reset token from either a reset link URL or raw token text.
///
/// Supports:
/// - Custom mobile deep links (e.g., `intellideskx://reset-password?token=...`)
/// - Web reset links pasted from email (e.g., `https://host/reset-password?token=...`)
/// - Raw token strings
///
/// Returns `null` when no usable token can be extracted.
String? extractResetToken(String? rawInput) {
  final trimmed = (rawInput ?? '').trim();
  if (trimmed.isEmpty) return null;

  if (trimmed.contains('://') || trimmed.contains('?')) {
    final uri = Uri.tryParse(trimmed);
    if (uri != null) {
      final tokenParam = uri.queryParameters['token']?.trim();
      if (tokenParam != null && tokenParam.isNotEmpty) {
        return tokenParam;
      }
      return null;
    }
  }

  // Raw token should not contain whitespace.
  if (RegExp(r'\s').hasMatch(trimmed)) return null;
  return trimmed;
}
