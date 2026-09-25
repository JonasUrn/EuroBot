import type { Metadata } from 'next';
import { Plus_Jakarta_Sans, IBM_Plex_Mono } from 'next/font/google';
import './globals.css';

const jakarta = Plus_Jakarta_Sans({
  variable: '--font-jakarta',
  subsets: ['latin', 'latin-ext'],
  weight: ['400', '500', '600', '700'],
});

const plexMono = IBM_Plex_Mono({
  variable: '--font-plex-mono',
  subsets: ['latin'],
  weight: ['400', '500'],
});

const DESCRIPTION =
  'EuroBot answers customer questions from your own documents and passes the rest to your team. Hosted in Germany. Join the waitlist.';

export const metadata: Metadata = {
  metadataBase: new URL('https://flowabot.com'),
  title: 'EuroBot — AI customer support for small teams',
  description: DESCRIPTION,
  alternates: {
    canonical: 'https://flowabot.com',
  },
  icons: {
    icon: [
      { url: '/favicon-32x32.png', sizes: '32x32', type: 'image/png' },
      { url: '/favicon-16x16.png', sizes: '16x16', type: 'image/png' },
      {
        url: '/android-chrome-192x192.png',
        sizes: '192x192',
        type: 'image/png',
      },
      {
        url: '/android-chrome-512x512.png',
        sizes: '512x512',
        type: 'image/png',
      },
    ],
    apple: '/apple-touch-icon.png',
  },
  openGraph: {
    title: 'EuroBot — AI customer support for small teams',
    description: DESCRIPTION,
    type: 'website',
    url: 'https://flowabot.com',
    siteName: 'EuroBot',
    locale: 'en_US',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'EuroBot — AI customer support for small teams',
    description: DESCRIPTION,
  },
};

const jsonLd = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'Organization',
      '@id': 'https://flowabot.com/#organization',
      name: 'EuroBot',
      url: 'https://flowabot.com',
      logo: {
        '@type': 'ImageObject',
        url: 'https://flowabot.com/android-chrome-512x512.png',
      },
    },
    {
      '@type': 'WebSite',
      '@id': 'https://flowabot.com/#website',
      url: 'https://flowabot.com',
      name: 'EuroBot',
      publisher: { '@id': 'https://flowabot.com/#organization' },
    },
    {
      '@type': 'SoftwareApplication',
      name: 'EuroBot',
      applicationCategory: 'BusinessApplication',
      description:
        'AI customer support that answers from your knowledge base and hands the rest to your team.',
      operatingSystem: 'Web',
      url: 'https://flowabot.com',
      offers: {
        '@type': 'Offer',
        availability: 'https://schema.org/PreOrder',
        price: '0',
        priceCurrency: 'USD',
        description: 'Join the waitlist for early access.',
      },
      publisher: { '@id': 'https://flowabot.com/#organization' },
    },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
      </head>
      <body className={`${jakarta.variable} ${plexMono.variable} antialiased`}>
        {children}
      </body>
    </html>
  );
}
