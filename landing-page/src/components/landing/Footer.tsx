import { BrandMark } from './BrandMark';

const links = [
  { label: 'Features', href: '#features' },
  { label: 'How it works', href: '#how-it-works' },
  { label: 'Your data', href: '#data' },
  { label: 'Join the waitlist', href: '#waitlist' },
];

export function Footer() {
  return (
    <footer className="border-t border-[var(--border)] px-4 pt-12 pb-8 sm:px-6">
      <div className="mx-auto flex max-w-6xl flex-col justify-between gap-8 md:flex-row md:items-start">
        <div className="max-w-xs">
          <BrandMark />
          <p className="mt-3 text-[13px] leading-[1.6] text-[var(--fg-muted)]">
            AI customer support for small teams, hosted in Germany.
          </p>
        </div>
        <ul className="flex flex-wrap gap-x-6 gap-y-2">
          {links.map((link) => (
            <li key={link.href}>
              <a
                href={link.href}
                className="text-[13px] text-[var(--fg-muted)] hover:text-[var(--fg)]"
              >
                {link.label}
              </a>
            </li>
          ))}
        </ul>
      </div>
      <p className="mx-auto mt-10 max-w-6xl text-[12px] text-[var(--fg-faint)]">
        &copy; {new Date().getFullYear()} EuroBot
      </p>
    </footer>
  );
}
