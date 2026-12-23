import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { useStore } from '../../lib/store/store';
import { ReconnectingBanner } from '../overlays/ReconnectingBanner';
import { Button } from './Button';
import { PendingCard } from './PendingCard';

const initial = useStore.getState();

afterEach(() => {
  cleanup();
  useStore.setState(initial, true);
});

it('leaves the status announcement to the visible label beside the loop', () => {
  useStore.setState({ reconnecting: true });
  const { rerender } = render(<ReconnectingBanner />);
  const banner = within(screen.getByRole('status'));
  expect(banner.getByText(/Reconnecting to Hachi/)).toBeTruthy();
  expect(banner.queryByRole('img')).toBeNull();

  rerender(<PendingCard label="Checking the queue…" />);
  const card = within(screen.getByRole('status'));
  expect(card.getByText('Checking the queue…')).toBeTruthy();
  expect(card.queryByRole('img')).toBeNull();
});

it('names the loading button when the loop replaces its text', () => {
  render(<Button loading>Save</Button>);
  expect(screen.getByRole('button', { name: 'Loading…' })).toHaveProperty('disabled', true);
});
