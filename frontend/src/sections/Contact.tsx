import { motion } from 'framer-motion';
import { Mail, ExternalLink, GraduationCap, Building2 } from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';

export function Contact() {
  return (
    <section className="py-24 relative z-10" id="contact">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Get in Touch
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            Interested in the research or want to view the source code? Contact us below.
          </p>
        </div>

        <div className="flex flex-col gap-12 max-w-2xl mx-auto">
          
          {/* Institutional Details */}
          <motion.div
            initial={{ opacity: 0, x: -50 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="flex flex-col gap-6"
          >
            <GlassCard glowColor="cyan" className="flex items-start gap-4 p-6">
              <div className="p-3 rounded-full bg-cyan-500/20 text-cyan-400">
                <GraduationCap className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white mb-1">Institution</h3>
                <p className="text-white/70 leading-relaxed">Federal Institute of Science and Technology (FISAT)</p>
              </div>
            </GlassCard>

            <GlassCard glowColor="purple" className="flex items-start gap-4 p-6">
              <div className="p-3 rounded-full bg-purple-500/20 text-purple-400">
                <Building2 className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white mb-1">Department</h3>
                <p className="text-white/70 leading-relaxed">Computer Science & Design</p>
              </div>
            </GlassCard>

            <GlassCard glowColor="pink" className="flex items-start gap-4 p-6">
              <div className="p-3 rounded-full bg-pink-500/20 text-pink-400">
                <Mail className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white mb-1">Email</h3>
                <p className="text-white/70 leading-relaxed">msdp.project@gmail.com</p>
              </div>
            </GlassCard>
            
            {/* Social Links placeholder */}
            <div className="flex gap-4 mt-4">
              <a href="#" className="flex-1 py-3 px-4 rounded-xl glass border-white/10 hover:bg-white/5 transition-colors text-center text-white/70 hover:text-white flex items-center justify-center gap-2">
                <svg className="w-5 h-5 fill-current" viewBox="0 0 24 24"><path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z"/></svg>
                GitHub Repo
              </a>
              <a href="#" className="flex-1 py-3 px-4 rounded-xl glass border-white/10 hover:bg-white/5 transition-colors text-center text-white/70 hover:text-white flex items-center justify-center gap-2">
                <ExternalLink className="w-5 h-5" />
                Read Paper
              </a>
            </div>
          </motion.div>


        </div>
      </div>
    </section>
  );
}
