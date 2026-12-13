// In mock mode the approvals loader must still mark the leash screen loaded,
// or it shows "Checking the queue…" forever (BB-197).

import { describe, expect, it, vi } from 'vitest';

const { apiGet, apiSend } = vi.hoisted(() => {
  const refuse = () => Promise.reject(new Error('mock mode must not call the gateway'));
  return { apiGet: vi.fn(refuse), apiSend: vi.fn(refuse) };
});

vi.mock('../../lib/data/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/data/client')>();
  return { ...actual, USE_MOCKS: true, apiGet, apiSend };
});

import { useStore } from '../../lib/store/store';
import { loadApprovals } from './data';

describe('loadApprovals in mock mode', () => {
  it('marks the approvals screen loaded', async () => {
    useStore.setState({ loaded: { ...useStore.getState().loaded, approvals: false } });

    await loadApprovals();

    expect(useStore.getState().loaded.approvals).toBe(true);
    expect(apiGet).not.toHaveBeenCalled();
    expect(apiSend).not.toHaveBeenCalled();
  });
});
