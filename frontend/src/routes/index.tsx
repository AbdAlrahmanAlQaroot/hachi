// Home: /. The conversation from features/conversation, with the activity panel from
// features/activity beside it.
// The optional `?session=<id>` search param shows a past session's transcript.

import { createFileRoute } from '@tanstack/react-router';
import { ActivityPanel } from '../features/activity/ActivityPanel';
import { ActivityToggle } from '../features/activity/ActivityToggle';
import { ACTIVITY_PANEL_ID, useActivityPanel } from '../features/activity/useActivityPanel';
import { allowAlways, approve, decline } from '../features/approvals/data';
import { Conversation } from '../features/conversation/Conversation';
import { validateConversationSearch } from '../features/conversation/search';

function HomeRoute() {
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

export const Route = createFileRoute('/')({
  validateSearch: validateConversationSearch,
  component: HomeRoute,
});
