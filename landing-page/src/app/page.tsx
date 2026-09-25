import { Navbar } from '@/components/landing/Navbar';
import { Hero } from '@/components/landing/Hero';
import { Features } from '@/components/landing/Features';
import { HowItWorks } from '@/components/landing/HowItWorks';
import { DataPractices } from '@/components/landing/DataPractices';
import { WaitlistCTA } from '@/components/landing/WaitlistCTA';
import { Footer } from '@/components/landing/Footer';

export default function LandingPage() {
  return (
    <>
      <Navbar />
      <main>
        <Hero />
        <Features />
        <HowItWorks />
        <DataPractices />
        <WaitlistCTA />
      </main>
      <Footer />
    </>
  );
}
