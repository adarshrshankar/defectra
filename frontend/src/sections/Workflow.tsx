import { motion } from 'framer-motion';
import { Terminal, Settings, Database, Share2, GitMerge, BrainCircuit } from 'lucide-react';

const steps = [
  {
    icon: <Terminal className="w-6 h-6 text-white" />,
    title: 'Input Source Code',
    description: 'Ingests raw C/C++ program files for analysis.',
    color: 'from-cyan-400 to-blue-500'
  },
  {
    icon: <Settings className="w-6 h-6 text-white" />,
    title: 'Preprocessing & Tokenization',
    description: 'Cleans the code and breaks it down into semantic tokens and abstract syntax trees.',
    color: 'from-blue-500 to-purple-500'
  },
  {
    icon: <Database className="w-6 h-6 text-white" />,
    title: 'Semantic Analysis (CodeBERT)',
    description: 'Processes sequential tokens using LoRA-optimized CodeBERT to grasp logical meaning.',
    color: 'from-purple-500 to-pink-500'
  },
  {
    icon: <Share2 className="w-6 h-6 text-white" />,
    title: 'Structural Analysis (AST + GCN)',
    description: 'Graphs are propagated through a Graph Convolutional Network to analyze deep architectural relationships.',
    color: 'from-pink-500 to-rose-500'
  },
  {
    icon: <GitMerge className="w-6 h-6 text-white" />,
    title: 'Feature Fusion (Attention)',
    description: 'Multi-head attention dynamically weights and merges semantic and structural vectors.',
    color: 'from-rose-500 to-orange-500'
  },
  {
    icon: <BrainCircuit className="w-6 h-6 text-white" />,
    title: '9-Class Classification',
    description: 'Generates a highly accurate prediction classifying the exact code fault out of 9 categories.',
    color: 'from-orange-500 to-yellow-500'
  }
];

export function Workflow() {
  return (
    <section className="py-24 relative z-10" id="workflow">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Prediction Pipeline
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            An end-to-end automated workflow transforming raw source code into actionable, multiclass diagnostics.
          </p>
        </div>

        <div className="max-w-4xl mx-auto">
          {steps.map((step, index) => (
            <motion.div 
              key={index}
              initial={{ opacity: 0, x: -50 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true, margin: "-100px" }}
              transition={{ duration: 0.6, delay: index * 0.1 }}
              className="relative flex gap-6 md:gap-8 mb-8 last:mb-0"
            >
              {/* Connector Line */}
              {index !== steps.length - 1 && (
                <div className="absolute left-[1.35rem] top-12 bottom-[-2rem] w-[2px] bg-white/10" />
              )}
              
              {/* Number/Icon Bubble */}
              <div className="relative shrink-0 w-11 h-11 rounded-full flex items-center justify-center bg-black border border-white/20 z-10 shadow-[0_0_15px_rgba(255,255,255,0.1)] group">
                <div className={`absolute inset-0 rounded-full bg-gradient-to-r ${step.color} opacity-20 blur-md`} />
                {step.icon}
              </div>

              {/* Content */}
              <div className="flex-1 pb-4">
                <div className="bg-white/5 border border-white/10 rounded-2xl p-6 backdrop-blur-sm hover:border-white/20 transition-colors">
                  <h3 className="text-xl font-bold text-white mb-2">{step.title}</h3>
                  <p className="text-white/60 leading-relaxed">{step.description}</p>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
