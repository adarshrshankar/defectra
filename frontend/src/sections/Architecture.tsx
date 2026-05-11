import { motion } from 'framer-motion';
import { Database, GitMerge, BrainCircuit, Share2 } from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';

export function Architecture() {
  return (
    <section className="py-24 relative z-10" id="architecture">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            System Architecture
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            A dual-stream deep learning pipeline designed to holistically understand source code from both a semantic and structural perspective.
          </p>
        </div>

        <div className="max-w-5xl mx-auto mt-16">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 relative z-10 items-center">
            
            {/* Stream 1 & 2 */}
            <div className="flex flex-col gap-6">
              {/* Semantic Stream */}
              <motion.div whileHover={{ scale: 1.05 }} className="w-full">
                <GlassCard glowColor="cyan" className="text-center p-6 bg-black/40 border border-cyan-500/20">
                  <Database className="w-8 h-8 text-cyan-400 mx-auto mb-4" />
                  <h3 className="text-xl font-bold text-white mb-2">Semantic Stream</h3>
                  <p className="text-sm text-white/60">Enhanced CodeBERT with LoRA extracts contextual meaning from raw code tokens.</p>
                </GlassCard>
              </motion.div>

              {/* Structural Stream */}
              <motion.div whileHover={{ scale: 1.05 }} className="w-full">
                <GlassCard glowColor="purple" className="text-center p-6 bg-black/40 border border-purple-500/20">
                  <Share2 className="w-8 h-8 text-purple-400 mx-auto mb-4" />
                  <h3 className="text-xl font-bold text-white mb-2">Structural Stream</h3>
                  <p className="text-sm text-white/60">Abstract Syntax Trees parsed through Graph Convolutional Networks (GCN).</p>
                </GlassCard>
              </motion.div>
            </div>

            {/* Fusion */}
            <div className="flex flex-col items-center justify-center relative w-full h-full">
               <div className="hidden md:block absolute -left-8 text-white/20 select-none">
                 &rarr;
               </div>
              <motion.div
                animate={{ boxShadow: ['0 0 20px rgba(168,85,247,0.4)', '0 0 40px rgba(34,211,238,0.6)', '0 0 20px rgba(168,85,247,0.4)'] }}
                transition={{ duration: 4, repeat: Infinity }}
                className="w-full rounded-2xl"
              >
                <GlassCard glowColor="pink" className="text-center p-8 border-pink-500/30 bg-black/60 backdrop-blur-3xl">
                  <GitMerge className="w-10 h-10 text-pink-400 mx-auto mb-4" />
                  <h3 className="text-xl font-bold text-white mb-2">Feature Fusion</h3>
                  <p className="text-sm text-white/70">Multi-Head Attention mechanism intelligently merges semantic context and graph structure.</p>
                </GlassCard>
              </motion.div>
               <div className="hidden md:block absolute -right-8 text-white/20 select-none">
                 &rarr;
               </div>
            </div>

            {/* Classification Layer */}
            <div className="flex flex-col gap-6">
              <motion.div whileHover={{ scale: 1.05 }} className="w-full">
                <GlassCard glowColor="cyan" className="text-center p-8 bg-gradient-to-br from-cyan-500/10 to-transparent border border-cyan-500/30">
                  <BrainCircuit className="w-10 h-10 text-cyan-400 mx-auto mb-4" />
                  <h3 className="text-xl font-bold text-white mb-2">9-Class Output</h3>
                  <p className="text-sm text-white/60">Final classification layer outputting discrete multiclass probabilities.</p>
                </GlassCard>
              </motion.div>
            </div>

          </div>
        </div>
      </div>
    </section>
  );
}
