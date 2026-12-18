import { describe, it, expect, afterEach } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { useStore } from '../src/lib/store/store';
import type { ChatMessage } from '../src/lib/data/types';
import { MessageItem } from '../src/features/conversation/components/MessageItem';
import { ConversationComposer } from '../src/features/conversation/components/composer/ConversationComposer';
import { PushToTalkRow } from '../src/features/conversation/components/composer/PushToTalkRow';
import { AttachmentChip } from '../src/features/conversation/components/composer/AttachmentChip';
import { moduleDeclarations } from './module-css';
import { type CssModules, GLOBAL_CSS, allRules, shadowed, stateRules } from './state-rules';

// Regression guard for BB-201 / BB-228 / BB-237: conversation buttons (composer attach,
// push-to-talk leave-voice, attachment remove, and MessageItem retry) must declare
// their resting and :hover backgrounds in CSS without shadowing them with inline styles.

const MODULES: CssModules = import.meta.glob<{ default: Record<string, string> }>(
  '../src/features/conversation/**/*.module.css',
  { eager: true },
);

describe('Conversation: inline styles must not shadow hover rules (BB-228, BB-237)', () => {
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

  it('error retry button keeps a transparent resting background and its hover rule can apply', () => {
    const errorMsg: ChatMessage = {
      id: 1,
      role: 'hachi',
      text: 'Something went wrong. Please try again.',
      cards: [],
      error: true,
    };
    const { container } = render(
      <MessageItem
        msg={errorMsg}
        isLast={true}
        isStreaming={false}
        operator={false}
        onRetry={() => undefined}
      />,
    );
    const retryBtn = screen.getByRole('button', { name: 'Retry' });
    const { findings, checked } = shadowed(container, allRules(MODULES));
    expect(checked).toBeGreaterThanOrEqual(1);
    expect(findings).toEqual([]);
    expect(retryBtn.classList.contains('hachi-danger-outline-btn')).toBe(false);
    expect(moduleDeclarations(retryBtn, MODULES).get('background')).toBe('transparent');
  });
});
