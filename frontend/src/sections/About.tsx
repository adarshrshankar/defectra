import { motion } from 'framer-motion';
import { GlassCard } from '../components/ui/GlassCard';

export function About() {
  return (
    <section className="py-24 relative z-10" id="about">
      <div className="container mx-auto px-6 md:px-12">
        <motion.div
           initial={{ opacity: 0, y: 50 }}
           whileInView={{ opacity: 1, y: 0 }}
           viewport={{ once: true, margin: "-100px" }}
           transition={{ duration: 0.8 }}
           className="max-w-4xl mx-auto"
        >
          <GlassCard glowColor="purple" hoverEffect className="text-center p-8 md:p-12 relative overflow-hidden">
            {/* Background aesthetic blur */}
            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-64 h-64 bg-purple-600/20 rounded-full blur-[80px] pointer-events-none" />
            
            <h2 className="text-3xl md:text-5xl font-bold mb-6 text-white tracking-tight">
              Beyond Human Speed
            </h2>
            <div className="space-y-6 text-lg md:text-xl text-white/70 leading-relaxed max-w-3xl mx-auto">
              <p>
                <strong className="text-white">The Problem:</strong> Traditional data infrastructure is slow, siloed, and purely reactive. By the time an anomaly is detected, the damage is already done. Teams spend days diagnosing issues instead of innovating.
              </p>
              <p>
                <strong className="text-white font-semibold">The Solution:</strong> Defectra AI bridges the gap between raw data and strategic execution. By ingesting billions of data points in real time, our generative engine maps complex system flows, identifying critical anomalies before they escalate. Stop reacting to the past. Start anticipating the future.
              </p>
            </div>
          </GlassCard>
        </motion.div>
      </div>
    </section>
  );
}
