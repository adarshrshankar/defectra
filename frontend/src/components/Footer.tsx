import { Github, Twitter, Linkedin } from 'lucide-react';

export function Footer() {
  return (
    <footer className="border-t border-purple-500/20 bg-black/60 backdrop-blur-3xl pt-16 pb-8 relative z-10 w-full mt-24">
      <div className="container mx-auto px-6 md:px-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-12 mb-12">
          
          <div className="col-span-1 md:col-span-2">
            <div className="flex items-center gap-2 mb-6">
              <svg 
                viewBox="0 0 100 100" 
                className="w-8 h-8 drop-shadow-[0_0_15px_rgba(168,85,247,0.5)]"
                fill="none" 
                xmlns="http://www.w3.org/2000/svg"
              >
                <path 
                  d="M 20 20 L 50 20 C 75 20 85 40 85 50 C 85 60 75 80 50 80 L 20 80 Z" 
                  stroke="url(#purpleGlow)" 
                  strokeWidth="8" 
                  strokeLinecap="round" 
                  strokeLinejoin="round" 
                />
                <path 
                  d="M 20 20 L 20 80" 
                  stroke="url(#cyanGlow)" 
                  strokeWidth="8" 
                  strokeLinecap="round" 
                />
                <defs>
                  <linearGradient id="purpleGlow" x1="20" y1="20" x2="85" y2="80" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#c084fc" />
                    <stop offset="1" stopColor="#38bdf8" />
                  </linearGradient>
                  <linearGradient id="cyanGlow" x1="20" y1="20" x2="20" y2="80" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#38bdf8" />
                    <stop offset="1" stopColor="#c084fc" />
                  </linearGradient>
                </defs>
              </svg>
              <span className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-purple-400 via-cyan-400 to-pink-400">
                DEFECTRA
              </span>
            </div>
            <p className="text-white/60 font-light max-w-sm mb-6">
              Empowering enterprise infrastructure with autonomous, AI-driven observability and remediation globally.
            </p>
            <div className="flex space-x-4">
              <a href="#" className="w-10 h-10 rounded-full bg-white/5 border border-white/10 flex items-center justify-center text-white/70 hover:text-white hover:bg-purple-500/20 hover:border-purple-500/50 transition-all">
                <Github className="w-5 h-5" />
              </a>
              <a href="#" className="w-10 h-10 rounded-full bg-white/5 border border-white/10 flex items-center justify-center text-white/70 hover:text-white hover:bg-cyan-500/20 hover:border-cyan-500/50 transition-all">
                <Twitter className="w-5 h-5" />
              </a>
              <a href="#" className="w-10 h-10 rounded-full bg-white/5 border border-white/10 flex items-center justify-center text-white/70 hover:text-white hover:bg-pink-500/20 hover:border-pink-500/50 transition-all">
                <Linkedin className="w-5 h-5" />
              </a>
            </div>
          </div>

          <div>
            <h4 className="text-white font-semibold mb-6">Product</h4>
            <ul className="space-y-3 font-light text-white/60">
              <li><a href="#features" className="hover:text-cyan-400 transition-colors">Features</a></li>
              <li><a href="#how-it-works" className="hover:text-cyan-400 transition-colors">Integration</a></li>
              <li><a href="#" className="hover:text-cyan-400 transition-colors">Pricing</a></li>
              <li><a href="#" className="hover:text-cyan-400 transition-colors">Changelog</a></li>
              <li><a href="#" className="hover:text-cyan-400 transition-colors">Documentation</a></li>
            </ul>
          </div>

          <div>
            <h4 className="text-white font-semibold mb-6">Company</h4>
            <ul className="space-y-3 font-light text-white/60">
              <li><a href="#about" className="hover:text-purple-400 transition-colors">About Us</a></li>
              <li><a href="#details" className="hover:text-purple-400 transition-colors">Engineering</a></li>
              <li><a href="#" className="hover:text-purple-400 transition-colors">Careers</a></li>
              <li><a href="#" className="hover:text-purple-400 transition-colors">Privacy Policy</a></li>
              <li><a href="#" className="hover:text-purple-400 transition-colors">Terms of Service</a></li>
            </ul>
          </div>

        </div>

        <div className="pt-8 border-t border-white/5 flex flex-col md:flex-row items-center justify-between">
          <p className="text-white/40 font-light text-sm mb-4 md:mb-0">
            &copy; {new Date().getFullYear()} Defectra Labs Inc. All rights reserved.
          </p>
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-green-400 animate-pulse shadow-[0_0_10px_rgba(74,222,128,0.8)]"></span>
            <span className="text-white/60 font-light text-sm">All systems operational</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
