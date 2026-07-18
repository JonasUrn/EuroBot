export function useRouter() {
  return {
    push: (_path: string) => {},
    replace: (_path: string) => {},
    back: () => {},
    forward: () => {},
    refresh: () => {},
    prefetch: (_path: string) => Promise.resolve(),
  };
}

export function usePathname() {
  return '';
}

export function useSearchParams() {
  return new URLSearchParams();
}

export function redirect(_path: string): never {
  throw new Error('redirect called in widget context');
}
