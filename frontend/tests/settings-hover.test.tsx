import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from '@tanstack/react-router';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Settings } from '../src/features/settings/Settings';
import { type CssModules, allRules, shadowed } from './state-rules';

// Regression guard for BB-234 (the BB-201 pattern): buttons on Settings used
// `.hachi-setup-btn`, `.hachi-settings-navbtn`, and `.hachi-spend-cap-display-btn`,
// whose `:hover` rules change `background` or `border-color`, while setting
// those properties inline so hover never showed.

vi.mock('../src/lib/data/domains/config', () => ({
  loadConfig: vi.fn(() => Promise.resolve()),
}));

Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: (_q: string) => ({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  }),
});

const MODULES: CssModules = import.meta.glob<{ default: Record<string, string> }>(
  '../src/features/settings/**/*.module.css',
  { eager: true },
);

describe('Settings: inline styles must not shadow hover and focus rules (BB-234)', () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it('every hover and focus rule across Settings sections can apply', async () => {
    const router = createRouter({
      routeTree: createRootRoute({ component: Settings }),
      history: createMemoryHistory({ initialEntries: ['/'] }),
    });
    const { container } = render(<RouterProvider router={router} />);
    const rules = allRules(MODULES);
    for (const label of ['General', 'Permissions', 'Spend', 'AI & models', 'Voice']) {
      fireEvent.click(await screen.findByRole('button', { name: label }));
      await screen.findByRole('button', { name: label, current: 'page' });
      const { findings, checked } = shadowed(container, rules);
      expect(checked).toBeGreaterThanOrEqual(1);
      expect(findings).toEqual([]);
    }
  });
});
