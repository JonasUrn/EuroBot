'use client';

import { useState, useEffect } from 'react';
import { cn } from '@/lib/cn';
import { Button } from '@/components/ui';
import { BrandMark } from './BrandMark';

export function Navbar() {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    function onScroll() {
      setScrolled(window.scrollY > 24);
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  function scrollToWaitlist() {
    document.getElementById('waitlist')?.scrollIntoView({ behavior: 'smooth' });
  }

  return (
    <nav
      className={cn(
        'fixed top-0 right-0 left-0 z-50 border-b transition-colors duration-200',
        scrolled
          ? 'border-[var(--border)] bg-[var(--bg)]/90 backdrop-blur-md'
          : 'border-transparent bg-transparent'
      )}
    >
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        <BrandMark />
        <div className="flex items-center gap-1 sm:gap-2">
          <a
            href="#data"
            className="hidden rounded-xl px-3 py-1.5 text-[13px] font-medium text-[var(--fg-muted)] hover:text-[var(--fg)] sm:inline-flex"
          >
            Your data
          </a>
          <Button size="sm" onClick={scrollToWaitlist}>
            Join the waitlist
          </Button>
        </div>
      </div>
    </nav>
  );
}
