// ============================================================
// Home screen ("Today"): /
// Prototype markup: Hachi Web App.dc.html lines 87–211
// Logic: lines 2189–2201 (renderVals home section)
// Sub-components live in ./components (no entrance animation per contract §2).
// ============================================================

import { useNavigate } from '@tanstack/react-router';
import { Icon } from '../../components/icons/Icon';
import { useHachiStatus } from '../../lib/hooks/useHachiStatus';
import { statusMeta } from '../../lib/ui/status';
import { DoingNow } from './components/DoingNow';
import { FinishedRecently } from './components/FinishedRecently';
import { NeedsYou } from './components/NeedsYou';
import { OnWatch } from './components/OnWatch';
import { StartCard } from './components/StartCard';
import styles from './Home.module.css';

// ============================================================
// Home component
// ============================================================

export interface HomeProps {
  /** Decisions on a waiting approval, by its id. The route supplies them. */
  onAllowOnce: (id: number) => void;
  onAlwaysAllow: (id: number) => void;
  onDecline: (id: number) => void;
}

export function Home({ onAllowOnce, onAlwaysAllow, onDecline }: HomeProps) {
  const navigate = useNavigate();
  const { state, label, pendingApprovals } = useHachiStatus();
  const status = (
    <span className={styles.statusText}>
      <span className={styles.dot} style={{ background: statusMeta(state).dot }} />
      {label}
    </span>
  );

  return (
    <div className={styles.root}>
      {/* header */}
      <div className={styles.header}>
        <h1 className={styles.title}>Today</h1>
        <div aria-live="polite">
          {pendingApprovals > 0 ? (
            <button
              type="button"
              className={styles.review}
              onClick={() => navigate({ to: '/approvals' })}
            >
              {status}
              <span className="hachi-sr-only">Review requests</span>
              <Icon name="arrow-right" size={16} />
            </button>
          ) : (
            status
          )}
        </div>
      </div>

      {/* scrollable body */}
      <div className={['hachi-scroll', styles.body].filter(Boolean).join(' ')}>
        <div className={styles.column}>
          {/* ---- Start something ---- */}
          <StartCard />

          {/* ---- What needs you ---- */}
          <NeedsYou onAllowOnce={onAllowOnce} onAlwaysAllow={onAlwaysAllow} onDecline={onDecline} />

          {/* ---- Doing now ---- */}
          <DoingNow />

          {/* ---- On watch + Finished recently : two columns ---- */}
          <div className={styles.twoColumns}>
            <OnWatch />
            <FinishedRecently />
          </div>
        </div>
      </div>
    </div>
  );
}
