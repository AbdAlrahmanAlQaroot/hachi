import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { LoyalLoop as KitLoop } from '../../design-system/components/feedback/LoyalLoop.jsx';
import { LoyalLoop } from '../src/components/ui/LoyalLoop';

function svg(markup: string) {
  return new DOMParser().parseFromString(markup, 'image/svg+xml').documentElement;
}

const app = svg(renderToStaticMarkup(<LoyalLoop reduceMotion />));
const track = app.querySelector('path')?.getAttribute('d');

it('keeps the full track visible behind the moving stroke in the design kit', () => {
  const kit = svg(renderToStaticMarkup(<KitLoop />));
  const paths = [...kit.querySelectorAll('path')];
  expect(paths.map((path) => path.getAttribute('d'))).toEqual([track, track]);
  expect(paths[0].hasAttribute('stroke-dasharray')).toBe(false);
});

describe.each(['design-system/assets', 'docs/brand/hachi'])('%s', (folder) => {
  function asset(name: string) {
    return svg(readFileSync(join(import.meta.dirname, '../..', folder, name), 'utf8'));
  }

  it('exports the same complete figure eight as the app at rest', () => {
    const loop = asset('hachi-loop.svg');
    expect(loop.getAttribute('viewBox')).toBe(app.getAttribute('viewBox'));
    expect(loop.querySelector('path')?.getAttribute('d')).toBe(track);
    expect(loop.querySelector('[transform]')).toBeNull();
  });

  it('adapts the standalone silhouette to dark surfaces without overriding inline color', () => {
    const mark = asset('hachi-mark-knockout.svg');
    expect(mark.querySelector('[fill="currentColor"]')).not.toBeNull();
    expect(mark.querySelector('style')?.textContent).toMatch(
      /svg:root\s*\{[^}]*color-scheme:\s*light dark/,
    );
  });
});
