import { useEffect, useState } from 'react';
import { DEMO_ROUTE, DEMO_URL, openDemoWorkspace } from './config/demo';
import { DemoPage } from './pages/DemoPage';
import { LandingPage } from './pages/LandingPage';
import { Preloader } from './components/ui/Preloader';

const HOME_ROUTE = '/';

function normalizePath(pathname: string) {
  const trimmedPath = pathname.replace(/\/+$/, '');
  return trimmedPath === '' ? HOME_ROUTE : trimmedPath;
}

function App() {
  const [pathname, setPathname] = useState(() => normalizePath(window.location.pathname));
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const syncPathname = () => {
      setPathname(normalizePath(window.location.pathname));
    };

    window.addEventListener('popstate', syncPathname);
    return () => window.removeEventListener('popstate', syncPathname);
  }, []);

  const navigate = (nextPath: string) => {
    const normalizedPath = normalizePath(nextPath);

    if (normalizedPath !== pathname) {
      window.history.pushState({}, '', normalizedPath);
      setPathname(normalizedPath);
    }

    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  if (loading) {
    return <Preloader onComplete={() => setLoading(false)} />;
  }

  if (pathname === DEMO_ROUTE) {
    return <DemoPage demoUrl={DEMO_URL} onNavigate={navigate} onOpenDemo={openDemoWorkspace} />;
  }

  return <LandingPage demoUrl={DEMO_URL} onOpenDemo={() => navigate(DEMO_ROUTE)} />;
}

export default App;

