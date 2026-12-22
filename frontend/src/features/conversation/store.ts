import type { ChatMessage } from '../../lib/data/types';

export interface ConversationHistory {
  pastConversation: { sessionId: string; messages: ChatMessage[] } | null;
}

export const initialHistory: ConversationHistory = { pastConversation: null };
