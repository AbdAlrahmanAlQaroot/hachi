// FirstRunPanel: the Home screen's welcome, shown before the first session.

import { Icon } from '../../../components/icons/Icon';
import { HachiMascot } from '../../../components/brand/HachiMascot';
import styles from './FirstRunPanel.module.css';

// ---- FirstRunPanel: shown when sessions.length === 0 ----

interface FirstRunPanelProps {
  startDisabled: boolean;
  onStart: () => void;
  onSetup: () => void;
}

export function FirstRunPanel({ startDisabled, onStart, onSetup }: FirstRunPanelProps) {
  return (
    <div className={styles.panel}>
      <HachiMascot state="on-watch" pose="lying" reduceMotion />
      <div>
        <div className={styles.title}>Welcome. Hachi is ready</div>
        <div className={styles.description}>
          Take a quick tour or connect the apps you want Hachi to use.
        </div>
      </div>

      <div className={styles.actions}>
        <button
          type="button"
          className={['hachi-mcp-submit-btn', styles.startButton].filter(Boolean).join(' ')}
          disabled={startDisabled}
          onClick={onStart}
        >
          <Icon name="arrow-up" size={15} />
          Start your first task
        </button>
        <button
          type="button"
          className={['hachi-first-run-setup-btn', styles.setupButton].filter(Boolean).join(' ')}
          onClick={onSetup}
        >
          <Icon name="settings" size={15} />
          Connect integrations
        </button>
      </div>
    </div>
  );
}
