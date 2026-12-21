// T19: useFocusTrap must restore focus on unmount, not on active-flip.
// Previously the restore effect was keyed on `active` becoming false,
// but all dialogs unmount while active=true, so restore never ran.

import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, fireEvent, act } from '@testing-library/react';
import { useEffect, useRef, useState } from 'react';
import { useFocusTrap } from './useFocusTrap';

afterEach(cleanup);

function Dialog({ onClose }: { onClose: () => void }) {
  const trapRef = useFocusTrap<HTMLDivElement>(true);
  return (
    <div ref={trapRef} role="dialog" aria-modal="true" aria-label="Test dialog">
      <button onClick={onClose}>Close</button>
    </div>
  );
}

function Host() {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button onClick={() => setOpen(true)}>Open</button>
      {open && <Dialog onClose={() => setOpen(false)} />}
    </div>
  );
}

describe('useFocusTrap (T19)', () => {
  it('moves focus into dialog when it opens', () => {
    render(<Host />);
    act(() => {
      fireEvent.click(screen.getByText('Open'));
    });
    expect(document.activeElement?.textContent).toBe('Close');
  });

  it('restores focus to trigger on dialog unmount', () => {
    render(<Host />);
    const trigger = screen.getByText('Open');

    // jsdom does not auto-focus on click; set focus explicitly so the hook
    // captures the right prev element before the dialog mounts.
    act(() => {
      trigger.focus();
    });
    const focusSpy = vi.spyOn(trigger, 'focus');

    act(() => {
      fireEvent.click(trigger);
    });
    // Dialog is now open; close it (unmounts Dialog, cleanup restores focus)
    act(() => {
      fireEvent.click(screen.getByText('Close'));
    });

    expect(focusSpy).toHaveBeenCalled();
    focusSpy.mockRestore();
  });
});

/** A page that goes inert behind its dialog, as the app root does for page-level overlays. */
function InertHost() {
  const [open, setOpen] = useState(false);
  const pageRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    pageRef.current?.toggleAttribute('inert', open);
  }, [open]);
  return (
    <>
      <div ref={pageRef}>
        <button type="button" onClick={() => setOpen(true)}>
          Open
        </button>
      </div>
      {open && <Dialog onClose={() => setOpen(false)} />}
    </>
  );
}

describe('useFocusTrap behind an inert page (BB-268)', () => {
  it('restores focus once the page stops being inert', async () => {
    render(<InertHost />);
    const trigger = screen.getByText('Open');
    // jsdom has no `inert`, so stand in for the browser: focus() does nothing inside it.
    const realFocus = trigger.focus.bind(trigger);
    vi.spyOn(trigger, 'focus').mockImplementation(() => {
      if (!trigger.closest('[inert]')) realFocus();
    });

    act(() => {
      trigger.focus();
    });
    act(() => {
      fireEvent.click(trigger);
    });
    // The dialog's cleanup runs before the page's effect clears `inert`.
    await act(async () => {
      fireEvent.click(screen.getByText('Close'));
    });

    expect(document.activeElement).toBe(trigger);
  });
});
