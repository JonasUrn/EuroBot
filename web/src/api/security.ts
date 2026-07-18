import { apiClient } from './client';

export const securityApi = {
  getPublicKey: () =>
    apiClient<{ public_key: string }>('/security/public-key', {
      skipAuth: true,
    }),
};
