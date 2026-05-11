const fs = require('fs'); 
fs.unlinkSync('src/App.tsx'); 
fs.writeFileSync('src/App.tsx', `import Hero from './sections/Hero';
import About from './sections/About';
import Architecture from './sections/Architecture';
import Features from './sections/Features';
import UseCases from './sections/UseCases';
import Demo from './sections/Demo';

function App() {
  return (
    <div className='bg-[#030305] text-white min-h-screen selection:bg-purple-500/30 font-sans'>
      <Hero />
      <About />
      <Architecture />
      <Features />
      <UseCases />
      <Demo />
      <footer className='py-8 border-t border-white/10 text-center text-white/40 text-sm'>
        <p>© 2026 AI Defect Detection System. Built with Hybrid AI.</p>
      </footer>
    </div>
  );
}

export default App;`, 'utf8');