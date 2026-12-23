import { useStore } from '../store/store';

const LABELS = {
  blocked: 'Hachi is blocked and needs you',
  working: 'Hachi is working',
  'on-watch': 'Hachi is on watch',
};

/** A waiting decision takes priority over work in progress. */
export function useHachiStatus(): {
  state: keyof typeof LABELS;
  label: string;
  pendingApprovals: number;
} {
  const pendingApprovals = useStore((s) => s.approvals.length);
  const runs = useStore((s) => s.runs);
  const streaming = useStore((s) => s.streaming);
  const state =
    pendingApprovals > 0 || runs.some((r) => r.status === 'blocked')
      ? 'blocked'
      : streaming || runs.some((r) => r.status === 'working')
        ? 'working'
        : 'on-watch';

  return { state, label: LABELS[state], pendingApprovals };
}
