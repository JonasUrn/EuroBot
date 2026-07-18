import { apiClient } from './client';
import type { OrgUser, CreateUserRequest } from '@/types';

export const usersApi = {
  listByOrg: (enterpriseId: string) =>
    apiClient<OrgUser[]>(`/users/organization/${enterpriseId}`),

  create: (data: CreateUserRequest) =>
    apiClient<OrgUser>('/users', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  delete: (userId: string) =>
    apiClient<void>(`/users/${userId}`, { method: 'DELETE' }),
};
