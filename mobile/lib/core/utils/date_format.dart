/// Lightweight date/time formatting helpers avoiding extra package dependencies.
abstract final class DateFormatUtils {
  static const List<String> _months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];

  static String shortDate(DateTime value) {
    final local = value.toLocal();
    final month = _months[local.month - 1];
    return '$month ${local.day}, ${local.year}';
  }

  static String relativeTime(DateTime value, {DateTime? now}) {
    final reference = (now ?? DateTime.now()).toUtc();
    final target = value.toUtc();
    final diff = reference.difference(target);

    if (diff.inSeconds < 45) return 'just now';
    if (diff.inMinutes < 60) return '${diff.inMinutes}m ago';
    if (diff.inHours < 24) return '${diff.inHours}h ago';
    if (diff.inDays < 7) return '${diff.inDays}d ago';
    return shortDate(value);
  }

  static String clockTime(DateTime value) {
    final local = value.toLocal();
    final hh = local.hour.toString().padLeft(2, '0');
    final mm = local.minute.toString().padLeft(2, '0');
    return '$hh:$mm';
  }
}
