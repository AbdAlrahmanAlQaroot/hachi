// ApprovalCard: one approval waiting on the leash, shown on the Home screen with a live countdown.

import type { Approval } from '../../../lib/data/types';
import { LeashPrompt } from '../../../components/brand/LeashPrompt';
import { useCountdown } from '../../../lib/hooks/useCountdown';

type RiskKey = 'low' | 'medium' | 'high';

interface RiskMeta {
  label: string;
  fg: string;
  bg: string;
  cd: string;
}

function riskMeta(r: RiskKey | string): RiskMeta {
  const map: Record<string, RiskMeta> = {
    low: {
      label: 'low risk',
      fg: 'var(--hachi-success-fg)',
      bg: 'var(--hachi-success-tint)',
      cd: 'var(--hachi-success)',
    },
    medium: {
      label: 'needs care',
      fg: 'var(--hachi-working-fg)',
      bg: 'var(--hachi-working-tint)',
      cd: 'var(--hachi-working)',
    },
    high: {
      label: 'high risk',
      fg: 'var(--hachi-danger-fg)',
      bg: 'var(--hachi-danger-tint)',
      cd: 'var(--hachi-danger)',
    },
  };
  return map[r] || map.medium;
}

// ---- Approval card (needs live countdown per card) ----

/** The card fills its grid cell instead of the leash prompt's fixed width. */
const FILL_COLUMN = { width: '100%' };

interface ApprovalCardProps {
  approval: Approval;
  /** Whether this card carries the one-time leash explanation. */
  explain: boolean;
  onAllowOnce: () => void;
  onAlwaysAllow: () => void;
  onDecline: () => void;
}

export function ApprovalCard({
  approval,
  explain,
  onAllowOnce,
  onAlwaysAllow,
  onDecline,
}: ApprovalCardProps) {
  const { ms, label: countdownLabel } = useCountdown(approval.expiresAt);
  const rm = riskMeta(approval.risk);
  const cdPct = Math.max(0, Math.min(100, (ms / approval.totalMs) * 100));

  return (
    <LeashPrompt
      request={approval.request}
      why={approval.why}
      action={approval.action}
      riskPill={rm}
      explain={explain}
      touches={approval.touches}
      countdown={approval.expiresAt > 0 ? countdownLabel : null}
      countdownBar={approval.totalMs > 0 ? { pct: cdPct, color: rm.cd } : undefined}
      onAllowOnce={onAllowOnce}
      onAlwaysAllow={onAlwaysAllow}
      onDecline={onDecline}
      headerTestId="approval-header"
      actionsTestId="approval-actions"
      style={FILL_COLUMN}
    />
  );
}
