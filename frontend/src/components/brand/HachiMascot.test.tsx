import { cleanup, render } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { HachiMascot, type MascotState } from './HachiMascot';

afterEach(cleanup);

function stillDrawing(state: MascotState) {
  const { container } = render(<HachiMascot state={state} reduceMotion />);
  return Array.from(container.querySelectorAll('path'), (path) => path.getAttribute('d'));
}

it('distinguishes work from watch without motion or decorative cues', () => {
  expect(stillDrawing('working')).not.toEqual(stillDrawing('on-watch'));
});
