// ApprovalItem: one approval waiting on the leash, in the activity panel. One line and
// two buttons; opening the line shows why Hachi asks, the exact action, the paths it
// touches, the time left, and Always allow, which grants a standing permission and so
// asks you to confirm.

import { useId, useState } from 'react';
import { Icon } from '../../../components/icons/Icon';
import { ConfirmButton } from '../../../components/ui/ConfirmButton';
import type { Approval } from '../../../lib/data/types';
import { useCountdown } from '../../../lib/hooks/useCountdown';
import styles from './ApprovalItem.module.css';

// The same words The leash and Today use for each risk level.
const RISK = {
  low: { label: 'low risk', dot: styles.dotLow },
  medium: { label: 'needs care', dot: styles.dotMedium },
  high: { label: 'high risk', dot: styles.dotHigh },
};

interface ApprovalItemProps {
  approval: Approval;
  onAllowOnce: () => void;
  onAlwaysAllow: () => void;
  onDecline: () => void;
}

export function ApprovalItem({
  approval,
  onAllowOnce,
  onAlwaysAllow,
  onDecline,
}: ApprovalItemProps) {
  const [open, setOpen] = useState(false);
  const detailsId = useId();
  const risk = RISK[approval.risk];

  return (
    <div className={styles.approval}>
      <button
        type="button"
        className={styles.line}
        aria-expanded={open}
        aria-controls={open ? detailsId : undefined}
        onClick={() => setOpen((v) => !v)}
      >
        <span className={[styles.dot, risk.dot].join(' ')} aria-hidden="true" />
        <span className={styles.request}>{approval.request}</span>
        <span className="hachi-sr-only">, {risk.label}</span>
        <span className={open ? styles.chevronOpen : styles.chevron} aria-hidden="true">
          <Icon name="chevron-down" size={14} />
        </span>
      </button>
      {open && <ApprovalDetails id={detailsId} approval={approval} onAlwaysAllow={onAlwaysAllow} />}
      <div className={styles.decide}>
        <button
          type="button"
          className={styles.allow}
          aria-label={`Allow once: ${approval.request}`}
          onClick={onAllowOnce}
        >
          Allow
        </button>
        <button
          type="button"
          className={styles.decline}
          aria-label={`Decline: ${approval.request}`}
          onClick={onDecline}
        >
          Decline
        </button>
      </div>
    </div>
  );
}

interface ApprovalDetailsProps {
  id: string;
  approval: Approval;
  onAlwaysAllow: () => void;
}

function ApprovalDetails({ id, approval, onAlwaysAllow }: ApprovalDetailsProps) {
  const { label: timeLeft } = useCountdown(approval.expiresAt);

  return (
    <div id={id} className={styles.details}>
      <p className={styles.detailText}>{approval.why}</p>
      <code className={styles.detailCode}>{approval.action}</code>
      {approval.touches.length > 0 && (
        <ul className={styles.touches} aria-label="Touches">
          {approval.touches.map((path) => (
            <li key={path} className={styles.detailCode}>
              {path}
            </li>
          ))}
        </ul>
      )}
      {approval.expiresAt > 0 && <p className={styles.detailText}>Expires in {timeLeft}</p>}
      <ConfirmButton
        label="Always allow"
        confirmLabel="Confirm always allow"
        tone="neutral"
        ariaLabel={`Always allow: ${approval.request}`}
        className={styles.always}
        onConfirm={onAlwaysAllow}
      />
    </div>
  );
}
