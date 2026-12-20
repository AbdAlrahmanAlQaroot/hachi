// Changing the routing default model must move capability rows that inherited it,
// otherwise saving the panel pins every capability to the previous model.

import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { ApiError } from '../../../lib/data/client';
import ProviderSettings from './ProviderSettings';

const api = vi.hoisted(() => ({
  getProviders: vi.fn(),
  getRouting: vi.fn(),
  listAllModels: vi.fn(),
  setRouting: vi.fn(),
}));

vi.mock('../data', () => ({
  getProviders: api.getProviders,
  getRouting: api.getRouting,
  listAllModels: api.listAllModels,
  setRouting: api.setRouting,
  addProvider: vi.fn(),
  updateProvider: vi.fn(),
  removeProvider: vi.fn(),
  testConnection: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('ProviderSettings routing default model', () => {
  it('updates inherited capability rows when the default model changes', async () => {
    api.getProviders.mockResolvedValue({ providers: [] });
    api.getRouting.mockResolvedValue({
      default_model: 'gpt-4o-mini',
      capabilities: [
        { name: 'reasoning', label: 'Chat / reasoning', models: ['gpt-4o-mini'] },
        { name: 'coding', label: 'Code', models: ['gpt-4o-mini'] },
      ],
    });
    api.listAllModels.mockResolvedValue({ __primary__: ['gpt-4o-mini', 'gpt-4o'] });
    api.setRouting.mockResolvedValue({
      default_model: 'gpt-4o',
      capabilities: [
        { name: 'reasoning', label: 'Chat / reasoning', models: ['gpt-4o'] },
        { name: 'coding', label: 'Code', models: ['gpt-4o'] },
      ],
    });

    render(<ProviderSettings />);
    const defaultSelect = await screen.findByLabelText(/Default model/i);
    fireEvent.change(defaultSelect, { target: { value: 'gpt-4o' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save routing' }));

    await waitFor(() => expect(api.setRouting).toHaveBeenCalledTimes(1));
    expect(api.setRouting).toHaveBeenCalledWith('gpt-4o', {
      reasoning: ['gpt-4o'],
      coding: ['gpt-4o'],
    });
  });
});

describe('ProviderSettings load error (BB-267)', () => {
  it('says plainly that the engine is unreachable, and loads again on Retry', async () => {
    api.getProviders.mockRejectedValueOnce(new ApiError('API GET /config/providers → 502', 502));
    api.getProviders.mockResolvedValue({ providers: [] });
    api.getRouting.mockResolvedValue({ default_model: 'gpt-4o', capabilities: [] });
    api.listAllModels.mockResolvedValue({});

    render(<ProviderSettings />);

    expect(
      await screen.findByText(
        "Hachi can't reach its engine. Check that it is running, then retry.",
      ),
    ).toBeTruthy();
    expect(screen.queryByText(/API GET/)).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByRole('button', { name: 'Add provider' })).toBeTruthy();
  });

  it.each([
    [500, 'config_error'],
    [503, 'service_unavailable'],
  ])('keeps the message the gateway sent with a %i', async (status, code) => {
    api.getProviders.mockRejectedValue(
      new ApiError('The provider config file is not readable.', status, code),
    );
    api.getRouting.mockResolvedValue({ default_model: 'gpt-4o', capabilities: [] });
    api.listAllModels.mockResolvedValue({});

    render(<ProviderSettings />);

    expect(await screen.findByText('The provider config file is not readable.')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeTruthy();
  });
});
