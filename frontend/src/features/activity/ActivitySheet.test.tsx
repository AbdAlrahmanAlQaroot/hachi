import '@testing-library/jest-dom/vitest';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { initApprovals } from '../../lib/data/fixtures';
import { useStore } from '../../lib/store/store';
import { ActivitySheet } from './ActivitySheet';

vi.mock('@tanstack/react-router', () => ({
  useNavigate: () => vi.fn(),
  Link: ({ to, className, children }: { to: string; className?: string; children: ReactNode }) => (
    <a href={to} className={className}>
      {children}
    </a>
  ),
}));

const INITIAL = useStore.getState();
const [first] = initApprovals();

afterEach(() => {
  cleanup();
  useStore.setState(INITIAL, true);
});

function renderSheet(onClose = vi.fn()) {
  useStore.setState({ approvals: [first], runs: [], routines: [], finished: [] });
  const view = render(
    <ActivitySheet
      id="activity"
      onClose={onClose}
      onAllowOnce={() => undefined}
      onAlwaysAllow={() => undefined}
      onDecline={() => undefined}
    />,
  );
  return { ...view, onClose, sheet: screen.getByRole('dialog', { name: 'Activity' }) };
}

describe('ActivitySheet', () => {
  it('opens as a modal dialog with focus on its close button', () => {
    const { sheet } = renderSheet();

    expect(sheet).toHaveAttribute('aria-modal', 'true');
    expect(document.activeElement).toBe(
      within(sheet).getByRole('button', { name: 'Close activity' }),
    );
  });

  it('closes on Escape and from its close button', () => {
    const { sheet, onClose } = renderSheet();

    fireEvent.keyDown(within(sheet).getByRole('button', { name: 'Close activity' }), {
      key: 'Escape',
    });
    fireEvent.click(within(sheet).getByRole('button', { name: 'Close activity' }));

    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it('tells the root layout an overlay is open until it closes or leaves', () => {
    const { unmount } = renderSheet();
    expect(useStore.getState().activitySheetOpen).toBe(true);

    unmount();

    expect(useStore.getState().activitySheetOpen).toBe(false);
  });

  it('clears that in the same update that closes it, so focus can return (BB-268)', () => {
    const onClose = vi.fn(() => expect(useStore.getState().activitySheetOpen).toBe(false));
    const { sheet } = renderSheet(onClose);

    fireEvent.click(within(sheet).getByRole('button', { name: 'Close activity' }));

    expect(onClose).toHaveBeenCalledOnce();
  });

  it('renders outside the app, straight into the body', () => {
    const { container, sheet } = renderSheet();

    expect(container.contains(sheet)).toBe(false);
    expect(sheet.parentElement).toBe(document.body);
  });

  it('sizes every approval control for a finger', () => {
    const { sheet } = renderSheet();
    const panel = within(sheet);

    expect(panel.getByRole('button', { name: `Allow once: ${first.request}` })).toHaveStyle({
      height: '44px',
    });
    expect(panel.getByRole('button', { name: `Decline: ${first.request}` })).toHaveStyle({
      height: '44px',
    });
    fireEvent.click(panel.getByRole('button', { name: new RegExp(`^${first.request}`) }));
    expect(panel.getByRole('button', { name: `Always allow: ${first.request}` }).style.height).toBe(
      'calc(var(--space-7) - var(--space-1))',
    );
  });
});
