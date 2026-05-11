import { motion } from 'framer-motion';
import type { Variants } from 'framer-motion';
import { Layers, Cpu, Zap, Network, GitBranch, CheckCircle } from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';

const features = [
  {
    icon: <Layers className="w-8 h-8 text-cyan-400" />,
    title: '9-Class Classification',
    description: 'Goes beyond binary detection to identify 9 distinct defect types including memory errors, syntax errors, and runtime failures.',
    color: 'cyan' as const
  },
  {
    icon: <Cpu className="w-8 h-8 text-purple-400" />,
    title: 'Hybrid AI Model',
    description: 'Combines the deep semantic understanding of CodeBERT with the rich structural representations of Graph Convolutional Networks.',
    color: 'purple' as const
  },
  {
    icon: <Zap className="w-8 h-8 text-pink-400" />,
    title: 'LoRA Optimization',
    description: 'Utilizes Parameter Efficient Fine-Tuning (PEFT) via LoRA to achieve state-of-the-art results with drastically reduced compute cost.',
    color: 'pink' as const
  },
  {
    icon: <Network className="w-8 h-8 text-cyan-400" />,
    title: 'Attention Fusion',
    description: 'Advanced Multi-head Attention mechanisms intelligently fuse semantic and structural features for optimal contextual weighting.',
    color: 'cyan' as const
  },
  {
    icon: <GitBranch className="w-8 h-8 text-purple-400" />,
    title: 'AST Structural Analytics',
    description: 'Parses raw code into Abstract Syntax Trees before GCN processing to natively understand control flow and token relationships.',
    color: 'purple' as const
  },
  {
    icon: <CheckCircle className="w-8 h-8 text-pink-400" />,
    title: 'High Accuracy & Efficiency',
    description: 'Trained on the massive Project CodeNet dataset, achieving ~98% accuracy while maintaining a lightweight operational footprint.',
    color: 'pink' as const
  }
];

const container: Variants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.1 }
  }
};

const item: Variants = {
  hidden: { opacity: 0, y: 20 },
  show: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 100 } }
};

export function Features() {
  return (
    <section className="py-24 relative z-10" id="features">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Core Technologies
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            Engineered using cutting-edge Natural Language Processing and Graph Neural Networks to provide unparalleled diagnostic accuracy.
          </p>
        </div>

        <motion.div
          variants={container}
          initial="hidden"
          whileInView="show"
          viewport={{ once: true, margin: "-50px" }}
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6"
        >
          {features.map((feature, index) => (
            <motion.div key={index} variants={item}>
              <GlassCard glowColor={feature.color} hoverEffect className="h-full flex flex-col items-start gap-4">
                <div className="p-3 rounded-xl bg-white/5 border border-white/10 backdrop-blur-sm">
                  {feature.icon}
                </div>
                <h3 className="text-xl font-bold text-white">
                  {feature.title}
                </h3>
                <p className="text-muted-foreground leading-relaxed flex-1">
                  {feature.description}
                </p>
              </GlassCard>
            </motion.div>
          ))}
        </motion.div>
      </div>
    </section>
  );
}
