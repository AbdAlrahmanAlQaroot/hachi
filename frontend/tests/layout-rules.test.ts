import { describe, expect, it } from 'vitest';
import { phoneBlock, ruleBody, stylesheet } from './module-css';

// Layout guards that jsdom can't measure, read from the stylesheets (see module-css.ts).

describe('Home: the ask input keeps its height on a phone (BB-253)', () => {
  // On a phone the ask form stacks into a column. The input's `flex: 1` then applies
  // to the vertical axis with a zero basis, and the input shrinks to its text height.
  it('drops the row flex rule inside the phone block', () => {
    const css = stylesheet('../src/features/home/components/StartCard.module.css');
    expect(ruleBody(css, 'askInput')).toMatch(/flex\s*:\s*1\s*;/);
    expect(ruleBody(phoneBlock(css), 'askForm')).toMatch(/flex-direction\s*:\s*column/);
    expect(ruleBody(phoneBlock(css), 'askInput')).toMatch(/flex\s*:\s*none\s*;/);
  });
});

describe('Integrations: account cards keep two columns on wide screens (BB-254)', () => {
  // The cards sit in a fixed-width column, so a third grid column at 1440px and up
  // only made each card narrower and wrapped its name and status.
  it('has no wide-screen rule that forces the grid to three columns', () => {
    const css = stylesheet('../src/styles/responsive.css');
    const wide = css.slice(css.indexOf('@media (min-width: 1440px)'));
    expect(css).toContain('@media (min-width: 1440px)');
    expect(wide).not.toContain('.hachi-int-grid');
  });
});
