import type { Metadata } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';
import './globals.css';

const geistSans = Geist({
  variable: '--font-geist-sans',
  subsets: ['latin'],
});

const geistMono = Geist_Mono({
  variable: '--font-geist-mono',
  subsets: ['latin'],
});

export const metadata: Metadata = {
  metadataBase: new URL('https://flowabot.com'),
  title: 'Flowabot — AI-Powered Customer Support',
  description:
    'Flowabot automates customer support with AI that learns from your knowledge base and seamlessly hands off to human agents when needed. Join the waitlist.',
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
    title: 'Flowabot — AI-Powered Customer Support',
    description:
      'Automate support with AI that learns. Seamless human handoff. Join the waitlist.',
    type: 'website',
    url: 'https://flowabot.com',
    siteName: 'Flowabot',
    locale: 'en_US',
    images: [
      {
        url: '/og-image.png',
        width: 1200,
        height: 630,
        alt: 'Flowabot — AI-Powered Customer Support',
      },
    ],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Flowabot — AI-Powered Customer Support',
    description:
      'Automate support with AI that learns. Seamless human handoff. Join the waitlist.',
    images: ['/og-image.png'],
  },
};

const jsonLd = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'Organization',
      '@id': 'https://flowabot.com/#organization',
      name: 'Flowabot',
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
      name: 'Flowabot',
      publisher: { '@id': 'https://flowabot.com/#organization' },
    },
    {
      '@type': 'SoftwareApplication',
      name: 'Flowabot',
      applicationCategory: 'BusinessApplication',
      description:
        'AI-powered customer support that automates answers from your knowledge base with seamless human handoff and continuous learning.',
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
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
