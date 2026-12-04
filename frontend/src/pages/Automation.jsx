import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import Templates from './Templates.jsx';
import Jobs from './Jobs.jsx';

/**
 * Merged "Automation" module.
 *
 * Brings configuration templates and automation jobs into a single page with
 * a tab switcher. The active tab is reflected in the URL query (?tab=templates|jobs)
 * so links to /templates and /jobs keep working (they redirect here).
 *
 * Backward-compatible route aliases:
 *   /automation            -> default to templates tab
 *   /automation?tab=jobs   -> jobs tab
 *   /templates             -> redirects here (templates tab)
 *   /jobs                  -> redirects here (jobs tab)
 */
export default function Automation() {
  const location = useLocation();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const tab = params.get('tab') === 'jobs' ? 'jobs' : 'templates';

  // If we land on /automation without a tab param, keep templates default.
  useEffect(() => {
    if (!params.has('tab')) {
      navigate('/automation?tab=templates', { replace: true });
    }
  }, [params, navigate]);

  const setTab = (next) => navigate(`/automation?tab=${next}`, { replace: true });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h2>Automation</h2>
          <p className="muted small">Configuration templates and automation jobs — one workspace for push-and-verify workflows</p>
        </div>
      </div>

      <nav className="row gap" aria-label="Automation sections">
        <button
          type="button"
          className={`btn sm ${tab === 'templates' ? 'primary' : 'ghost'}`}
          onClick={() => setTab('templates')}
        >
          Configuration templates
        </button>
        <button
          type="button"
          className={`btn sm ${tab === 'jobs' ? 'primary' : 'ghost'}`}
          onClick={() => setTab('jobs')}
        >
          Automation jobs
        </button>
      </nav>

      {tab === 'templates' ? <Templates /> : <Jobs />}
    </div>
  );
}
