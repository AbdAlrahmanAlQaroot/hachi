import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { SkipLink } from './SkipLink';

afterEach(cleanup);

describe('SkipLink (BB-283)', () => {
  it('moves focus to the page content', () => {
    render(
      <>
        <SkipLink targetId="content" />
        <a href="/work">Work</a>
        <main id="content" tabIndex={-1} />
      </>,
    );

    fireEvent.click(screen.getByRole('link', { name: 'Skip to content' }));

    expect(document.activeElement).toBe(screen.getByRole('main'));
  });
});
