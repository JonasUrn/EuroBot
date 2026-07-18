import Image from 'next/image';

const productLinks = [
  { label: 'Features', href: '#features' },
  { label: 'How It Works', href: '#how-it-works' },
  { label: 'Join Waitlist', href: '#waitlist' },
];

export function Footer() {
  return (
    <footer className="border-t border-border px-6 pt-16 pb-8">
      <div className="mx-auto max-w-7xl">
        <div className="mb-12 flex flex-col justify-between gap-10 md:flex-row">
          {/* Brand */}
          <div className="max-w-xs">
            <div className="mb-3 flex items-center gap-3">
              <Image
                src="/android-chrome-192x192.png"
                alt="Flowabot"
                width={36}
                height={36}
                className="h-9 w-9"
              />
              <span className="text-lg font-semibold text-foreground">
                Flowabot
              </span>
            </div>
            <p className="text-sm leading-relaxed text-foreground-muted">
              AI-powered customer support that learns from every interaction.
            </p>
          </div>

          {/* Link columns */}
          <div className="flex gap-16">
            <div>
              <h4 className="mb-3 text-sm font-semibold text-foreground">
                Product
              </h4>
              <ul className="space-y-2">
                {productLinks.map((link) => (
                  <li key={link.label}>
                    <a
                      href={link.href}
                      className="text-sm text-foreground-muted transition-colors hover:text-foreground"
                    >
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>

        {/* Copyright */}
        <div className="border-t border-border pt-6">
          <p className="text-center text-xs text-foreground-muted">
            &copy; {new Date().getFullYear()} Flowabot. All rights reserved.
          </p>
        </div>
      </div>
    </footer>
  );
}
