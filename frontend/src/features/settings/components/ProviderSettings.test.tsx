// Changing the routing default model must move capability rows that inherited it,
// otherwise saving the panel pins every capability to the previous model.

import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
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
