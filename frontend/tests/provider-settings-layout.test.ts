import { describe, expect, it } from 'vitest';
import { ruleBody, selectorBody, stylesheet } from './module-css';

describe('Provider settings layout and contrast (BB-289)', () => {
  const panel = stylesheet('../src/features/settings/components/ProviderSettings.module.css');
  const dialog = stylesheet('../src/features/settings/components/AddProviderDialog.module.css');

  it('keeps routing hints and connection errors readable', () => {
    expect(ruleBody(panel, 'overrideRowStub')).not.toContain('opacity:');
    expect(ruleBody(panel, 'errorDetail')).toContain('color: var(--hachi-danger-fg)');
    expect(ruleBody(dialog, 'probeResultError')).toContain('color: var(--hachi-danger-fg)');
  });

  it('lets the removal confirmation and the routing selector move below their neighbors', () => {
    expect(ruleBody(panel, 'cardActions')).toContain('flex-wrap: wrap');
    expect(ruleBody(panel, 'overrideRow')).toContain('flex-wrap: wrap');
  });

  it('fits service tiles to the available width and lets the dialog actions wrap', () => {
    expect(ruleBody(dialog, 'kindGrid')).toContain('repeat(auto-fit, minmax(');
    expect(ruleBody(dialog, 'footer')).toContain('flex-wrap: wrap');
  });

  it('leaves room to tap the card actions, close and key reveal controls', () => {
    const actions = selectorBody(panel, '.cardActions button') ?? '';
    const icons = selectorBody(dialog, '.closeButton, .revealKeyButton, .removeHeaderButton') ?? '';
    for (const controls of [actions, icons]) {
      expect(controls).toContain('min-height: calc(var(--space-7) - var(--space-1))');
      expect(controls).toContain('min-width: calc(var(--space-7) - var(--space-1))');
    }
  });
});
