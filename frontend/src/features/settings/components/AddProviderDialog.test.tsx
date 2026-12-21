// Edit mode must let a provider's kind be changed, including a Gemini primary
// configured during onboarding, and must not carry the old provider's model.

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AddProviderDialog } from './AddProviderDialog';

vi.mock('../data', () => ({
  probeProvider: vi.fn(() => Promise.resolve({ ok: false, detail: '', models: [] })),
}));

afterEach(cleanup);

describe('Provider dialog controls (BB-289)', () => {
  it('distinguishes removing a header from closing the dialog', () => {
    const onClose = vi.fn();
    render(<AddProviderDialog isEditing={false} onSave={vi.fn()} onClose={onClose} />);
    fireEvent.click(screen.getByRole('button', { name: 'OpenAI / compatible' }));
    fireEvent.click(screen.getByRole('button', { name: 'Advanced' }));
    fireEvent.click(screen.getByRole('button', { name: /Add header/ }));

    const remove = screen.getByRole('button', { name: 'Remove header' });
    expect(remove.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    fireEvent.click(remove);
    expect(screen.queryByRole('textbox', { name: 'Header name' })).toBeNull();
    expect(onClose).not.toHaveBeenCalled();

    const close = screen.getByRole('button', { name: 'Close' });
    expect(close.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    fireEvent.click(close);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('exposes the selected service and whether Advanced is open', () => {
    render(<AddProviderDialog isEditing={false} onSave={vi.fn()} onClose={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: 'Gemini' }));
    expect(screen.getByRole('button', { name: 'Gemini', pressed: true })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Anthropic', pressed: false })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Advanced', expanded: false }));
    expect(screen.getByRole('button', { name: 'Advanced', expanded: true })).toBeTruthy();
  });
});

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

    expect(screen.getByRole('heading', { name: 'Edit primary provider' })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveProperty(
      'value',
      'Primary provider',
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
