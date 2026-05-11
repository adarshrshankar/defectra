import { useState, useEffect, type MouseEvent } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Menu, X, ChevronRight } from 'lucide-react';
import { cn } from '@/lib/utils';

const navLinks = [
  { name: 'Home', href: '#home' },
  { name: 'About', href: '#about' },
  { name: 'Features', href: '#features' },
  { name: 'Architecture', href: '#architecture' },
  { name: 'Workflow', href: '#workflow' },
  { name: 'Results', href: '#results' },
  { name: 'Team', href: '#team' },
];

interface NavbarProps {
  demoUrl: string;
  onTryDemo: () => void;
}

export function Navbar({ demoUrl, onTryDemo }: NavbarProps) {
  const [isScrolled, setIsScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(window.scrollY > 20);
    };
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  const handleTryDemo = (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    onTryDemo();
    setMobileMenuOpen(false);
  };

  return (
    <motion.header
      initial={{ y: -100, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.8, type: 'spring', stiffness: 100, damping: 20 }}
      className="fixed top-0 left-0 right-0 z-50 flex justify-center w-full px-4 pt-6 pointer-events-none"
    >
      <div 
        className={cn(
          'pointer-events-auto flex items-center justify-between w-full max-w-6xl transition-all duration-500 rounded-2xl md:rounded-full px-4 md:px-6 py-3',
          isScrolled 
            ? 'bg-black/60 backdrop-blur-xl border border-white/10 shadow-[0_8px_32px_rgba(0,0,0,0.5)]' 
            : 'bg-transparent border border-transparent'
        )}
      >
        {/* Logo */}
        <a href="#" className="flex items-center gap-3 group relative z-10 shrink-0">
          <div className="relative flex items-center justify-center w-9 h-9 sm:w-10 sm:h-10 rounded-xl bg-gradient-to-br from-white/10 to-transparent border border-white/10 overflow-hidden shadow-[0_0_15px_rgba(255,255,255,0.05)] group-hover:shadow-[0_0_20px_rgba(168,85,247,0.4)] group-hover:border-purple-500/50 transition-all duration-500">
            {/* Consistent SVG Logo from Footer */}
            <svg 
              viewBox="0 0 100 100" 
              className="w-5 h-5 sm:w-6 sm:h-6 group-hover:scale-110 transition-transform duration-500"
              fill="none" 
              xmlns="http://www.w3.org/2000/svg"
            >
              <path 
                d="M 20 20 L 50 20 C 75 20 85 40 85 50 C 85 60 75 80 50 80 L 20 80 Z" 
                stroke="url(#navPurpleGlow)" 
                strokeWidth="10" 
                strokeLinecap="round" 
                strokeLinejoin="round" 
              />
              <path 
                d="M 20 20 L 20 80" 
                stroke="url(#navCyanGlow)" 
                strokeWidth="10" 
                strokeLinecap="round" 
              />
              <defs>
                <linearGradient id="navPurpleGlow" x1="20" y1="20" x2="85" y2="80" gradientUnits="userSpaceOnUse">
                  <stop stopColor="#c084fc" />
                  <stop offset="1" stopColor="#38bdf8" />
                </linearGradient>
                <linearGradient id="navCyanGlow" x1="20" y1="20" x2="20" y2="80" gradientUnits="userSpaceOnUse">
                  <stop stopColor="#38bdf8" />
                  <stop offset="1" stopColor="#c084fc" />
                </linearGradient>
              </defs>
            </svg>
          </div>
          <span className="text-xl font-bold tracking-wide text-transparent bg-clip-text bg-gradient-to-r from-white to-gray-400 group-hover:from-purple-400 group-hover:to-cyan-400 transition-all duration-500">
            DEFECTRA
          </span>
        </a>

        {/* Desktop Nav Links (Interactive Magnetic Pill) */}
        <nav className="hidden md:flex items-center gap-1 relative pl-4 pr-4">
          {navLinks.map((link, i) => (
            <a 
              key={link.name} 
              href={link.href}
              onMouseEnter={() => setHoveredIndex(i)}
              onMouseLeave={() => setHoveredIndex(null)}
              className="relative px-4 py-2 text-sm font-medium text-white/70 hover:text-white transition-colors rounded-full"
            >
              {hoveredIndex === i && (
                <motion.div
                  layoutId="nav-hover"
                  className="absolute inset-0 bg-white/10 rounded-full"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ type: "spring", stiffness: 400, damping: 30 }}
                />
              )}
              <span className="relative z-10">{link.name}</span>
            </a>
          ))}
        </nav>

        {/* Desktop CTAs */}
        <div className="hidden md:flex items-center shrink-0">
          <a
            href="#demo"
            onClick={handleTryDemo}
            className="relative group overflow-hidden rounded-full bg-white/10 border border-white/20 px-6 py-2.5 text-sm font-medium text-white hover:bg-white/20 transition-all duration-300"
          >
            <span className="absolute inset-0 w-full h-full bg-gradient-to-r from-purple-500/50 to-cyan-500/50 opacity-0 group-hover:opacity-100 transition-opacity duration-500 blur-md" />
            <span className="relative z-10 flex items-center gap-1">
              Try Now
              <ChevronRight className="w-4 h-4 text-cyan-300 group-hover:translate-x-1 transition-transform" />
            </span>
          </a>
        </div>

        {/* Mobile Toggle */}
        <button 
          className="md:hidden text-white p-2 focus:outline-none relative z-10"
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
        >
          {mobileMenuOpen ? <X /> : <Menu />}
        </button>
      </div>

      {/* Mobile Nav Menu */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: -20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: -20 }}
            transition={{ duration: 0.2 }}
            className="absolute top-24 left-4 right-4 md:hidden bg-black/90 backdrop-blur-2xl border border-white/10 rounded-2xl p-6 shadow-2xl pointer-events-auto"
          >
            <div className="flex flex-col gap-4">
              {navLinks.map((link) => (
                <a 
                  key={link.name} 
                  href={link.href}
                  className="text-lg font-medium text-white/80 hover:text-white py-3 border-b border-white/5 flex justify-between items-center"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  {link.name}
                  <ChevronRight className="w-5 h-5 text-white/30" />
                </a>
              ))}
              
              <div className="flex flex-col gap-3 mt-4">
                <a
                  href="#demo"
                  onClick={handleTryDemo}
                  className="w-full block text-center py-3 text-white font-medium bg-gradient-to-r from-purple-500 to-cyan-500 rounded-xl hover:opacity-90 transition-opacity shadow-[0_0_20px_rgba(168,85,247,0.4)]"
                >
                  Try Now
                </a>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.header>
  );
}
