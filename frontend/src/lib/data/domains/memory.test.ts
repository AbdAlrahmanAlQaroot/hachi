// BB-237: Retain the saved fact until the gateway confirms its replacement.
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { useStore } from '../../store/store';
import { loadMemory, recallMemory, saveFact } from './memory';

const send = vi.hoisted(() => vi.fn());
const get = vi.hoisted(() => vi.fn().mockResolvedValue({ groups: [] }));
vi.mock('../client', async (original) => ({
  ...(await original<typeof import('../client')>()),
  USE_MOCKS: false,
  apiGet: get,
  apiSend: send,
}));

it('does not present a previous answer when a new recall request fails', async () => {
  await loadMemory();
  get.mockResolvedValueOnce([{ fact: 'First answer' }]);
  await recallMemory('First question');
  expect(useStore.getState().recall[0].fact).toBe('First answer');
  get.mockRejectedValueOnce(new Error('offline'));
  await recallMemory('Different question');
  expect(useStore.getState().recall).toEqual([]);
  expect(useStore.getState().toasts.at(-1)?.message).toContain('Could not search memory');
});

describe('saving a memory edit', () => {
  beforeEach(() => {
    send.mockReset();
  });

  it('keeps the original when the gateway refuses the replacement', async () => {
    send.mockResolvedValue({ id: '', error: 'Profile full' });
    await expect(saveFact('user_profile', 'profile:old', 'new')).rejects.toThrow('Profile full');
    expect(send.mock.calls.map(([method]) => method)).toEqual(['POST']);
  });

  it('keeps the original on a transport error', async () => {
    send.mockRejectedValue(new Error('offline'));
    await expect(saveFact('core_memory', 'old', 'new')).rejects.toThrow('offline');
    expect(send.mock.calls.map(([method]) => method)).toEqual(['POST']);
  });

  it('leaves an unchanged content ID in place', async () => {
    send.mockResolvedValue({ id: 'old' });
    await saveFact('core_memory', 'old', 'same');
    expect(send.mock.calls.map(([method]) => method)).toEqual(['POST']);
  });

  it('removes only the old ID after confirmation', async () => {
    send.mockResolvedValueOnce({ id: 'new' }).mockResolvedValueOnce({ ok: true });
    await saveFact('core_memory', 'old', 'new');
    expect(send.mock.calls).toEqual([
      ['POST', '/memory/facts', { group: 'core_memory', text: 'new' }],
      ['DELETE', '/memory/facts/old'],
    ]);
  });

  it('reports partial completion when deleting the old ID fails', async () => {
    send.mockResolvedValueOnce({ id: 'new' }).mockResolvedValueOnce({ ok: false });
    await expect(saveFact('core_memory', 'old', 'new')).rejects.toThrow(/original/);
  });

  it('rejects blank edits before writing', async () => {
    await expect(saveFact('core_memory', 'old', '   ')).rejects.toThrow(/empty/);
    expect(send).not.toHaveBeenCalled();
  });
});
