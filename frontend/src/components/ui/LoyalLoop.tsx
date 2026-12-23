import styles from './LoyalLoop.module.css';

export interface LoyalLoopProps {
  size?: number;
  /** Pass null when adjacent text already describes the activity. */
  label?: string | null;
  tone?: 'brand' | 'working' | 'inherit';
  reduceMotion?: boolean;
}

const LOOP =
  'M50 28 C39 15 34 10 24 10 A18 18 0 0 0 24 46 C34 46 39 41 50 28 C61 15 66 10 76 10 A18 18 0 0 1 76 46 C66 46 61 41 50 28Z';

/** The moving stroke follows a complete figure eight that stays visible at rest. */
export function LoyalLoop({
  size = 48,
  label = 'Hachi is working',
  tone = 'brand',
  reduceMotion = false,
}: LoyalLoopProps) {
  return (
    <svg
      viewBox="0 0 100 56"
      width={size * (100 / 56)}
      height={size}
      role={label ? 'img' : undefined}
      aria-label={label ?? undefined}
      aria-hidden={label ? undefined : true}
      className={styles.loop}
      fill="none"
      stroke={tone === 'inherit' ? 'currentColor' : `var(--hachi-${tone})`}
      strokeWidth={9}
      strokeLinecap="round"
    >
      <path d={LOOP} opacity={0.32} />
      <path d={LOOP} pathLength={240} className={reduceMotion ? undefined : styles.trace} />
    </svg>
  );
}
