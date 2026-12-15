import { useEffect, useState } from 'react';
import Overview from './pages/Overview';
import NewMigration from './pages/NewMigration';
import RunPage from './pages/RunPage';

function useHashRoute(): string {
  const [hash, setHash] = useState(window.location.hash || '#/');
  useEffect(() => {
    const on = () => setHash(window.location.hash || '#/');
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return hash;
}

function readReviewer(): string {
  try {
    return localStorage.getItem('ml.reviewer') ?? '';
  } catch {
    return '';
  }
}

export default function App() {
  const route = useHashRoute();
  const [reviewer, setReviewer] = useState(readReviewer);

  useEffect(() => {
    try {
      localStorage.setItem('ml.reviewer', reviewer);
    } catch {
      /* storage unavailable */
    }
  }, [reviewer]);

  const runMatch = route.match(/^#\/runs\/([\w-]+)/);
  const page = route.startsWith('#/new') ? 'new' : runMatch ? 'run' : 'overview';

  return (
    <div className="shell">
      <nav className="side" aria-label="Main">
        <div className="brand">
          <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
            <circle cx="11" cy="11" r="8" fill="none" stroke="#3047C9" strokeWidth="2.5" />
            <path d="M17 17l6 6" stroke="#3047C9" strokeWidth="2.5" strokeLinecap="round" />
            <path d="M7 11h8M12 8l3 3-3 3" stroke="#111827" strokeWidth="1.8" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          Migration Lens
        </div>
        <a className="nav" href="#/" aria-current={page === 'overview' ? 'page' : undefined}>Overview</a>
        <a className="nav" href="#/new" aria-current={page === 'new' ? 'page' : undefined}>New migration</a>
        <div className="who">
          <label htmlFor="reviewer">Reviewing as</label>
          <input id="reviewer" type="text" placeholder="Your name" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
          <span className="small">Recorded on every approval.</span>
        </div>
      </nav>
      <main className="main">
        {page === 'overview' && <Overview />}
        {page === 'new' && <NewMigration reviewer={reviewer || 'Unnamed reviewer'} />}
        {page === 'run' && runMatch && <RunPage runId={runMatch[1]} />}
      </main>
    </div>
  );
}
