'use client';

import { useState, useEffect, useCallback } from 'react';
import { useAuth } from '@/context';
import { usersApi } from '@/api';
import { Spinner, IconButton } from '@/components/ui';
import { cn } from '@/lib/cn';
import type { OrgUser, UserRole, UserStatus } from '@/types';

const ROLE_BADGE: Record<UserRole, string> = {
  owner: 'bg-[#fef3c7] text-[#92400e]',
  admin: 'bg-[#e0ecff] text-[#2563eb]',
  employee: 'bg-emerald-500/20 text-emerald-700',
  user: 'bg-[#f3f4f6] text-[#6b7280]',
  anonymous: 'bg-[#f3f4f6] text-[#6b7280]',
};

const STATUS_BADGE: Record<UserStatus, string> = {
  active: 'bg-emerald-500/20 text-emerald-700',
  pending: 'bg-amber-100 text-amber-700',
};

const DEFAULT_BADGE_CLASS = 'bg-[#f3f4f6] text-[#6b7280]';

const formatDate = (dateString: string) =>
  new Date(dateString).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

const TrashIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    width="16"
    height="16"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <polyline points="3 6 5 6 21 6" />
    <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
    <path d="M10 11v6" />
    <path d="M14 11v6" />
    <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
  </svg>
);

const inputClass =
  'w-full rounded-lg border border-[#dce3f3] bg-white px-3 py-2 text-sm text-[#1f2937] placeholder:text-[#9ca3af] focus:border-[#5864f2] focus:outline-none focus:ring-1 focus:ring-[#5864f2] transition-colors';

const labelClass = 'block text-sm font-medium text-[#374151] mb-1';

export function UsersView() {
  const { user } = useAuth();
  const enterpriseId = user?.enterprise_id ?? '';

  const [users, setUsers] = useState<OrgUser[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  const [email, setEmail] = useState('');
  const [role, setRole] = useState<'employee' | 'admin'>('employee');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState(false);

  const fetchUsers = useCallback(async () => {
    if (!enterpriseId) return;
    setIsLoading(true);
    setFetchError(null);
    try {
      const data = await usersApi.listByOrg(enterpriseId);
      setUsers(data);
    } catch (err) {
      setFetchError(
        err instanceof Error ? err.message : 'Failed to load users'
      );
    } finally {
      setIsLoading(false);
    }
  }, [enterpriseId]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) return;
    setIsSubmitting(true);
    setFormError(null);
    setFormSuccess(false);
    try {
      await usersApi.create({
        email: email.trim(),
        role,
        enterprise_id: enterpriseId,
      });
      setEmail('');
      setRole('employee');
      setFormSuccess(true);
      setTimeout(() => setFormSuccess(false), 3000);
      await fetchUsers();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to create user';
      try {
        const parsed = JSON.parse(msg);
        setFormError(parsed.detail ?? msg);
      } catch {
        setFormError(msg);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (userId: string, userEmail: string) => {
    if (userId === user?.id) return;
    if (!window.confirm(`Delete user ${userEmail}? This cannot be undone.`))
      return;
    setDeletingId(userId);
    try {
      await usersApi.delete(userId);
      setUsers((prev) => prev.filter((u) => u.id !== userId));
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to delete user');
    } finally {
      setDeletingId(null);
    }
  };

  const STAFF_ROLES: UserRole[] = ['owner', 'admin', 'employee'];
  const visibleUsers = users
    .filter((u) => STAFF_ROLES.includes(u.role))
    .filter(
      (u) =>
        searchQuery.trim() === '' ||
        u.email.toLowerCase().includes(searchQuery.toLowerCase())
    );

  return (
    <div className="flex h-full flex-col">
      <div className="mb-4 rounded-lg border border-[#dbe3f4] bg-[#f8faff] px-4 py-3 text-xs leading-5 text-[#64748b]">
        We appreciate any feedback or error reports. Please email{' '}
        <a
          href="mailto:support@flowabot.com"
          className="font-semibold text-[#5864f2]"
        >
          support@flowabot.com
        </a>
        . Thanks for helping us build this demo.
      </div>
      {/* Content grid */}
      <div className="flex-1 overflow-hidden">
        <div className="grid h-full grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Add User Form */}
          <div className="flex flex-col rounded-xl border border-[#dbe3f4] bg-white shadow-sm overflow-hidden">
            <div className="border-b border-[#e5e7eb] bg-[#f8faff] px-5 py-4">
              <h3 className="text-lg font-semibold text-[#1f2937]">
                Add Team Member
              </h3>
              <p className="mt-0.5 text-sm text-[#6b7280]">
                Invite an employee or admin to your organization
              </p>
            </div>
            <div className="flex-1 p-5">
              <form onSubmit={handleSubmit} className="flex flex-col gap-4">
                <div>
                  <label htmlFor="user-email" className={labelClass}>
                    Email address
                  </label>
                  <input
                    id="user-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="colleague@company.com"
                    required
                    className={inputClass}
                  />
                </div>

                <div>
                  <label htmlFor="user-role" className={labelClass}>
                    Role
                  </label>
                  <select
                    id="user-role"
                    value={role}
                    onChange={(e) =>
                      setRole(e.target.value as 'employee' | 'admin')
                    }
                    className={inputClass}
                  >
                    <option value="employee">Employee</option>
                    <option value="admin">Admin</option>
                  </select>
                </div>

                {formError && (
                  <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
                    {formError}
                  </div>
                )}

                {formSuccess && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
                    Invite sent successfully. User is pending until accepted.
                  </div>
                )}

                <button
                  type="submit"
                  disabled={isSubmitting || !email.trim()}
                  className="mt-1 flex w-full items-center justify-center gap-2 rounded-lg bg-[#5864f2] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#4a55e0] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {isSubmitting ? (
                    <>
                      <Spinner size="sm" />
                      Sending...
                    </>
                  ) : (
                    'Send Invite'
                  )}
                </button>
              </form>
            </div>
          </div>

          {/* Users List */}
          <div className="flex flex-col rounded-xl border border-[#dbe3f4] bg-white shadow-sm overflow-hidden min-h-0">
            <div className="border-b border-[#e5e7eb] bg-[#f8faff] px-5 py-4 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-semibold text-[#1f2937]">
                  Team Members
                </h3>
                <span className="text-sm text-[#6b7280]">
                  {isLoading ? '' : `${visibleUsers.length}`}
                </span>
              </div>
              <div className="relative">
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by email..."
                  className="w-full rounded-lg border border-[#dce3f3] bg-white py-2 pl-9 pr-3 text-sm text-[#1f2937] placeholder:text-[#9ca3af] focus:border-[#5864f2] focus:outline-none focus:ring-1 focus:ring-[#5864f2] transition-colors"
                />
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9ca3af]"
                >
                  <circle cx="11" cy="11" r="7" />
                  <line x1="21" y1="21" x2="16.65" y2="16.65" />
                </svg>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto">
              {isLoading ? (
                <div className="flex items-center justify-center h-32">
                  <Spinner />
                </div>
              ) : fetchError ? (
                <div className="p-4 text-sm text-red-500">{fetchError}</div>
              ) : visibleUsers.length === 0 ? (
                <div className="p-6 text-center text-sm text-[#6b7280]">
                  {searchQuery.trim()
                    ? 'No members match your search'
                    : 'No team members yet'}
                </div>
              ) : (
                <ul className="divide-y divide-[#eef2f7]">
                  {visibleUsers.map((u) => {
                    const isCurrentUser = u.id === user?.id;

                    return (
                      <li
                        key={u.id}
                        className="flex items-center gap-3 p-4 hover:bg-[#f7f9ff] transition-colors"
                      >
                        {/* Avatar */}
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#edf2ff] text-sm font-semibold text-[#5864f2]">
                          {u.email[0].toUpperCase()}
                        </div>

                        {/* Email + date */}
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-medium text-[#111827]">
                            {u.email}
                          </p>
                          <p className="text-xs text-[#9ca3af]">
                            Added {formatDate(u.created_at)}
                          </p>
                        </div>

                        {/* Status + role badges */}
                        <span
                          className={cn(
                            'shrink-0 rounded px-2 py-0.5 text-xs font-medium capitalize',
                            STATUS_BADGE[u.status] ?? DEFAULT_BADGE_CLASS
                          )}
                        >
                          {u.status}
                        </span>
                        <span
                          className={cn(
                            'shrink-0 rounded px-2 py-0.5 text-xs font-medium capitalize',
                            ROLE_BADGE[u.role] ?? DEFAULT_BADGE_CLASS
                          )}
                        >
                          {u.role}
                        </span>

                        {/* Delete */}
                        {!isCurrentUser &&
                          u.role !== 'owner' &&
                          (deletingId === u.id ? (
                            <Spinner size="sm" className="text-[#9ca3af]" />
                          ) : (
                            <IconButton
                              icon={<TrashIcon />}
                              label="Delete user"
                              size="sm"
                              onClick={() => handleDelete(u.id, u.email)}
                              className="text-[#9ca3af] hover:text-red-500 hover:bg-red-50"
                            />
                          ))}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
