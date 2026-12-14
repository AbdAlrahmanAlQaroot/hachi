import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Authoring } from '../src/features/authoring/Authoring';
import { useStore } from '../src/lib/store/store';
import { moduleDeclarations } from './module-css';
import type { CssModules } from './state-rules';

// Regression guard for BB-229: OgExplainer has no outer margin, so Authoring's
// `.column` must space the banner, the lead copy, and the grid with a flex
// column gap instead of letting the banner sit flush on the lead text.

vi.mock('../src/lib/data/domains/authoring', () => ({
  loadAuthoring: vi.fn(() => Promise.resolve()),
  loadAuthoringSource: vi.fn(() => Promise.resolve({ source: '', diff: [] })),
  generateAuthoring: vi.fn(() => Promise.resolve({ diff: [] })),
  applyAuthoring: vi.fn(() => Promise.resolve(true)),
  revertAuthoring: vi.fn(() => Promise.resolve()),
  saveAuthoringSource: vi.fn(() => Promise.resolve({ ok: true })),
}));

const MODULES: CssModules = import.meta.glob<{ default: Record<string, string> }>(
  '../src/features/authoring/**/*.module.css',
  { eager: true },
);

const INITIAL = useStore.getState();

afterEach(() => {
  cleanup();
  localStorage.clear();
  useStore.setState(INITIAL, true);
});

describe('Authoring banner spacing (BB-229)', () => {
  it('spaces OgExplainer and the lead copy with a flex column gap', () => {
    localStorage.removeItem('hachi.og.explainer.dismissed');
    useStore.setState({
      authTargets: [
        { name: 'deep_research.og', path: 'deep_research.og', kind: 'skill', dirty: false },
      ],
      authSource: [['', 'node deep_research']],
      authSel: 'deep_research.og',
      authMode: 'diff',
      authAppliedTarget: null,
    });

    render(<Authoring />);

    const lead = screen.getByText(/Generate a patch, review the diff/i);
    const column = lead.parentElement;
    expect(column).not.toBeNull();
    if (!column) return;
    expect(column.textContent).toContain('3-pass');

    const columnCss = moduleDeclarations(column, MODULES);
    expect(columnCss.get('display')).toBe('flex');
    expect(columnCss.get('flex-direction')).toBe('column');
    expect(columnCss.get('gap')).toBe('18px');

    const leadCss = moduleDeclarations(lead, MODULES);
    expect(leadCss.get('margin-bottom')).toBeUndefined();
  });
});
