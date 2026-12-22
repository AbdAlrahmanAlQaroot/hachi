import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SettingsNav } from './SettingsNav';

afterEach(cleanup);

describe('Settings navigation', () => {
  it('reveals the selected section when opening a direct link on a phone', () => {
    const original = HTMLElement.prototype.scrollIntoView;
    const scroll = vi.fn();
    HTMLElement.prototype.scrollIntoView = scroll;
    try {
      render(<SettingsNav active="models" onSelect={vi.fn()} orientation="horizontal" />);
      const models = screen.getByRole('button', { name: 'AI & models', current: 'page' });
      expect(scroll.mock.contexts).toEqual([models]);
      expect(scroll).toHaveBeenCalledWith({ block: 'nearest', inline: 'nearest' });
    } finally {
      HTMLElement.prototype.scrollIntoView = original;
    }
  });
});
