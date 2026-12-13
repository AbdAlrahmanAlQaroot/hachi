// Approvals: /approvals. The page lives in features/approvals.

import { createFileRoute } from '@tanstack/react-router';
import { Approvals } from '../features/approvals/Approvals';

export const Route = createFileRoute('/approvals')({
  component: Approvals,
});
