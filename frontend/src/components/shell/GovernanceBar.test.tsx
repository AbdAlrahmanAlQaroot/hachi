import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { GovernanceBar } from './GovernanceBar';
import { useStore } from '../../lib/store/store';

vi.mock('@tanstack/react-router', () => ({ useNavigate: () => vi.fn() }));

const INITIAL = useStore.getState();

afterEach(() => {
  cleanup();
  useStore.setState(INITIAL, true);
});

describe('GovernanceBar (BB-266)', () => {
  // The base state colors are for dots and fills. As 12px text on the canvas they
  // measure about 3.1:1 (guarded) and 2.4:1 (open); the -fg tokens hold 4.5:1.
  it.each([
    ['guarded', 'var(--hachi-success-fg)'],
    ['open', 'var(--hachi-working-fg)'],
  ] as const)('writes the %s posture in its text color', (safety, color) => {
    useStore.setState({ safety });
    render(<GovernanceBar />);

    expect(screen.getByText(safety).style.color).toBe(color);
  });

  it('writes an over-budget amount in the danger text color', () => {
    useStore.setState({ spent: 6, budget: 5 });
    render(<GovernanceBar />);

    expect(screen.getByText('$6.00').style.color).toBe('var(--hachi-danger-fg)');
  });

  it('gives the spend button the full height of the bar to click', () => {
    render(<GovernanceBar />);

    expect(screen.getByRole('button', { name: /today/ }).style.alignSelf).toBe('stretch');
  });
});
