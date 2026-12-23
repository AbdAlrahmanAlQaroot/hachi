import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import type { ChatMessage } from '../../../lib/data/types';
import { MessageItem } from './MessageItem';

// jsdom has neither the Clipboard API nor document.execCommand, so each test
// installs the ones it needs and removes them afterwards.
function installClipboard(writeText: (text: string) => Promise<void>): void {
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
}

function installExecCommand(execCommand: (command: string) => boolean): void {
  Object.defineProperty(document, 'execCommand', { value: execCommand, configurable: true });
}

function renderMessage(msg: ChatMessage): void {
  render(<MessageItem msg={msg} isLast={true} isStreaming={false} operator={false} />);
}

const yourMessage: ChatMessage = {
  id: 1,
  role: 'you',
  text: 'Find refurbished laptops with 16 GB of RAM',
  cards: [],
};

const hachiReply: ChatMessage = {
  id: 2,
  role: 'hachi',
  text: 'Here are three places to look.',
  cards: [],
};

afterEach(() => {
  cleanup();
  Reflect.deleteProperty(navigator, 'clipboard');
  Reflect.deleteProperty(document, 'execCommand');
});

describe('MessageItem copy', () => {
  it('lets you copy your own message', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined);
    installClipboard(writeText);
    renderMessage(yourMessage);

    fireEvent.click(screen.getByRole('button', { name: 'Copy message' }));

    expect(await screen.findByRole('button', { name: 'Copied!' })).toBeVisible();
    expect(writeText).toHaveBeenCalledWith('Find refurbished laptops with 16 GB of RAM');
  });

  it('shows no copy button when your message is only attachments', () => {
    renderMessage({
      ...yourMessage,
      text: '',
      attachments: [{ name: 'specs.pdf', mediaType: 'application/pdf', size: 2048 }],
    });

    expect(screen.getByText('specs.pdf')).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Copy message' })).toBeNull();
  });

  it('copies a reply when the browser has no Clipboard API (BB-348)', async () => {
    const execCommand = vi.fn<(command: string) => boolean>().mockReturnValue(true);
    installExecCommand(execCommand);
    renderMessage(hachiReply);

    fireEvent.click(screen.getByRole('button', { name: 'Copy message' }));

    expect(await screen.findByRole('button', { name: 'Copied!' })).toBeVisible();
    expect(execCommand).toHaveBeenCalledWith('copy');
  });
});
