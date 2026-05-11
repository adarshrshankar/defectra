import type { ReactNode } from 'react';
import { motion } from 'framer-motion';
import type { HTMLMotionProps } from 'framer-motion';
import { cn } from '@/lib/utils'; // Assuming shadcn/standard setup, or I will use raw classes

interface GlassCardProps extends HTMLMotionProps<'div'> {
  children: ReactNode;
  className?: string;
  glowColor?: 'purple' | 'cyan' | 'pink';
  hoverEffect?: boolean;
}

export function GlassCard({ children, className, glowColor, hoverEffect = false, ...props }: GlassCardProps) {
  const glowClasses = {
    purple: 'hover:shadow-glow-purple',
    cyan: 'hover:shadow-glow-cyan',
    pink: 'hover:shadow-[0_0_40px_rgba(236,72,153,0.3)]',
  };

  return (
    <motion.div
      className={cn(
        'glass-card rounded-2xl p-6 md:p-8 transition-all duration-300 relative overflow-hidden group',
        hoverEffect && 'hover:-translate-y-2',
        hoverEffect && glowColor && glowClasses[glowColor],
        className
      )}
      {...props}
    >
      {/* Subtle top border glow for extra depth */}
      <div className="absolute top-0 left-0 right-0 h-[1px] bg-gradient-to-r from-transparent via-white/20 to-transparent" />
      
      {/* Subtle interaction gradient on hover */}
      {hoverEffect && (
        <div className="absolute inset-0 bg-gradient-to-br from-white/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" />
      )}
      
      <div className="relative z-10">
        {children}
      </div>
    </motion.div>
  );
}
