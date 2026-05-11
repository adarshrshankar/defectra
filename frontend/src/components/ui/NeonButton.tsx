import type { ReactNode } from 'react';
import { motion } from 'framer-motion';
import type { HTMLMotionProps } from 'framer-motion';
import { cn } from '@/lib/utils';

interface NeonButtonProps extends HTMLMotionProps<'button'> {
  children: ReactNode;
  className?: string;
  variant?: 'primary' | 'secondary' | 'outline';
  color?: 'purple' | 'cyan' | 'pink';
}

export function NeonButton({ 
  children, 
  className, 
  variant = 'primary',
  color = 'purple',
  ...props 
}: NeonButtonProps) {
  
  const baseStyles = "relative inline-flex items-center justify-center px-8 py-4 font-semibold rounded-full overflow-hidden transition-all duration-300 transform outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-background";
  
  const variants = {
    primary: {
      purple: "bg-purple-600 text-white hover:bg-purple-500 hover:shadow-glow-strong focus:ring-purple-500",
      cyan: "bg-cyan-600 text-white hover:bg-cyan-500 hover:shadow-glow-cyan focus:ring-cyan-500",
      pink: "bg-pink-600 text-white hover:bg-pink-500 hover:shadow-[0_0_60px_rgba(236,72,153,0.5)] focus:ring-pink-500",
    },
    secondary: {
      purple: "bg-purple-500/10 text-purple-400 hover:bg-purple-500/20 backdrop-blur-md border border-purple-500/30",
      cyan: "bg-cyan-500/10 text-cyan-400 hover:bg-cyan-500/20 backdrop-blur-md border border-cyan-500/30",
      pink: "bg-pink-500/10 text-pink-400 hover:bg-pink-500/20 backdrop-blur-md border border-pink-500/30",
    },
    outline: {
      purple: "bg-transparent text-white border border-purple-500 hover:bg-purple-500/10 hover:shadow-glow-purple",
      cyan: "bg-transparent text-white border border-cyan-500 hover:bg-cyan-500/10 hover:shadow-glow-cyan",
      pink: "bg-transparent text-white border border-pink-500 hover:bg-pink-500/10 hover:shadow-[0_0_40px_rgba(236,72,153,0.3)]",
    }
  };

  return (
    <motion.button
      whileHover={{ scale: 1.05 }}
      whileTap={{ scale: 0.95 }}
      className={cn(baseStyles, variants[variant][color], className)}
      {...props}
    >
      <span className="relative z-10 flex items-center gap-2">
        {children}
      </span>
      {/* Glossy reflection effect */}
      <div className="absolute inset-0 bg-gradient-to-t from-transparent via-white/10 to-transparent translate-y-full hover:translate-y-[-100%] transition-transform duration-700 pointer-events-none" />
    </motion.button>
  );
}
