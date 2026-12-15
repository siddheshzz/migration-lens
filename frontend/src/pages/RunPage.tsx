import { useEffect, useState } from 'react';
import { pollResult } from '../api';
import ResultsView from '../components/ResultsView';
import type { RunResult } from '../types';

export default function RunPage({ runId }: { runId: string }) {
  const [run, setRun] = useState<RunResult | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    pollResult(runId, setRun).catch((e: Error) => setError(e.message));
  }, [runId]);

  return (
    <>
      <div className="small muted"><a href="#/">Overview</a> / Run</div>
      {error && <div className="notice bad" role="alert">{error}</div>}
      {!run && !error && <p className="muted">Loading…</p>}
      {run && <ResultsView run={run} />}
    </>
  );
}
