import { describe, it, expect, afterEach } from 'vitest';
import { cleanup, render } from '@testing-library/react';
import { useStore } from '../src/lib/store/store';
import { ConversationComposer } from '../src/features/conversation/components/composer/ConversationComposer';
import { PushToTalkRow } from '../src/features/conversation/components/composer/PushToTalkRow';
import { AttachmentChip } from '../src/features/conversation/components/composer/AttachmentChip';
import { type CssModules, GLOBAL_CSS, allRules, shadowed, stateRules } from './state-rules';

// Regression guard for BB-201 / BB-228: composer attach, push-to-talk leave-voice,
// and attachment remove buttons must not shadow their global :hover background/color
// rules with inline styles.

const MODULES: CssModules = import.meta.glob<{ default: Record<string, string> }>(
  '../src/features/conversation/**/*.module.css',
  { eager: true },
);

describe('Conversation composer: inline styles must not shadow hover rules (BB-228)', () => {
  afterEach(cleanup);

  it('loaded interactive.css hover rules for composer attach and attachment remove buttons', () => {
    const rules = stateRules(GLOBAL_CSS);
    expect(rules.get('hachi-composer-attach-btn')?.get('hover')).toContain('background');
    expect(rules.get('hachi-composer-attach-btn')?.get('hover')).toContain('color');
    expect(rules.get('hachi-attachment-remove-btn')?.get('hover')).toContain('background');
    expect(rules.get('hachi-attachment-remove-btn')?.get('hover')).toContain('color');
  });

  it('composer attach button hover rule can apply', () => {
    useStore.setState({ composer: '', slashOpen: false, streaming: false, pendingAttachments: [] });
    const { container } = render(
      <ConversationComposer
        onOpenSessionsPicker={() => undefined}
        onStartContinuous={() => undefined}
        gatewayReady={true}
      />,
    );
    expect(container.querySelector('.hachi-composer-attach-btn')).not.toBeNull();
    const { findings, checked } = shadowed(container, allRules(MODULES));
    expect(checked).toBeGreaterThanOrEqual(1);
    expect(findings).toEqual([]);
  });

  it('push-to-talk leave-voice button hover rule can apply', () => {
    const { container } = render(
      <PushToTalkRow
        recording={false}
        onHoldStart={() => undefined}
        onHoldEnd={() => undefined}
        onLeave={() => undefined}
      />,
    );
    expect(container.querySelector('.hachi-composer-attach-btn')).not.toBeNull();
    const { findings, checked } = shadowed(container, allRules(MODULES));
    expect(checked).toBeGreaterThanOrEqual(1);
    expect(findings).toEqual([]);
  });

  it('attachment chip remove button hover rule can apply', () => {
    const { container } = render(
      <AttachmentChip
        attachment={{
          fileId: 'file-1',
          name: 'notes.txt',
          mediaType: 'text/plain',
          size: 128,
        }}
        onRemove={() => undefined}
      />,
    );
    expect(container.querySelector('.hachi-attachment-remove-btn')).not.toBeNull();
    const { findings, checked } = shadowed(container, allRules(MODULES));
    expect(checked).toBeGreaterThanOrEqual(1);
    expect(findings).toEqual([]);
  });
});
