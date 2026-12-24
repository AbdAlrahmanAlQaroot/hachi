// Conversation: /conversation. The page lives in features/conversation, with the
// activity panel from features/activity beside it.
// The optional `?session=<id>` search param shows a past session's transcript.

import { createFileRoute } from '@tanstack/react-router';
import { ActivityPanel } from '../features/activity/ActivityPanel';
import { ActivityToggle } from '../features/activity/ActivityToggle';
import { ACTIVITY_PANEL_ID, useActivityPanel } from '../features/activity/useActivityPanel';
import { allowAlways, approve, decline } from '../features/approvals/data';
import { Conversation } from '../features/conversation/Conversation';

interface ConversationSearch {
  session?: string;
}

function validateConversationSearch(search: Record<string, unknown>): ConversationSearch {
  return {
    session: typeof search.session === 'string' ? search.session : undefined,
  };
}

function ConversationRoute() {
  const activity = useActivityPanel();
  return (
    <Conversation
      headerActions={
        <ActivityToggle
          open={activity.open}
          onToggle={activity.toggle}
          controls={ACTIVITY_PANEL_ID}
        />
      }
      aside={
        activity.open ? (
          <ActivityPanel
            id={ACTIVITY_PANEL_ID}
            onAllowOnce={(id) => void approve(id)}
            onAlwaysAllow={(id) => void allowAlways(id)}
            onDecline={(id) => void decline(id)}
          />
        ) : null
      }
    />
  );
}

export const Route = createFileRoute('/conversation')({
  validateSearch: validateConversationSearch,
  component: ConversationRoute,
});
