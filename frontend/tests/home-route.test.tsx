import { Suspense } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { useStore } from '../src/lib/store/store';
import { initApprovals } from '../src/lib/data/fixtures';
import { allowAlways, approve, decline } from '../src/features/approvals/data';
import { Route } from '../src/routes/index';

// Regression guard for BB-259: the `/` route is where the Today screen gets its
// approval decisions. They must be the approvals data functions, which update the
// store and post to the gateway. A store action or an empty function removes the
// card while Hachi never hears the decision.

vi.mock('@tanstack/react-router', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@tanstack/react-router')>()),
  useNavigate: () => () => undefined,
}));

vi.mock('../src/features/approvals/data', () => ({
  approve: vi.fn(() => Promise.resolve()),
  allowAlways: vi.fn(() => Promise.resolve()),
  decline: vi.fn(() => Promise.resolve()),
}));

// The router plugin splits the route's component into its own chunk, so it loads
// asynchronously even under test.
async function showRoute() {
  const [first] = initApprovals();
  useStore.setState({ approvals: [first], runs: [], routines: [], finished: [] });
  const HomeRoute = Route.options.component;
  if (!HomeRoute) throw new Error('the / route has no component');
  render(
    <Suspense fallback={null}>
      <HomeRoute />
    </Suspense>,
  );
  const card = await screen.findByRole('group', { name: first.request });
  return { id: first.id, card: within(card) };
}

describe('Home route: approval decisions reach the approvals data functions (BB-259)', () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
    vi.useRealTimers();
  });

  it('sends Allow once through approve', async () => {
    const { id, card } = await showRoute();
    fireEvent.click(card.getByRole('button', { name: 'Allow once' }));
    expect(approve).toHaveBeenCalledWith(id);
  });

  it('sends Decline through decline', async () => {
    const { id, card } = await showRoute();
    fireEvent.click(card.getByRole('button', { name: 'Decline' }));
    expect(decline).toHaveBeenCalledWith(id);
  });

  it('sends a confirmed Always allow through allowAlways', async () => {
    const { id, card } = await showRoute();
    vi.useFakeTimers();
    const always = card.getByRole('button', { name: /Always allow/ });
    fireEvent.click(always);
    vi.advanceTimersByTime(500);
    fireEvent.click(always);
    expect(allowAlways).toHaveBeenCalledWith(id);
  });
});
