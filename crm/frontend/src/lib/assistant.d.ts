export function mountAssistant(ask: (message: string) => Promise<{answer: string}>, page: string): () => void;
