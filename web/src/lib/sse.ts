export interface SSEOptions<T> {
  url: string;
  method?: 'GET' | 'POST';
  body?: object;
  headers?: Record<string, string>;
  onMessage: (data: T) => void;
  onError: (error: Error) => void;
  onComplete: () => void;
}

function parseSSEErrorMessage(responseText: string, status: number): string {
  if (!responseText) return `Request failed with status ${status}`;

  try {
    const parsed = JSON.parse(responseText) as {
      detail?: string | { msg?: string }[];
      message?: string;
      error?: string;
    };

    if (typeof parsed.detail === 'string' && parsed.detail.trim()) {
      return parsed.detail;
    }

    if (Array.isArray(parsed.detail) && parsed.detail.length > 0) {
      const validationMessage = parsed.detail
        .map((item) => item?.msg)
        .filter(
          (msg): msg is string => typeof msg === 'string' && msg.length > 0
        )
        .join(', ');
      if (validationMessage) return validationMessage;
    }

    if (typeof parsed.message === 'string' && parsed.message.trim()) {
      return parsed.message;
    }

    if (typeof parsed.error === 'string' && parsed.error.trim()) {
      return parsed.error;
    }
  } catch {
    // Fall back to raw response text when the body is not JSON.
  }

  return responseText;
}

export function createSSEStream<T>(options: SSEOptions<T>): () => void {
  const controller = new AbortController();

  (async () => {
    try {
      const response = await fetch(options.url, {
        method: options.method || 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
          ...options.headers,
        },
        body: options.body ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });

      if (!response.ok) {
        const errorBody = await response.text();
        throw new Error(parseSSEErrorMessage(errorBody, response.status));
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      if (!reader) {
        throw new Error('No response body');
      }

      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();

        if (done) {
          options.onComplete();
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const jsonStr = line.slice(6);
            if (jsonStr.trim()) {
              try {
                const data = JSON.parse(jsonStr) as T;
                options.onMessage(data);
              } catch (e) {
                console.error('Failed to parse SSE data:', e);
              }
            }
          }
        }
      }
    } catch (error) {
      if (error instanceof Error && error.name !== 'AbortError') {
        options.onError(error);
      }
    }
  })();

  return () => controller.abort();
}
