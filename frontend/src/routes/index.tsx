// Home: /. The page lives in features/home.

import { createFileRoute } from '@tanstack/react-router';
import { allowAlways, approve, decline } from '../features/approvals/data';
import { Home } from '../features/home/Home';

function HomeRoute() {
  return (
    <Home
      onAllowOnce={(id) => void approve(id)}
      onAlwaysAllow={(id) => void allowAlways(id)}
      onDecline={(id) => void decline(id)}
    />
  );
}

export const Route = createFileRoute('/')({
  component: HomeRoute,
});
