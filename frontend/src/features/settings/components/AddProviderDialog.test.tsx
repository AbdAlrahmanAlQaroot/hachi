// Edit mode must let a provider's kind be changed, including a Gemini primary
// configured during onboarding, and must not carry the old provider's model.

import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { AddProviderDialog } from './AddProviderDialog';

vi.mock('../data', () => ({
  probeProvider: vi.fn(() => Promise.resolve({ ok: false, detail: '', models: [] })),
}));

afterEach(cleanup);

describe('AddProviderDialog edit mode: provider kind and model switching', () => {
  it('offers Gemini and lets an editing primary provider switch kind and model', async () => {
    const onSave = vi.fn(() => Promise.resolve());
    render(
      <AddProviderDialog
        isEditing
        initial={{
          name: '__primary__',
          kind: 'gemini',
          model: 'gemini-2.0-flash',
          base_url: '',
          allowed_models_raw: '',
          headers: [],
        }}
        onSave={onSave}
        onClose={() => {}}
      />,
    );

    expect(screen.getByRole('button', { name: /Gemini/i })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Anthropic/i }));

    const modelInput = screen.getByLabelText(/Default model/i);
    expect((modelInput as HTMLInputElement).value).toBe('');

    fireEvent.change(modelInput, { target: { value: 'claude-haiku-4-5' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(1));
    expect(onSave).toHaveBeenCalledWith(
      '__primary__',
      expect.objectContaining({ kind: 'anthropic', model: 'claude-haiku-4-5' }),
    );
  });
});
