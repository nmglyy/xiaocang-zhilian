import { requestClient } from '#/api/request';

export interface AiAgent {
  key: string;
  name: string;
  description: string;
  enabled: boolean;
}

export interface AiMessage {
  id: string;
  role: 'user' | 'assistant' | 'system' | 'tool' | string;
  content: string;
  structured?: {
    summary?: string;
    risks?: Array<{ level?: string; title?: string; detail?: string }>;
    refs?: Array<{ type?: string; id?: string; number?: string }>;
    draft_follow_up?: {
      activity_type?: string;
      related_type?: string;
      related_id?: string;
      title?: string;
      content?: string;
      next_follow_at?: string;
      status?: string;
      channel?: string;
    };
    draft_approval?: {
      suggestion?: 'approve' | 'reject' | 'review' | string;
      approve_comment?: string;
      reject_comment?: string;
      ticket_id?: string;
      business_type?: string;
      business_id?: string;
      business_number?: string;
    };
  };
  tool_traces?: Array<Record<string, any>>;
  usage?: Record<string, any>;
  created_at?: string;
}

export interface AiSession {
  id: string;
  agent_key: string;
  title: string;
  business_type: string;
  business_id: string;
  business_number: string;
  context?: Record<string, any>;
  status: string;
  messages?: AiMessage[];
  created_at?: string;
}

export interface AiChatResult {
  session_id: string;
  reply: AiMessage;
  mode: 'llm' | 'offline' | string;
}

export function getAiAgentsApi() {
  return requestClient.get<AiAgent[]>('/api/core/ai/agents');
}

export function createAiSessionApi(data: {
  agent_key: string;
  business_type?: string;
  business_id?: string;
  title?: string;
  context?: Record<string, any>;
}) {
  return requestClient.post<AiSession>('/api/core/ai/sessions', data);
}

export function getAiSessionApi(sessionId: string) {
  return requestClient.get<AiSession>(`/api/core/ai/sessions/${sessionId}`);
}

export function postAiMessageApi(sessionId: string, content: string) {
  return requestClient.post<AiChatResult>(
    `/api/core/ai/sessions/${sessionId}/messages`,
    { content },
    { timeout: 90_000 },
  );
}
