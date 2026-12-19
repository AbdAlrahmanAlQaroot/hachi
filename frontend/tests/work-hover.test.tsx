import { cleanup, fireEvent, render } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { failed, finished, routines, runs } from '../src/lib/data/fixtures';
import * as workDomain from '../src/lib/data/domains/work';
import { useStore } from '../src/lib/store/store';
import { Work } from '../src/routes/work';
import { allRules, shadowed } from './state-rules';

// Regression guard for BB-223 and BB-236 (the BB-201 pattern): Work cards use
// `.hachi-runcard-home`, and Inspector action buttons use `.hachi-cancel-btn`,
// `.hachi-pause-resume-btn`, and `.hachi-danger-outline-btn`, whose `:hover`
// rules set `background` while inline `style` props shadowed them. This renders
// Work cards and open inspector drawers and fails if an inline style shadows
// a state rule.

vi.mock('@tanstack/react-router', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@tanstack/react-router')>();
  return {
    ...actual,
    useNavigate: () => () => undefined,
  };
});

vi.mock('../src/lib/data/domains/work', () => ({
  loadWork: vi.fn(() => Promise.resolve()),
  pauseRoutineLive: vi.fn(() => Promise.resolve()),
  deleteRoutineLive: vi.fn(() => Promise.resolve()),
  isDurableRun: vi.fn(() => false),
  wakeDurableRunLive: vi.fn(() => Promise.resolve()),
  cancelDurableRunLive: vi.fn(() => Promise.resolve()),
  runRoutineNowLive: vi.fn(() => Promise.resolve()),
}));

vi.mock('../src/lib/data/domains/spend', () => ({
  loadSpend: vi.fn(() => Promise.resolve()),
}));

vi.mock('../src/lib/data/domains/operator', () => ({
  loadOperator: vi.fn(() => Promise.resolve()),
}));

describe('Work: inline styles must not shadow hover and focus rules (BB-223, BB-236)', () => {
  afterEach(() => {
    cleanup();
    useStore.setState({ selectedWork: null });
    vi.mocked(workDomain.isDurableRun).mockReturnValue(false);
  });

  it('every hover and focus rule on Work cards can apply', () => {
    useStore.setState({
      runs,
      routines,
      finished,
      failed,
      workFilter: 'routines',
      selectedWork: null,
      loaded: {
        ...useStore.getState().loaded,
        work: true,
      },
    });
    const { container } = render(<Work />);
    expect(container.querySelectorAll('.hachi-runcard-home').length).toBeGreaterThan(0);
    const { findings, checked } = shadowed(container, allRules({}));
    expect(checked).toBeGreaterThanOrEqual(1);
    expect(findings).toEqual([]);
  });

  it('every hover rule on routine inspector action buttons can apply', () => {
    useStore.setState({
      runs,
      routines,
      finished,
      failed,
      workFilter: 'routines',
      selectedWork: null,
      loaded: {
        ...useStore.getState().loaded,
        work: true,
      },
    });
    const { container } = render(<Work />);
    const card = container.querySelector('.hachi-runcard-home');
    expect(card).not.toBeNull();
    fireEvent.click(card as Element);
    expect(container.querySelector('.hachi-cancel-btn')).not.toBeNull();
    expect(container.querySelector('.hachi-pause-resume-btn')).not.toBeNull();
    expect(container.querySelector('.hachi-danger-outline-btn')).not.toBeNull();
    const { findings, checked } = shadowed(container, allRules({}));
    expect(checked).toBeGreaterThanOrEqual(4);
    expect(findings).toEqual([]);
  });

  it('every hover rule on active durable run inspector action buttons can apply', () => {
    vi.mocked(workDomain.isDurableRun).mockReturnValue(true);
    useStore.setState({
      runs: runs.map((r) => ({ ...r, meta: 'durable/waiting' })),
      routines,
      finished,
      failed,
      workFilter: 'active',
      selectedWork: null,
      loaded: {
        ...useStore.getState().loaded,
        work: true,
      },
    });
    const { container } = render(<Work />);
    const card = container.querySelector('.hachi-runcard-home');
    expect(card).not.toBeNull();
    fireEvent.click(card as Element);
    expect(container.querySelector('.hachi-retry-btn')).not.toBeNull();
    expect(container.querySelector('.hachi-danger-outline-btn')).not.toBeNull();
    const { findings, checked } = shadowed(container, allRules({}));
    expect(checked).toBeGreaterThanOrEqual(3);
    expect(findings).toEqual([]);
  });

  it('every hover rule on failed task inspector action buttons can apply', () => {
    vi.mocked(workDomain.isDurableRun).mockReturnValue(false);
    useStore.setState({
      runs,
      routines,
      finished,
      failed,
      workFilter: 'needs',
      selectedWork: null,
      loaded: {
        ...useStore.getState().loaded,
        work: true,
      },
    });
    const { container } = render(<Work />);
    const card = container.querySelector('.hachi-runcard-home');
    expect(card).not.toBeNull();
    fireEvent.click(card as Element);
    expect(container.querySelector('.hachi-retry-btn')).not.toBeNull();
    const { findings, checked } = shadowed(container, allRules({}));
    expect(checked).toBeGreaterThanOrEqual(2);
    expect(findings).toEqual([]);
  });
});
