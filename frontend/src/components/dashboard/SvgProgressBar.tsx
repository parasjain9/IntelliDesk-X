/**
 * Pure SVG horizontal progress bar — avoids inline CSS `style={{ width }}`
 * so the application stays 100% compatible with `style-src 'self'` CSP.
 */
export function SvgProgressBar({
  percentage,
  color,
  label,
}: {
  percentage: number;
  color: string;
  label: string;
}) {
  const clamped = Math.max(0, Math.min(100, percentage));

  return (
    <svg
      viewBox="0 0 100 6"
      preserveAspectRatio="none"
      className="h-1.5 w-full overflow-hidden rounded-full"
      role="img"
      aria-label={`${label}: ${clamped.toFixed(1)}%`}
    >
      <rect x="0" y="0" width="100" height="6" rx="3" fill="#e2e8f0" />
      {clamped > 0 && (
        <rect x="0" y="0" width={clamped} height="6" rx="3" fill={color} />
      )}
    </svg>
  );
}
