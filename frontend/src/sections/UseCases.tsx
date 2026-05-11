import { motion } from 'framer-motion';
import { GlassCard } from '../components/ui/GlassCard';

const useCases = [
  {
    title: 'Financial Trading Platforms',
    description: 'Ensure microsecond-level accuracy and eliminate downtime in high-frequency trading networks via predictive capacity scaling.',
    metric: '99.999% Uptime',
    color: 'purple' as const,
  },
  {
    title: 'E-Commerce Infrastructure',
    description: 'Automatically adjust resources during traffic spikes and patch checkout flow vulnerabilities before they affect revenue.',
    metric: '40% Cost Reduction',
    color: 'cyan' as const,
  },
  {
    title: 'Healthcare Data Systems',
    description: 'Secure sensitive patient data with real-time anomaly detection and zero-trust autonomous remediation policies.',
    metric: 'Zero Breaches',
    color: 'pink' as const,
  }
];

export function UseCases() {
  return (
    <section className="py-24 relative z-10" id="use-cases">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Industry Solutions
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            Defectra powers mission-critical infrastructure across the most demanding global sectors.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {useCases.map((useCase, index) => (
            <motion.div
              key={index}
              initial={{ opacity: 0, scale: 0.95, y: 30 }}
              whileInView={{ opacity: 1, scale: 1, y: 0 }}
              viewport={{ once: true, margin: "-50px" }}
              transition={{ duration: 0.5, delay: index * 0.15 }}
              className="h-full"
            >
              <GlassCard glowColor={useCase.color} hoverEffect className="h-full flex flex-col justify-between p-8">
                <div>
                  <h3 className="text-2xl font-bold text-white mb-4">{useCase.title}</h3>
                  <p className="text-white/70 font-light leading-relaxed mb-8">
                    {useCase.description}
                  </p>
                </div>
                <div>
                  <div className={`inline-block px-4 py-2 rounded-full bg-${useCase.color}-500/10 border border-${useCase.color}-500/30 text-${useCase.color}-300 font-semibold font-mono text-sm shadow-glow-${useCase.color}`}>
                    {useCase.metric}
                  </div>
                </div>
              </GlassCard>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
