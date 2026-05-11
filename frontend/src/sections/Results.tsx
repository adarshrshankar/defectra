import { motion } from 'framer-motion';
import { Target, TrendingUp, Cpu, Award } from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';

export function Results() {
  return (
    <section className="py-24 relative z-10" id="results">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Experimental Results
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            Performance metrics evaluating Defectra AI on the Project CodeNet dataset.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-16">
          <motion.div whileHover={{ y: -5 }}>
            <GlassCard glowColor="cyan" className="p-6 text-center">
              <Target className="w-10 h-10 text-cyan-400 mx-auto mb-4" />
              <div className="text-4xl font-black text-white mb-2">98.2%</div>
              <div className="text-sm font-medium text-white/50 uppercase tracking-wider">Overall Accuracy</div>
            </GlassCard>
          </motion.div>
          
          <motion.div whileHover={{ y: -5 }}>
            <GlassCard glowColor="purple" className="p-6 text-center">
              <TrendingUp className="w-10 h-10 text-purple-400 mx-auto mb-4" />
              <div className="text-4xl font-black text-white mb-2">0.97</div>
              <div className="text-sm font-medium text-white/50 uppercase tracking-wider">Average F1 Score</div>
            </GlassCard>
          </motion.div>

          <motion.div whileHover={{ y: -5 }}>
            <GlassCard glowColor="pink" className="p-6 text-center">
              <Award className="w-10 h-10 text-pink-400 mx-auto mb-4" />
              <div className="text-4xl font-black text-white mb-2">96.8%</div>
              <div className="text-sm font-medium text-white/50 uppercase tracking-wider">Precision Rate</div>
            </GlassCard>
          </motion.div>

          <motion.div whileHover={{ y: -5 }}>
            <GlassCard glowColor="cyan" className="p-6 text-center">
              <Cpu className="w-10 h-10 text-cyan-400 mx-auto mb-4" />
              <div className="text-4xl font-black text-white mb-2">40%</div>
              <div className="text-sm font-medium text-white/50 uppercase tracking-wider">Compute Reduction</div>
              <div className="text-xs text-white/40 mt-1">(via LoRA PEFT)</div>
            </GlassCard>
          </motion.div>
        </div>

        <motion.div 
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          className="max-w-4xl mx-auto bg-black/40 backdrop-blur-xl border border-white/10 rounded-2xl p-8 relative overflow-hidden"
        >
          <div className="absolute top-0 left-0 w-2 h-full bg-gradient-to-b from-cyan-400 to-purple-500" />
          <h3 className="text-2xl font-bold text-white mb-4">Beyond Binary Baselines</h3>
          <p className="text-white/70 leading-relaxed mb-6">
            Compared to traditional state-of-the-art binary defect prediction models, Defectra AI not only provides granular 9-class insights but maintains equivalent or superior accuracy. 
            The attention-based fusion of abstract syntax trees drastically improves the model's performance on structural and syntactic corner cases that standard transformers miss.
          </p>
        </motion.div>

      </div>
    </section>
  );
}
