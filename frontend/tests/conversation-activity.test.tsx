import '@testing-library/jest-dom/vitest';
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { allowAlways, approve, decline } from '../src/features/approvals/data';
import { ACTIVITY_OPEN_KEY } from '../src/features/activity/useActivityPanel';
import { initApprovals, sessions } from '../src/lib/data/fixtures';
import { useStore } from '../src/lib/store/store';
import { routeTree } from '../src/routeTree.gen';
import styles from '../src/features/conversation/Conversation.module.css';

// The conversation route places the activity panel beside the chat. Its approval
// decisions must be the approvals data functions, which update the store and post to
// the gateway (BB-259): a store action or an empty function removes the approval
// while Hachi never hears the decision.

vi.mock('../src/lib/data/client', async (original) => ({
  ...(await original<typeof import('../src/lib/data/client')>()),
  USE_MOCKS: true,
  apiGet: vi.fn().mockResolvedValue({}),
}));
vi.mock('../src/lib/data/domains/voice', async (original) => ({
  ...(await original<typeof import('../src/lib/data/domains/voice')>()),
  getVoiceConfig: vi.fn().mockResolvedValue({ configured: false }),
}));
vi.mock('../src/features/approvals/data', async (original) => ({
  ...(await original<typeof import('../src/features/approvals/data')>()),
  approve: vi.fn(() => Promise.resolve()),
  allowAlways: vi.fn(() => Promise.resolve()),
  decline: vi.fn(() => Promise.resolve()),
}));

const scroll = HTMLElement.prototype.scrollIntoView;
const [first] = initApprovals();

beforeEach(() => {
  localStorage.removeItem(ACTIVITY_OPEN_KEY);
  HTMLElement.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal('scrollTo', vi.fn());
  vi.stubGlobal('matchMedia', () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  useStore.setState({ sessions, approvals: [first], runs: [], routines: [], finished: [] });
});

afterEach(() => {
  cleanup();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.removeItem(ACTIVITY_OPEN_KEY);
  vi.clearAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  HTMLElement.prototype.scrollIntoView = scroll;
});

async function visitConversation() {
  const history = createMemoryHistory({ initialEntries: ['/conversation'] });
  render(<RouterProvider router={createRouter({ routeTree, history })} />);
  // The route's component loads as its own chunk; under a full parallel test run that
  // alone can pass Testing Library's default one-second wait.
  return screen.findByRole('complementary', { name: 'Activity' }, { timeout: 5000 });
}

describe('Conversation: the activity panel', () => {
  it('opens beside the chat and remembers when you close it', async () => {
    await visitConversation();
    const toggle = screen.getByRole('button', { name: 'Activity panel' });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(document.querySelector(`.${styles.root}`)).toHaveClass(styles.withAside);

    fireEvent.click(toggle);

    expect(screen.queryByRole('complementary', { name: 'Activity' })).toBeNull();
    expect(screen.getByRole('button', { name: '1 needs you. Open activity' })).toBeVisible();
    expect(localStorage.getItem(ACTIVITY_OPEN_KEY)).toBe('0');
    expect(document.querySelector(`.${styles.root}`)).not.toHaveClass(styles.withAside);
  });

  it('sends Allow once through approve (BB-259)', async () => {
    const panel = within(await visitConversation());
    fireEvent.click(panel.getByRole('button', { name: `Allow once: ${first.request}` }));
    expect(approve).toHaveBeenCalledWith(first.id);
  });

  it('sends Decline through decline (BB-259)', async () => {
    const panel = within(await visitConversation());
    fireEvent.click(panel.getByRole('button', { name: `Decline: ${first.request}` }));
    expect(decline).toHaveBeenCalledWith(first.id);
  });

  it('sends a confirmed Always allow through allowAlways (BB-259)', async () => {
    const panel = within(await visitConversation());
    fireEvent.click(panel.getByRole('button', { name: new RegExp(`^${first.request}`) }));
    vi.useFakeTimers();
    const always = panel.getByRole('button', { name: /^Always allow: / });
    fireEvent.click(always);
    vi.advanceTimersByTime(500);
    fireEvent.click(always);
    expect(allowAlways).toHaveBeenCalledWith(first.id);
  });
});
