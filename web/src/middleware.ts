import { NextResponse, type NextRequest } from 'next/server';

const ADMIN_HOST = (
  process.env.NEXT_PUBLIC_ADMIN_HOST ?? 'admin.localhost'
).toLowerCase();

export function middleware(req: NextRequest) {
  const host = (req.headers.get('host') ?? '').split(':')[0].toLowerCase();
  const path = req.nextUrl.pathname;
  const isAdminHost = host === ADMIN_HOST;
  const isAdminPath = path === '/admin' || path.startsWith('/admin/');

  // On the admin host, redirect the bare root to the admin entry point so
  // users who type `admin.flowabot.com` land on the login flow instead of
  // a bare 404. The admin host has already been resolved at this point, so
  // this does not leak information to the customer surface.
  if (isAdminHost && path === '/') {
    const url = req.nextUrl.clone();
    url.pathname = '/admin';
    return NextResponse.redirect(url);
  }

  if (isAdminHost && !isAdminPath) {
    return new NextResponse(null, { status: 404 });
  }
  if (!isAdminHost && isAdminPath) {
    return new NextResponse(null, { status: 404 });
  }
  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico|.*\\..*).*)'],
};
