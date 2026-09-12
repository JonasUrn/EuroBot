'use client';

import { useState, useEffect, useCallback, useMemo } from 'react';
import { useAuth } from '@/context';
import { usersApi } from '@/api';
import {
  Avatar,
  Badge,
  Button,
  Card,
  CardHeader,
  Input,
  Spinner,
  labelClass,
} from '@/components/ui';
import { cn } from '@/lib/cn';
import type { OrgUser, UserRole, UserStatus } from '@/types';

type StatusFilter = 'all' | UserStatus;

const STATUS_FILTERS: { key: StatusFilter; label: string }[] = [
  { key: 'all', label: 'Everyone' },
  { key: 'active', label: 'Active' },
  { key: 'pending', label: 'Pending' },
];

const ROLE_LABEL: Record<string, string> = {
  owner: 'Owner',
  admin: 'Manages everything',
  employee: 'Answers customers',
};

const STAFF_ROLES: UserRole[] = ['owner', 'admin', 'employee'];

const ROLE_CHOICES = [
  {
    value: 'employee' as const,
    title: 'Answer customers',
    body: 'Read the inbox and reply. Cannot change settings.',
  },
  {
    value: 'admin' as const,
    title: 'Manage everything',
    body: 'Also upload documents, invite people and edit settings.',
  },
];

export function UsersView() {
  const { user } = useAuth();
  const enterpriseId = user?.enterprise_id ?? '';

  const [users, setUsers] = useState<OrgUser[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');

  const [email, setEmail] = useState('');
  const [role, setRole] = useState<'employee' | 'admin'>('employee');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [invitedEmail, setInvitedEmail] = useState<string | null>(null);

  const fetchUsers = useCallback(async () => {
    if (!enterpriseId) return;
    setIsLoading(true);
    setFetchError(null);
    try {
      const data = await usersApi.listByOrg(enterpriseId);
      setUsers(data);
    } catch (err) {
      setFetchError(
        err instanceof Error
          ? err.message
          : 'The team list could not be loaded.'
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
    setInvitedEmail(null);
    try {
      await usersApi.create({
        email: email.trim(),
        role,
        enterprise_id: enterpriseId,
      });
      setInvitedEmail(email.trim());
      setEmail('');
      setRole('employee');
      await fetchUsers();
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : 'That invitation was not sent.';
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
    if (!window.confirm(`Remove ${userEmail} from the team?`)) return;
    setDeletingId(userId);
    try {
      await usersApi.delete(userId);
      setUsers((prev) => prev.filter((u) => u.id !== userId));
    } catch (err) {
      setFetchError(
        err instanceof Error ? err.message : 'That person could not be removed.'
      );
    } finally {
      setDeletingId(null);
    }
  };

  const staff = useMemo(
    () => users.filter((u) => STAFF_ROLES.includes(u.role)),
    [users]
  );

  const statusCounts = useMemo(
    () => ({
      all: staff.length,
      active: staff.filter((u) => u.status === 'active').length,
      pending: staff.filter((u) => u.status === 'pending').length,
    }),
    [staff]
  );

  const visibleUsers = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return staff
      .filter((u) => statusFilter === 'all' || u.status === statusFilter)
      .filter((u) => query === '' || u.email.toLowerCase().includes(query));
  }, [staff, statusFilter, searchQuery]);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="shrink-0 border-b border-[var(--border)] px-6 pt-6 pb-4.5 md:px-7">
        <h1 className="text-[21px] font-semibold tracking-[-0.015em]">Team</h1>
        <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
          Who can read conversations and reply to customers.
        </p>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 pt-6 pb-10 md:px-7">
        <div className="grid max-w-[1080px] gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(320px,380px)]">
          <Card>
            <CardHeader
              title={`${statusCounts.all} ${statusCounts.all === 1 ? 'person' : 'people'}`}
              actions={
                <Input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by email"
                  className="w-[210px]"
                />
              }
            />

            <div className="flex gap-1.5 border-b border-[var(--border-soft)] px-5 py-3">
              {STATUS_FILTERS.map((filter) => (
                <button
                  key={filter.key}
                  type="button"
                  onClick={() => setStatusFilter(filter.key)}
                  className={cn(
                    'flex cursor-pointer items-center gap-1.5 rounded-full px-3 py-1.5 text-[12px] font-semibold transition-colors',
                    statusFilter === filter.key
                      ? 'bg-[var(--fg)] text-[var(--fg-inverse)]'
                      : 'bg-[var(--grey)] text-[var(--grey-deep)] hover:bg-[#E9E5DD]'
                  )}
                >
                  {filter.label}
                  <span className="font-mono text-[10.5px] font-medium opacity-70">
                    {statusCounts[filter.key]}
                  </span>
                </button>
              ))}
            </div>

            {isLoading ? (
              <div className="flex h-32 items-center justify-center">
                <Spinner className="text-[var(--fg-faint)]" />
              </div>
            ) : fetchError ? (
              <p className="p-5 text-[13px] text-[var(--clay-deep)]">
                {fetchError}
              </p>
            ) : visibleUsers.length === 0 ? (
              <p className="p-6 text-center text-[13px] text-[var(--fg-subtle)]">
                {searchQuery.trim()
                  ? 'Nobody matches your search.'
                  : 'Nobody here yet.'}
              </p>
            ) : (
              visibleUsers.map((member) => {
                const isCurrentUser = member.id === user?.id;
                return (
                  <div
                    key={member.id}
                    className="flex items-center gap-3.5 border-b border-[var(--border-soft)] px-5 py-3.5 transition-colors last:border-b-0 hover:bg-[var(--bg-sunken)]"
                  >
                    <Avatar
                      tone="muted"
                      initials={member.email.charAt(0)}
                      size="md"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13.5px] font-semibold">
                        {member.email.split('@')[0]}
                        {isCurrentUser && (
                          <span className="ml-1.5 text-[var(--fg-faint)]">
                            (you)
                          </span>
                        )}
                      </p>
                      <p className="mt-0.5 truncate font-mono text-[11px] text-[var(--fg-faint)]">
                        {member.email}
                      </p>
                    </div>
                    <Badge
                      variant={member.status === 'active' ? 'sage' : 'amber'}
                    >
                      {member.status === 'active' ? 'Active' : 'Pending'}
                    </Badge>
                    <Badge
                      variant={member.role === 'owner' ? 'indigo' : 'neutral'}
                    >
                      {ROLE_LABEL[member.role] ?? member.role}
                    </Badge>
                    {!isCurrentUser && member.role !== 'owner' ? (
                      deletingId === member.id ? (
                        <Spinner size="sm" className="text-[var(--fg-faint)]" />
                      ) : (
                        <button
                          type="button"
                          aria-label="Remove from team"
                          title="Remove from team"
                          onClick={() =>
                            void handleDelete(member.id, member.email)
                          }
                          className="grid h-[30px] w-[30px] shrink-0 cursor-pointer place-items-center rounded-[9px] text-[var(--fg-faint)] transition-colors hover:bg-[var(--clay)] hover:text-[var(--clay-deep)]"
                        >
                          <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.8"
                            className="h-[15px] w-[15px]"
                          >
                            <polyline points="3 6 5 6 21 6" />
                            <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                            <path d="M10 11v6" />
                            <path d="M14 11v6" />
                          </svg>
                        </button>
                      )
                    ) : (
                      <span className="w-[30px] shrink-0" />
                    )}
                  </div>
                );
              })
            )}
          </Card>

          <Card className="self-start">
            <CardHeader
              title="Invite someone"
              subtitle="They get an email with a link to join."
            />
            <form onSubmit={handleSubmit} className="flex flex-col gap-4 p-5">
              <div>
                <label htmlFor="invite-email" className={labelClass}>
                  Email address
                </label>
                <Input
                  id="invite-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  required
                />
              </div>

              <div>
                <span className={labelClass}>What can they do?</span>
                <div className="flex flex-col gap-2">
                  {ROLE_CHOICES.map((choice) => (
                    <label
                      key={choice.value}
                      className={cn(
                        'flex cursor-pointer items-start gap-2.5 rounded-xl border px-3.5 py-3 transition-colors',
                        role === choice.value
                          ? 'border-[var(--indigo)] bg-[var(--indigo-tint)]'
                          : 'border-[var(--border-strong)] hover:bg-[var(--bg-sunken)]'
                      )}
                    >
                      <input
                        type="radio"
                        name="invite-role"
                        checked={role === choice.value}
                        onChange={() => setRole(choice.value)}
                        className="mt-0.5 accent-[var(--indigo)]"
                      />
                      <span>
                        <span className="block text-[13px] font-semibold">
                          {choice.title}
                        </span>
                        <span className="mt-0.5 block text-[12px] leading-[1.5] text-[var(--fg-muted)]">
                          {choice.body}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              </div>

              <Button
                type="submit"
                isLoading={isSubmitting}
                disabled={isSubmitting || !email.trim()}
                size="lg"
              >
                {isSubmitting ? 'Sending…' : 'Send invitation'}
              </Button>

              {formError && (
                <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
                  {formError}
                </p>
              )}

              {invitedEmail && (
                <div className="flex gap-2.5 rounded-xl bg-[var(--sage)] px-3.5 py-3">
                  <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-[var(--sage-dot)] text-[10px] font-bold text-white">
                    ✓
                  </span>
                  <p className="text-[12.5px] leading-[1.5] text-[#41573D]">
                    Invitation sent to {invitedEmail}. It stays pending until
                    they accept.
                  </p>
                </div>
              )}
            </form>
          </Card>
        </div>
      </div>
    </div>
  );
}
