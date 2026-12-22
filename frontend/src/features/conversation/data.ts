import { loadSessionMessages } from '../../lib/data/domains/chat';
import { capMessages, useStore } from '../../lib/store/store';
import { initialHistory } from './store';

/** Keep the read-only transcript out of the live stream, even if the request finishes late. */
export function openPastConversation(sessionId: string, onUnavailable: () => void): () => void {
  const { hydrate, showToast } = useStore.getState();
  let closed = false;

  void loadSessionMessages(sessionId).then(
    (messages) => {
      if (closed) return;
      if (messages === null) {
        showToast('Session not found. Showing the current conversation', 'info');
        onUnavailable();
        return;
      }
      hydrate({ pastConversation: { sessionId, messages: capMessages(messages) } });
    },
    () => {
      if (closed) return;
      showToast('Could not load session history', 'blocked');
      onUnavailable();
    },
  );

  return () => {
    closed = true;
    hydrate(initialHistory);
  };
}
