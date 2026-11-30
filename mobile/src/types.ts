export type RouteName = "rag" | "tool" | "direct";

export type Source = {
  filename: string;
  page: number;
  snippet: string;
};

export type ToolCall = {
  name: string;
  args: Record<string, unknown>;
  result: unknown;
};

export type ChatResponse = {
  answer: string;
  route: RouteName;
  reason: string;
  sources: Source[];
  tool_calls: ToolCall[];
};

export type DocumentInfo = {
  id: string;
  filename: string;
  chunk_count: number;
  uploaded_at: string;
};

export type TaskInfo = {
  id: number;
  title: string;
  description: string | null;
  due_date: string | null;
  created_at: string;
};

export type HealthInfo = {
  status: string;
  llm_mode: string;
  model: string;
  embeddings: string;
  embedding_model: string;
  vector_store: string;
  mcp_transport: string;
  documents: number;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  timestamp?: number;
  route?: RouteName;
  reason?: string;
  sources?: Source[];
  toolCalls?: ToolCall[];
};
