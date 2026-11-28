import { useCountUp } from '../../hooks/useCountUp';

export function AnimatedCounter({
  value,
  suffix = '',
  prefix = '',
  duration = 650,
  placeholder = '—',
}) {
  const animated = useCountUp(value, duration);

  if (animated === null || animated === undefined || !Number.isFinite(animated)) {
    return <span>{placeholder}</span>;
  }

  return (
    <span>
      {prefix}
      {animated.toLocaleString()}
      {suffix}
    </span>
  );
}
