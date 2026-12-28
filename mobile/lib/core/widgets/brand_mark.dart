import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/theme/app_colors.dart';

/// Geometric IntelliDesk X monogram matching the web platform brand identity.
class BrandMark extends StatelessWidget {
  const BrandMark({
    super.key,
    this.size = 38,
    this.showWordmark = false,
    this.inverted = false,
  });

  final double size;
  final bool showWordmark;
  final bool inverted;

  @override
  Widget build(BuildContext context) {
    final badge = Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(size * 0.28),
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [AppColors.indigo, AppColors.cyan],
        ),
        border: Border.all(
          color: Colors.white.withValues(alpha: 0.22),
          width: 1,
        ),
      ),
      child: CustomPaint(
        painter: _BrandMonogramPainter(),
      ),
    );

    if (!showWordmark) return badge;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        badge,
        const SizedBox(width: 10),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text.rich(
                TextSpan(
                  text: 'IntelliDesk ',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.3,
                    color: inverted ? Colors.white : AppColors.ink,
                  ),
                  children: const [
                    TextSpan(
                      text: 'X',
                      style: TextStyle(color: AppColors.indigoLight),
                    ),
                  ],
                ),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              Text(
                'SUPPORT AI',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 9.5,
                  fontWeight: FontWeight.w600,
                  letterSpacing: 1.2,
                  color: inverted ? AppColors.inkSubtle : AppColors.inkMuted,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _BrandMonogramPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final stroke = Paint()
      ..color = Colors.white
      ..strokeWidth = size.width * 0.1
      ..strokeCap = StrokeCap.round
      ..style = PaintingStyle.stroke;

    final sx = size.width / 24;
    final sy = size.height / 24;

    // Left vertical bar of "I"
    canvas.drawLine(Offset(6.5 * sx, 6.5 * sy), Offset(6.5 * sx, 17.5 * sy), stroke);
    // "X" diagonals
    canvas.drawLine(Offset(11.5 * sx, 6.5 * sy), Offset(18 * sx, 17.5 * sy), stroke);
    canvas.drawLine(Offset(18 * sx, 6.5 * sy), Offset(11.5 * sx, 17.5 * sy), stroke);

    // Subtle cyan node accent
    canvas.drawCircle(
      Offset(6.5 * sx, 12 * sy),
      1.65 * sx,
      Paint()..color = const Color(0xFF67E8F9),
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
