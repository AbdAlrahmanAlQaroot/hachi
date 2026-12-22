import { describe, expect, it } from 'vitest';
import { stylesheet } from './module-css';

// The explicit theme scopes must undo everything the OS-level dark block sets.
// Otherwise choosing the light theme on a dark-OS machine leaves dark state colors
// on the cream canvas, at about 2.2:1 (BB-264).

const CSS = stylesheet('../src/styles/tokens/colors.css');

/** The custom properties declared in the first `selector` rule at or after `from`. */
function tokensIn(selector: string, from = 0): Set<string> {
  const start = CSS.indexOf(selector, from);
  const body = CSS.slice(CSS.indexOf('{', start) + 1, CSS.indexOf('}', start));
  return new Set([...body.matchAll(/(--[\w-]+)\s*:/g)].map(([, name]) => name));
}

describe('colors.css theme scopes (BB-264)', () => {
  const osDark = tokensIn(':root', CSS.indexOf('@media (prefers-color-scheme: dark)'));

  it.each(['[data-theme="light"]', '[data-theme="dark"]'])(
    '%s sets every token the OS dark block sets',
    (selector) => {
      const scoped = tokensIn(selector);
      const missing = [...osDark].filter((name) => !scoped.has(name));
      expect(missing).toEqual([]);
    },
  );
});
