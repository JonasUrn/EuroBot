import { apiClient, getApiBaseUrl } from './client';
import type {
  Document,
  DocumentWithContent,
  DocumentListResponse,
} from '@/types';

export const documentsApi = {
  upload: async (
    file: File,
    enterpriseLevel: boolean,
    project?: string
  ): Promise<Document> => {
    const formData = new FormData();
    formData.append('file', file);

    const params = new URLSearchParams({
      enterprise_level: String(enterpriseLevel),
    });
    if (project) {
      params.append('project', project);
    }

    const token =
      typeof window !== 'undefined'
        ? localStorage.getItem('access_token')
        : null;

    const response = await fetch(
      `${getApiBaseUrl()}/documents?${params.toString()}`,
      {
        method: 'POST',
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: formData,
      }
    );

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(errorText || `Upload failed: ${response.status}`);
    }

    return response.json();
  },

  list: (page = 1, pageSize = 20) =>
    apiClient<DocumentListResponse>(
      `/documents?page=${page}&page_size=${pageSize}`
    ),

  get: (documentId: string) =>
    apiClient<DocumentWithContent>(`/documents/${documentId}`),

  delete: (documentId: string) =>
    apiClient<void>(`/documents/${documentId}`, { method: 'DELETE' }),
};
