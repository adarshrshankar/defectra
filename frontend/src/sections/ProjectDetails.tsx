import { motion } from 'framer-motion';
import { Users, Server, Database } from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';

export function ProjectDetails() {
  return (
    <section className="py-24 relative z-10" id="details">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Built for the Future
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            Defectra is powered by a robust architecture and built by a world-class team of engineers.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5 }}
          >
            <GlassCard glowColor="cyan" hoverEffect className="text-center h-full">
              <div className="mx-auto w-16 h-16 rounded-full bg-cyan-500/20 flex items-center justify-center mb-6">
                <Users className="w-8 h-8 text-cyan-400" />
              </div>
              <h3 className="text-2xl font-bold text-white mb-2">Core Engineering</h3>
              <p className="text-cyan-300 font-medium mb-4">Defectra Labs</p>
              <ul className="text-white/70 font-light space-y-2">
                <li>Alex Nova - Chief Architect</li>
                <li>Sam Orion - Head of AI / ML</li>
                <li>Jordan Vega - Systems Engineer</li>
              </ul>
            </GlassCard>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5, delay: 0.2 }}
          >
            <GlassCard glowColor="purple" hoverEffect className="text-center h-full">
              <div className="mx-auto w-16 h-16 rounded-full bg-purple-500/20 flex items-center justify-center mb-6">
                <Server className="w-8 h-8 text-purple-400" />
              </div>
              <h3 className="text-2xl font-bold text-white mb-2">Tech Stack</h3>
              <p className="text-purple-300 font-medium mb-4">Modern & Scalable</p>
              <p className="text-white/70 font-light">
                Built on robust foundations leveraging Rust for high-performance data pipelines, PyTorch for neural networks, and React for seamless visualization.
              </p>
            </GlassCard>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5, delay: 0.4 }}
          >
            <GlassCard glowColor="pink" hoverEffect className="text-center h-full">
              <div className="mx-auto w-16 h-16 rounded-full bg-pink-500/20 flex items-center justify-center mb-6">
                <Database className="w-8 h-8 text-pink-400" />
              </div>
              <h3 className="text-2xl font-bold text-white mb-2">Infrastructure</h3>
              <p className="text-pink-300 font-medium mb-4">Global Network Partners</p>
              <p className="text-white/70 font-light">
                Backed by leading cloud providers to ensure 99.999% uptime and compliance with strict data sovereignty laws.
              </p>
            </GlassCard>
          </motion.div>

        </div>
      </div>
    </section>
  );
}
