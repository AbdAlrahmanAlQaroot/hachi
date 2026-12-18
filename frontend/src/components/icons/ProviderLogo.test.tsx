import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { PROVIDER_KINDS } from '../../features/settings/components/AddProviderDialog';
import { ProviderLogo } from './ProviderLogo';

describe('ProviderLogo', () => {
  it.each(PROVIDER_KINDS.map((k) => k.value))('renders an inline SVG logo for "%s"', (kind) => {
    const html = renderToString(<ProviderLogo kind={kind} />);
    expect(html).toContain('<svg');
    expect(html).toMatch(/<path/);
  });

  it('matches the kind case-insensitively', () => {
    expect(renderToString(<ProviderLogo kind="OpenRouter" />)).toContain('<svg');
  });

  it('applies the requested size', () => {
    const html = renderToString(<ProviderLogo kind="anthropic" size={32} />);
    expect(html).toContain('width="32"');
    expect(html).toContain('height="32"');
  });

  it('falls back to a two-letter monogram for unknown kinds', () => {
    const html = renderToString(<ProviderLogo kind="acme-llm" />);
    expect(html).not.toContain('<svg');
    expect(html).toContain('AC');
  });

  it('does not treat Object prototype keys as registered logos', () => {
    const html = renderToString(<ProviderLogo kind="constructor" />);
    expect(html).not.toContain('<svg');
  });
});
