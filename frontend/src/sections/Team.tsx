import { motion } from 'framer-motion';
import { Github, Linkedin } from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';

const teamMembers = [
  {
    name: 'Adarsh R Shankar',
    role: 'AI & CodeBERT Specialist',
    image: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=300&q=80'
  },
  {
    name: 'Midhun Kaipulli',
    role: 'AST & GCN Developer',
    image: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=300&q=80'
  },
  {
    name: 'R Kumar Shaanu',
    role: 'Attention Model & Data Processing',
    image: 'https://images.unsplash.com/photo-1519085360753-af0119f7cbe7?auto=format&fit=crop&w=300&q=80'
  },
  {
    name: 'Mohamed Jishad',
    role: 'Evaluation & Documentation',
    image: 'https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?auto=format&fit=crop&w=300&q=80'
  }
];

export function Team() {
  return (
    <section className="py-24 relative z-10" id="team">
      <div className="container mx-auto px-6 md:px-12">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 tracking-tight">
            Meet the Team
          </h2>
          <p className="text-white/70 text-lg max-w-2xl mx-auto font-light">
            The engineering minds behind Defectra AI.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8 mb-16">
          {teamMembers.map((member, index) => (
            <motion.div 
              key={index}
              initial={{ opacity: 0, scale: 0.9 }}
              whileInView={{ opacity: 1, scale: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 0.5, delay: index * 0.1 }}
            >
              <GlassCard glowColor="cyan" className="p-6 text-center group">
                <div className="w-24 h-24 mx-auto rounded-full overflow-hidden mb-4 border-2 border-cyan-500/30 group-hover:border-cyan-400 transition-colors">
                  <img src={member.image} alt={member.name} className="w-full h-full object-cover grayscale group-hover:grayscale-0 transition-all duration-500" />
                </div>
                <h3 className="text-xl font-bold text-white mb-4">{member.name}</h3>
                <div className="flex justify-center gap-3">
                  <a href="#" className="p-2 rounded-full bg-white/5 hover:bg-white/10 text-white/50 hover:text-white transition-colors">
                    <Github className="w-4 h-4" />
                  </a>
                  <a href="#" className="p-2 rounded-full bg-white/5 hover:bg-white/10 text-white/50 hover:text-white transition-colors">
                    <Linkedin className="w-4 h-4" />
                  </a>
                </div>
              </GlassCard>
            </motion.div>
          ))}
        </div>

        {/* Guide */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          className="max-w-md mx-auto"
        >
          <GlassCard glowColor="purple" className="p-6 text-center flex flex-col items-center">
            <h3 className="text-lg font-medium text-white/50 uppercase tracking-widest mb-4">Project Guide</h3>
            <div className="w-20 h-20 mx-auto rounded-full overflow-hidden mb-4 border border-purple-500/30">
              <img src="https://images.unsplash.com/photo-1560250097-0b93528c311a?auto=format&fit=crop&w=300&q=80" alt="Dr. Arun Kumar" className="w-full h-full object-cover grayscale" />
            </div>
            <h3 className="text-2xl font-bold text-white mb-1">Dr. Arun Kumar</h3>
          </GlassCard>
        </motion.div>
        
      </div>
    </section>
  );
}
