import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { ConnectorLogo } from './ConnectorLogo';
import { Icon } from './Icon';

it.each(['google_calendar', 'google_drive', 'GitHub', 'slack'])(
  'leaves the accessible name to the text beside the %s logo',
  (id) => {
    const html = renderToStaticMarkup(<ConnectorLogo id={id} />);
    expect(html).toContain('aria-hidden="true"');
    expect(html).not.toContain(renderToStaticMarkup(<Icon name="plug" size={20} />));
  },
);

it('uses the plug for an unknown connector even if its id is an object property', () => {
  const plug = renderToStaticMarkup(<Icon name="plug" size={22} />);
  expect(renderToStaticMarkup(<ConnectorLogo id="constructor" size={22} />)).toBe(plug);
});

it('paints the Drive triangle and leaves its center open', () => {
  const html = renderToStaticMarkup(<ConnectorLogo id="google_drive" />);
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const faces = [...doc.querySelectorAll('svg polygon')];
  const fills = faces.map((face) => face.getAttribute('fill'));
  expect(fills).not.toContain('none');
  expect(new Set(fills).size).toBeGreaterThanOrEqual(3);

  // jsdom lacks SVG hit testing. Outside a convex face, the center lies on
  // different sides of its directed edges.
  for (const face of faces) {
    const points = (face.getAttribute('points') ?? '')
      .split(/\s+/)
      .map((point) => point.split(',').map((value) => Number(value) - 12));
    const sides = points.map(([x, y], index) => {
      const [nextX, nextY] = points[(index + 1) % points.length];
      return Math.sign(x * nextY - y * nextX);
    });
    expect(sides).toContain(-1);
    expect(sides).toContain(1);
  }
});
