export interface AssistantVoice {
  stt?: (audio: Blob) => Promise<{ transcript: string; language?: string | null }>;
  tts?: (text: string) => Promise<Blob>;
}

export function mountAssistant(
  ask: (message: string) => Promise<{ answer: string }>,
  page: string,
  voice?: AssistantVoice,
): () => void;
