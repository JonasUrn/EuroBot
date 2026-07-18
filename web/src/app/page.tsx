'use client';

import { Suspense } from 'react';
import { LoginForm } from '@/components/auth';

export default function Home() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
