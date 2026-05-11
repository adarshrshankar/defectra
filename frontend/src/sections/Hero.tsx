import { motion, useScroll, useTransform } from 'framer-motion';
import { ChevronRight, Sparkles } from 'lucide-react';
import { NeonButton } from '../components/ui/NeonButton';

interface HeroProps {
  onOpenDemo: () => void;
}

export function Hero({ onOpenDemo }: HeroProps) {
  const { scrollY } = useScroll();
  const opacity = useTransform(scrollY, [0, 300], [1, 0]);

  return (
    <section className="relative min-h-screen flex items-center justify-center pt-20 overflow-hidden" id="home">
      <div className="container relative z-10 px-6 mx-auto flex flex-col items-center text-center">
        
        {/* Animated Badge */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full glass border-cyan-500/30 text-cyan-300 text-sm font-medium mb-8 shadow-glow-cyan"
        >
          <Sparkles className="w-4 h-4" />
          <span>Multiclass Software Defect Prediction Model</span>
        </motion.div>

        {/* Heading */}
        <motion.h1
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 1, type: "spring", stiffness: 100 }}
          style={{ opacity }}
          className="text-5xl md:text-7xl lg:text-8xl font-black tracking-tight mb-6"
        >
          <span className="text-white">DEFECTRA </span>
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 via-purple-500 to-pink-500 drop-shadow-2xl animate-pulse-glow">
            AI
          </span>
        </motion.h1>

        {/* Subtitle */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1, delay: 0.4 }}
          style={{ opacity }}
          className="max-w-3xl mb-12 flex flex-col items-center"
        >
          <h2 className="text-xl md:text-3xl text-white font-semibold mb-4 tracking-wide">
            Beyond Binary: Intelligent Multiclass Code Defect Detection
          </h2>
          <p className="text-base md:text-lg text-white/70 font-light leading-relaxed">
            A next-generation AI-powered system for software defect prediction. We perform 9-class classification to identify exact error types using a hybrid deep learning architecture fusing Enhanced CodeBERT and AST.
          </p>
        </motion.div>

        {/* CTAs */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.6 }}
          className="flex flex-col sm:flex-row gap-6 items-center"
        >
          <NeonButton color="purple" variant="primary" onClick={onOpenDemo}>
            View Demo
            <ChevronRight className="w-5 h-5 ml-2" />
          </NeonButton>
          <a href="#about" className="group">
            <NeonButton color="cyan" variant="outline">
              Explore Project
            </NeonButton>
          </a>
        </motion.div>

      </div>
    </section>
  );
}
