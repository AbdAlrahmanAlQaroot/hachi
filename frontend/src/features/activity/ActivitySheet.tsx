// ActivitySheet: the activity panel on a phone, as a dialog that fills the screen.
// It renders outside the app, which goes inert behind it like behind search, so a
// screen reader can't wander out of it. Focus goes back to the button that opened it.

import { type KeyboardEvent, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { useFocusTrap } from '../../lib/hooks/useFocusTrap';
import { useStore } from '../../lib/store/store';
import { ActivityPanel, type ActivityPanelProps } from './ActivityPanel';
import styles from './ActivitySheet.module.css';

export interface ActivitySheetProps extends ActivityPanelProps {
  onClose: () => void;
}

export function ActivitySheet({ onClose, ...panel }: ActivitySheetProps) {
  const trapRef = useFocusTrap<HTMLDivElement>(true);
  const setActivitySheetOpen = useStore((s) => s.setActivitySheetOpen);

  // The root layout makes the app inert while this is set; leaving the page for one the
  // sheet links to must clear it too.
  useEffect(() => {
    setActivitySheetOpen(true);
    return () => setActivitySheetOpen(false);
  }, [setActivitySheetOpen]);

  // Clearing the flag in the same update that closes the sheet lets focus return to
  // the app once it stops being inert (BB-268).
  function close() {
    setActivitySheetOpen(false);
    onClose();
  }

  function closeOnEscape(e: KeyboardEvent) {
    if (e.key !== 'Escape' || e.nativeEvent.isComposing) return;
    e.stopPropagation();
    close();
  }

  return createPortal(
    <div
      ref={trapRef}
      id={panel.id}
      role="dialog"
      aria-modal="true"
      aria-labelledby={`${panel.id}-title`}
      // A tap on text inside keeps focus in the dialog, so Escape and Tab still work.
      tabIndex={-1}
      className={styles.sheet}
      onKeyDown={closeOnEscape}
    >
      <ActivityPanel {...panel} onClose={close} />
    </div>,
    document.body,
  );
}
