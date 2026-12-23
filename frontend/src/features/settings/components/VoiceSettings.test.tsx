import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import VoiceSettings from './VoiceSettings';

const voice = vi.hoisted(() => ({
  getVoiceConfig: vi.fn(),
  setVoiceConfig: vi.fn(),
  speakText: vi.fn(),
}));

vi.mock('../../../lib/data/domains/voice', () => voice);

beforeEach(() => {
  // jsdom has no object URLs and does not play audio.
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => undefined);
  voice.getVoiceConfig.mockResolvedValue({
    stt_provider: 'openai',
    tts_provider: 'openai',
    tts_voice: 'alloy',
    stt_model: null,
    tts_model: null,
    elevenlabs_voice_id: null,
    available: { tts_providers: ['openai', 'elevenlabs'], voices: ['alloy', 'echo'] },
    configured: true,
  });
  voice.speakText.mockResolvedValue('blob:sample');
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

describe('VoiceSettings voice sample (BB-285)', () => {
  it('speaks a sample in which Hachi names itself', async () => {
    render(<VoiceSettings />);

    fireEvent.click(await screen.findByRole('button', { name: 'Test voice' }));

    await waitFor(() => expect(voice.speakText).toHaveBeenCalledTimes(1));
    expect(voice.speakText).toHaveBeenCalledWith(
      'Hi, this is Hachi. This is how Hachi will sound.',
      { provider: 'openai', voice: 'alloy' },
    );
  });
});
