import { motion } from 'framer-motion';
import { GlassCard } from '../components/ui/GlassCard';

const steps = [
  {
    number: '01',
    title: 'Connect Your Data',
    description: 'Integrate your existing databases, APIs, and cloud infrastructure via our secure, high-throughput ingestion pipelines.'
  },
  {
    number: '02',
    title: 'Contextual Analysis',
    description: 'Defectra\'s generative engines map your architecture, establishing behavioral baselines and identifying invisible correlations.'
  },
  {
    number: '03',
    title: 'Autonomous Execution',
    description: 'Set your governance policies and let the AI automatically remediate issues, optimize performance, and scale resources.'
  }
];

export function HowItWorks() {
  return (
    <section className="py-32 relative z-10" id="how-it-works">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-20">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Intelligence in Motion
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            A frictionless deployment path designed for enterprise agility.
          </p>
        </div>

        <div className="relative max-w-5xl mx-auto">
          {/* Animated connector line for desktop */}
          <div className="hidden md:block absolute top-1/2 left-0 w-full h-1 bg-gradient-to-r from-purple-500/20 via-cyan-500/50 to-pink-500/20 -translate-y-1/2 rounded-full" />
          
          <div className="grid grid-cols-1 md:grid-cols-3 gap-12 md:gap-8">
            {steps.map((step, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, margin: "-50px" }}
                transition={{ duration: 0.6, delay: index * 0.2 }}
                className="relative z-10"
              >
                <GlassCard glowColor="purple" hoverEffect className="text-center h-full pt-12">
                  <div className="absolute -top-6 left-1/2 -translate-x-1/2 w-12 h-12 rounded-full bg-black/60 backdrop-blur-md border border-purple-500/50 flex items-center justify-center font-bold text-xl text-purple-400 shadow-glow-purple z-20">
                    {step.number}
                  </div>
                  <h3 className="text-xl font-bold text-white mb-3 mt-4">
                    {step.title}
                  </h3>
                  <p className="text-white/70 leading-relaxed font-light">
                    {step.description}
                  </p>
                </GlassCard>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
