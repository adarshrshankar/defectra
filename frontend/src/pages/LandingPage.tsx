import { Navbar } from '@/components/Navbar';
import { Footer } from '@/components/Footer';
import { VideoBackground } from '@/components/ui/VideoBackground';
import { About } from '@/sections/About';
import { Architecture } from '@/sections/Architecture';
import { Contact } from '@/sections/Contact';
import { Features } from '@/sections/Features';
import { Hero } from '@/sections/Hero';
import { Results } from '@/sections/Results';
import { Team } from '@/sections/Team';
import { Workflow } from '@/sections/Workflow';

interface LandingPageProps {
  demoUrl: string;
  onOpenDemo: () => void;
}

export function LandingPage({ demoUrl, onOpenDemo }: LandingPageProps) {
  return (
    <main className="min-h-screen bg-transparent text-foreground selection:bg-purple-500/30">
      <VideoBackground />
      <Navbar demoUrl={demoUrl} onTryDemo={onOpenDemo} />

      <div className="relative z-10 flex w-full flex-col">
        <Hero onOpenDemo={onOpenDemo} />
        <About />
        <Features />
        <Architecture />
        <Workflow />
        <Results />
        <Team />
        <Contact />
      </div>

      <Footer />
    </main>
  );
}
