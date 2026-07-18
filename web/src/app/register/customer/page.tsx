'use client';

import { useSearchParams } from 'next/navigation';
import { Suspense } from 'react';
import { CustomerRegisterForm } from '@/components/auth';

function CustomerRegisterContent() {
  const searchParams = useSearchParams();
  const orgId = searchParams.get('org_id') ?? undefined;

  return <CustomerRegisterForm orgId={orgId} />;
}

export default function CustomerRegisterPage() {
  return (
    <Suspense>
      <CustomerRegisterContent />
    </Suspense>
  );
}
