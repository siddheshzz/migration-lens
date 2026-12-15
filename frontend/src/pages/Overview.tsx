import { useEffect, useState } from 'react';
import { api } from '../api';
import { fmt } from '../logic';
import type { RunSummary } from '../types';

function StatusChip({ run }: { run: RunSummary }) {
  if (run.status === 'completed') {
    return run.passed ? <span className="chip ok">Passed</span> : <span className="chip bad">Not passed</span>;
  }
  if (run.status === 'failed') return <span className="chip bad">Error</span>;
  return <span className="chip info">{run.status === 'running' ? 'Running' : 'Queued'}</span>;
}

export default function Overview() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.runs().then(setRuns).catch((e: Error) => setError(e.message));
  }, []);

  return (
    <>
      <header className="row between" style={{ alignItems: 'flex-end' }}>
        <div className="stack">
          <h1>Overview</h1>
          <p className="muted" style={{ margin: 0 }}>Every validation run, newest first. Start a migration to map, transform and check an object.</p>
        </div>
        <a className="btn primary" href="#/new">New migration</a>
      </header>

      {error && <div className="notice bad" role="alert">Could not reach the API: {error}</div>}

      <section className="stack" aria-labelledby="runs-h">
        <h2 id="runs-h">Validation runs</h2>
        {runs && runs.length === 0 && (
          <div className="card empty">No runs yet. <a href="#/new">Start your first migration</a>.</div>
        )}
        {runs && runs.length > 0 && (
          <div className="tablebox">
            <table className="t" style={{ minWidth: 720 }}>
              <thead>
                <tr>
                  <th scope="col" style={{ width: '24%' }}>Object</th>
                  <th scope="col" style={{ width: '14%' }}>Result</th>
                  <th scope="col" style={{ width: '14%' }}>Source rows</th>
                  <th scope="col" style={{ width: '14%' }}>Target rows</th>
                  <th scope="col" style={{ width: '14%' }}>Mismatches</th>
                  <th scope="col" style={{ width: '20%' }}>Started</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.run_id}>
                    <td><a href={`#/runs/${r.run_id}`} style={{ fontWeight: 600 }}>{r.config_name}</a></td>
                    <td><StatusChip run={r} /></td>
                    <td>{fmt(r.source_count)}</td>
                    <td>{fmt(r.target_count)}</td>
                    <td>{fmt(r.mismatch_count)}</td>
                    <td className="muted">{new Date(r.created_at + (r.created_at.endsWith('Z') ? '' : 'Z')).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
