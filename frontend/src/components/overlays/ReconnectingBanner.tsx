// ============================================================
// ReconnectingBanner: calm top status pill shown while socket
// reconnects. Auto-recovers via simulateReconnect in the store.
// Prototype markup: Hachi Web App.dc.html lines 1453–1459
// ============================================================

import { useStore } from '../../lib/store/store';
import { LoyalLoop } from '../ui/LoyalLoop';
import styles from './ReconnectingBanner.module.css';

export function ReconnectingBanner() {
  const reconnecting = useStore((s) => s.reconnecting);

  if (!reconnecting) return null;

  return (
    <div className={styles.pill} role="status" aria-live="polite">
      <LoyalLoop size={18} label={null} />
      <span className={styles.text}>Reconnecting to Hachi on your machine…</span>
    </div>
  );
}
