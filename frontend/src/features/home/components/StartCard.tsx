// StartCard: the Home screen's "Start something" card, with the ask form and the starter tasks.

import type { FormEvent } from 'react';
import { useNavigate } from '@tanstack/react-router';
import { useTaskStarter } from '../../../lib/hooks/useTaskStarter';
import { useStore } from '../../../lib/store/store';
import { Icon } from '../../../components/icons/Icon';
import { HOME_STARTERS } from '../starters';
import styles from './StartCard.module.css';

export function StartCard() {
  const navigate = useNavigate();
  const homeInput = useStore((s) => s.homeInput);
  const setHomeInput = useStore((s) => s.setHomeInput);
  const { start, reason } = useTaskStarter();
  const integrations = useStore((s) => s.integrations);

  // connected integration ids for filtering starters
  const connectedIntegrationIds = new Set<string>(
    integrations
      .filter((i) => i.status === 'connected' || i.status === 'degraded')
      .map((i) => i.id),
  );
  // Only show starters whose integration is connected (or has no requirement)
  const starters = HOME_STARTERS.filter(
    (s) => s.requiredIntegration === null || connectedIntegrationIds.has(s.requiredIntegration),
  );

  function handleHomeSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    start(homeInput);
  }

  return (
    <div className={styles.card}>
      <div className={styles.heading}>
        <Icon name="compose" size={18} className={styles.starterIcon} />
        <h2 className={styles.title}>Start a task</h2>
      </div>

      <form onSubmit={handleHomeSubmit} className={styles.askForm}>
        <input
          value={homeInput}
          onChange={(e) => setHomeInput(e.target.value)}
          placeholder="Ask Hachi to do something…"
          aria-label="Ask Hachi to do something"
          className={['hachi-home-ask-input', styles.askInput].filter(Boolean).join(' ')}
        />
        <button
          type="submit"
          disabled={reason !== null || !homeInput.trim()}
          className={['hachi-ask-hachi-btn', styles.askButton].filter(Boolean).join(' ')}
        >
          <Icon name="arrow-up" size={16} />
          Ask Hachi
        </button>
      </form>

      {reason && (
        <div className={styles.notice} aria-live="polite">
          {reason}
          <button
            type="button"
            className={styles.openConversation}
            onClick={() => navigate({ to: '/conversation' })}
          >
            Open conversation
            <Icon name="arrow-right" size={16} />
          </button>
        </div>
      )}

      {/* starter chips */}
      <div className={styles.starterRow}>
        {starters.map((s) => (
          <button
            type="button"
            key={s.label}
            disabled={reason !== null}
            className={['hachi-starter-chip', styles.starterChip].filter(Boolean).join(' ')}
            onClick={() => start(s.prompt)}
          >
            <span className={styles.starterIcon}>
              <Icon name={s.icon} size={14} />
            </span>
            {s.label}
            <span className={styles.starterArrow}>
              <Icon name="arrow-right" size={16} />
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
