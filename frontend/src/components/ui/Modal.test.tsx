import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { Modal } from './Modal';

afterEach(cleanup);

describe('Modal panel', () => {
  function renderModal() {
    render(
      <Modal onClose={() => {}} titleId="t" width={520}>
        <h2 id="t">Add MCP server</h2>
        <button type="button">Register server</button>
      </Modal>,
    );
    return screen.getByRole('dialog', { name: 'Add MCP server' });
  }

  it('scrolls when its content is taller than the screen (BB-265)', () => {
    // The panel is capped at 88vh. With `overflow: hidden`, a form taller than the
    // cap had its Cancel and submit buttons cut off with no way to reach them.
    const panel = renderModal();

    expect(panel.style.maxHeight).toBe('88vh');
    expect(panel.style.overflowY).toBe('auto');
  });

  it('never grows wider than the padded backdrop (BB-265)', () => {
    // `96vw` ignored the backdrop's padding, so a 520px dialog ran past a phone's edge.
    const panel = renderModal();

    expect(panel.style.maxWidth).toBe('100%');
    // The cap resolves against the backdrop's grid track, which must be the screen
    // width and not the panel's own width.
    expect(panel.parentElement?.style.gridTemplateColumns).toBe('minmax(0, 1fr)');
  });
});
