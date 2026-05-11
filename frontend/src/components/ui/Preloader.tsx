import { motion, AnimatePresence } from 'framer-motion';
import { useEffect, useState } from 'react';

// A clean, smooth D path with proper letterform
// Left stem: top → bottom, then curve sweeps right and back up
const D_PATH = "M 28 17 L 28 83 Q 28 83 52 83 Q 84 83 84 50 Q 84 17 52 17 Z";

// These must match the actual SVG path length (approx)
const PATH_LENGTH = 287;
const TIP_LENGTH = 16; // size of the glowing tip dash

interface PreloaderProps {
  onComplete: () => void;
}

export function Preloader({ onComplete }: PreloaderProps) {
  const [phase, setPhase] = useState<'drawing' | 'filling' | 'exit'>('drawing');

  useEffect(() => {
    // drawing: 0 → 2000ms
    // fill blooms: 2000 → 2500ms
    // exit fade: 2600ms → 3100ms, onComplete at 3100ms
    const t1 = setTimeout(() => setPhase('filling'), 2000);
    const t2 = setTimeout(() => setPhase('exit'),    2600);
    const t3 = setTimeout(() => onComplete(),         3100);
    return () => { clearTimeout(t1); clearTimeout(t2); clearTimeout(t3); };
  }, []);

  return (
    <AnimatePresence>
      {phase !== 'exit' && (
        <motion.div
          key="preloader"
          initial={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.55, ease: 'easeInOut' }}
          className="fixed inset-0 z-[9999] flex items-center justify-center"
          style={{ background: '#05050e' }}
        >
          {/* Ambient glow behind the D — blooms as drawing progresses */}
          <motion.div
            className="absolute rounded-full pointer-events-none"
            style={{
              width: 260,
              height: 260,
              background: 'radial-gradient(circle, rgba(124,58,237,0.18) 0%, rgba(6,182,212,0.07) 50%, transparent 70%)',
              filter: 'blur(30px)',
            }}
            initial={{ opacity: 0, scale: 0.5 }}
            animate={{
              opacity: phase === 'filling' ? [0.8, 1, 0.8] : [0, 0.6],
              scale:   phase === 'filling' ? [1.1, 1.3, 1.1] : [0.5, 1.1],
            }}
            transition={
              phase === 'filling'
                ? { duration: 1.2, repeat: Infinity, ease: 'easeInOut' }
                : { duration: 2.0, ease: 'easeOut' }
            }
          />

          <svg
            width="200"
            height="200"
            viewBox="0 0 100 100"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            style={{ overflow: 'visible' }}
          >
            <defs>
              {/* Main gradient for the stroke */}
              <linearGradient id="strokeGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%"   stopColor="#a78bfa" />
                <stop offset="50%"  stopColor="#818cf8" />
                <stop offset="100%" stopColor="#38bdf8" />
              </linearGradient>

              {/* Gradient for the fill */}
              <linearGradient id="fillGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%"   stopColor="#7c3aed" stopOpacity="0.25" />
                <stop offset="100%" stopColor="#0891b2" stopOpacity="0.10" />
              </linearGradient>

              {/* Glow filter for the tip */}
              <filter id="tipGlow" x="-50%" y="-50%" width="200%" height="200%">
                <feGaussianBlur stdDeviation="2.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>

              {/* Glow filter for the drawn stroke */}
              <filter id="strokeGlow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="1.2" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* ── Layer 0: Ghost / guide outline (very faint, pre-exists) ── */}
            <path
              d={D_PATH}
              stroke="rgba(255,255,255,0.04)"
              strokeWidth="4.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              fill="none"
            />

            {/* ── Layer 1: Fill that appears after drawing ── */}
            <motion.path
              d={D_PATH}
              fill="url(#fillGrad)"
              initial={{ opacity: 0 }}
              animate={{ opacity: phase === 'filling' ? 1 : 0 }}
              transition={{ duration: 0.6, ease: 'easeOut' }}
            />

            {/* ── Layer 2: Main drawing stroke ── */}
            <path
              d={D_PATH}
              stroke="url(#strokeGrad)"
              strokeWidth="4.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              fill="none"
              filter="url(#strokeGlow)"
              style={{
                strokeDasharray: PATH_LENGTH,
                strokeDashoffset: PATH_LENGTH,
                animation: `drawStroke 1.85s cubic-bezier(0.45, 0, 0.15, 1) 0.15s forwards`,
              }}
            />

            {/* ── Layer 3: Glowing tip that travels with the stroke ── */}
            <path
              d={D_PATH}
              stroke="white"
              strokeWidth="5"
              strokeLinecap="round"
              strokeLinejoin="round"
              fill="none"
              filter="url(#tipGlow)"
              style={{
                strokeDasharray: `${TIP_LENGTH} ${PATH_LENGTH + 100}`,
                strokeDashoffset: PATH_LENGTH,
                // Tip moves with the same animation — offset by TIP_LENGTH/2 so the dot sits at the leading edge
                animation: `drawTip 1.85s cubic-bezier(0.45, 0, 0.15, 1) 0.15s forwards`,
              }}
            />

            {/* ── Layer 4: Completion flash on the full outline ── */}
            <motion.path
              d={D_PATH}
              stroke="url(#strokeGrad)"
              strokeWidth="4.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              fill="none"
              initial={{ opacity: 0 }}
              animate={phase === 'filling' ? { opacity: [0, 0.7, 0.4] } : { opacity: 0 }}
              transition={{ duration: 0.8, ease: 'easeOut' }}
            />
          </svg>

          <style>{`
            @keyframes drawStroke {
              to { stroke-dashoffset: 0; }
            }
            @keyframes drawTip {
              to { stroke-dashoffset: -${TIP_LENGTH / 2}; }
            }
          `}</style>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
