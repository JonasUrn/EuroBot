'use client';

import { useState, useEffect } from 'react';
import Image from 'next/image';
import { cn } from '@/lib/cn';
import { Button } from '@/components/ui';

export function Navbar() {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    function onScroll() {
      setScrolled(window.scrollY > 80);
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
        'fixed top-0 right-0 left-0 z-50 transition-all duration-300',
        scrolled
          ? 'border-b border-border bg-[#0f172a]/95 backdrop-blur-md'
          : 'bg-transparent'
      )}
    >
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
        <div className="flex items-center gap-3">
          <Image
            src="/android-chrome-192x192.png"
            alt="Flowabot"
            width={35}
            height={35}
            className="h-[35px] w-[35px]"
          />
          <span className="text-xl font-semibold text-foreground">
            Flowabot
          </span>
        </div>
        <Button size="sm" onClick={scrollToWaitlist}>
          Join Waitlist
        </Button>
      </div>
    </nav>
  );
}
