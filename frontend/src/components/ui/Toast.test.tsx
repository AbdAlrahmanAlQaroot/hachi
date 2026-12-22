import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { Toast } from './Toast';

afterEach(() => {
  cleanup();
});

describe('Toast dismiss button (BB-282)', () => {
  it('shows an icon, keeps its label, and dismisses on click', () => {
    const onDismiss = vi.fn();
    render(<Toast message="Task complete. Hachi is resting" onDismiss={onDismiss} />);

    const dismiss = screen.getByRole('button', { name: 'Dismiss' });
    expect(dismiss.textContent).toBe('');
    expect(dismiss.querySelector('svg')).not.toBeNull();

    fireEvent.click(dismiss);
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });

  it('has no dismiss button when it cannot be dismissed', () => {
    render(<Toast message="Task complete. Hachi is resting" />);
    expect(screen.queryByRole('button', { name: 'Dismiss' })).toBeNull();
  });
});
