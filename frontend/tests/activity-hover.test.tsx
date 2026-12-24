import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { ActivityPanel } from '../src/features/activity/ActivityPanel';
import { ActivityToggle } from '../src/features/activity/ActivityToggle';
import { finished, initApprovals, routines, runs } from '../src/lib/data/fixtures';
import { useStore } from '../src/lib/store/store';
import { type CssModules, allRules, shadowed } from './state-rules';

// Regression guard for BB-201: an inline style beats a class's `:hover` or `:focus`
// rule. The activity panel sets a few colors inline at runtime (the status dot, a
// run's progress), so this checks none of them shadows a state rule.

vi.mock('@tanstack/react-router', () => ({
  useNavigate: () => () => undefined,
  Link: ({ to, className, children }: { to: string; className?: string; children: ReactNode }) => (
    <a href={to} className={className}>
      {children}
    </a>
  ),
}));

const MODULES: CssModules = import.meta.glob<{ default: Record<string, string> }>(
  '../src/features/activity/**/*.module.css',
  { eager: true },
);

const INITIAL = useStore.getState();

describe('Activity: inline styles must not shadow hover and focus rules (BB-201)', () => {
  afterEach(() => {
    cleanup();
    useStore.setState(INITIAL, true);
  });

  it('every hover rule in the panel and its toggle can apply', () => {
    useStore.setState({ approvals: initApprovals(), runs, routines, finished, streaming: false });
    const decide = () => undefined;
    const { container } = render(
      <>
        <ActivityToggle open={false} onToggle={decide} controls="activity" />
        <ActivityPanel
          id="activity"
          onAllowOnce={decide}
          onAlwaysAllow={decide}
          onDecline={decide}
        />
      </>,
    );
    fireEvent.click(screen.getAllByRole('button', { name: /wants to/ })[0]);

    const { findings, checked } = shadowed(container, allRules(MODULES));
    expect(Object.keys(MODULES)).toHaveLength(3);
    expect(checked).toBeGreaterThanOrEqual(6);
    expect(findings).toEqual([]);
  });
});
