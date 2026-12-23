import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { NavItem } from '../src/components/shell/NavItem';

// Regression guard for BB-262: the sidebar link set `background` inline, which beats
// the `.hachi-nav-item` hover and `[aria-current="page"]` rules in interactive.css, so
// neither the hover nor the current page ever got its background.

vi.mock('@tanstack/react-router', () => ({
  Link: ({ to, children, ...rest }: { to: string; children: React.ReactNode }) => (
    <a href={to} {...rest}>
      {children}
    </a>
  ),
}));

describe('NavItem: the stylesheet owns the background (BB-262)', () => {
  afterEach(cleanup);

  it('marks the current page and leaves its background to CSS', () => {
    render(<NavItem label="Work" icon="work" route="/work" active />);
    const link = screen.getByRole('link', { name: 'Work' });
    expect(link.getAttribute('aria-current')).toBe('page');
    expect(link.classList.contains('hachi-nav-item')).toBe(true);
    expect(link.style.background).toBe('');
  });
});
