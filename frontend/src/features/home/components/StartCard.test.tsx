import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useStore } from '../../../lib/store/store';
import { StartCard } from './StartCard';

vi.mock('@tanstack/react-router', () => ({ useNavigate: () => vi.fn() }));

const INITIAL = useStore.getState();

afterEach(() => {
  cleanup();
  useStore.setState(INITIAL, true);
});

describe('StartCard ask input (BB-277)', () => {
  it('has an accessible name that does not depend on the placeholder', () => {
    render(<StartCard />);

    const input = screen.getByRole('textbox', { name: 'Ask Hachi to do something' });
    expect(input.getAttribute('aria-label')).toBe('Ask Hachi to do something');

    fireEvent.change(input, { target: { value: 'tidy the inbox' } });
    expect(screen.getByDisplayValue('tidy the inbox')).toBe(input);
  });
});
