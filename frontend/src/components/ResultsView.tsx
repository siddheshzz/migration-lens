import { fmt, groupMismatches, mismatchLabel } from '../logic';
import type { RunResult } from '../types';

function download(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export default function ResultsView({ run }: { run: RunResult }) {
  if (run.status === 'pending' || run.status === 'running') {
    return <div className="notice info" role="status">Validation is {run.status}…</div>;
  }
  if (run.status === 'failed' || !run.result) {
    return <div className="notice bad" role="alert">Validation failed: {run.error_message ?? 'unknown error'}</div>;
  }
  const r = run.result;
  const s = r.summary;
  const groups = groupMismatches(r.field_mismatches);
  const keyOf = (rec: Record<string, unknown>) => String(Object.values(rec)[0] ?? '');

  return (
    <section className="stack" style={{ gap: 20 }} data-testid="results">
      <div className="row between" style={{ alignItems: 'flex-end' }}>
        <div className="row">
          <h1>{r.config_name} validation</h1>
          {s.passed ? <span className="chip ok">Passed</span> : <span className="chip bad">Not passed</span>}
        </div>
        <button onClick={() => download(`validation_${r.config_name}_${r.run_id.slice(0, 8)}.json`, r)}>Download JSON</button>
      </div>

      <div className="kpis" aria-label="Summary">
        <div className="kpi"><span className="small muted">Source records</span><span className="n">{fmt(s.source_count)}</span></div>
        <div className="kpi"><span className="small muted">Target records</span><span className="n">{fmt(s.target_count)}</span></div>
        <div className="kpi"><span className="small muted">Matched</span><span className="n">{fmt(s.matched_count)}</span></div>
        <div className={`kpi ${s.missing_count ? 'warn' : ''}`}><span className="small muted">Missing in target</span><span className="n">{fmt(s.missing_count)}</span></div>
        <div className={`kpi ${s.extra_count ? 'warn' : ''}`}><span className="small muted">Extra in target</span><span className="n">{fmt(s.extra_count)}</span></div>
        <div className={`kpi ${s.mismatch_count ? 'bad' : ''}`}><span className="small muted">Field mismatches</span><span className="n">{fmt(s.mismatch_count)}</span></div>
      </div>

      <div className="stack">
        <h2>Mismatches, grouped</h2>
        {groups.length === 0 ? (
          <div className="card empty">No field mismatches. Every approved field matches after the rules are applied.</div>
        ) : (
          <div className="tablebox">
            <table className="t" style={{ minWidth: 860 }} data-testid="mismatch-groups">
              <thead>
                <tr>
                  <th scope="col" style={{ width: '18%' }}>Field</th>
                  <th scope="col" style={{ width: '22%' }}>What is wrong</th>
                  <th scope="col" style={{ width: '10%' }}>Rows</th>
                  <th scope="col" style={{ width: '50%' }}>Examples · key: expected → found in new org</th>
                </tr>
              </thead>
              <tbody>
                {groups.map((g) => (
                  <tr key={g.field + g.type}>
                    <td className="mono">{g.field}</td>
                    <td><span className={`chip ${g.type === 'transform_failed' ? 'warn' : 'bad'}`}>{mismatchLabel(g.type)}</span></td>
                    <td style={{ fontWeight: 600 }}>{fmt(g.count)}</td>
                    <td>
                      <div className="stack" style={{ gap: 4 }}>
                        {g.examples.map((e, i) => (
                          <div key={i} className="mono" style={{ fontSize: 12 }}>
                            <span className="muted">{e.key}:</span> {e.expected_value ?? e.source_value ?? '∅'} → {e.target_value ?? '∅'}
                          </div>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="grid-cards">
        <div className="card">
          <h2>Missing in new org ({fmt(r.missing_records.length)})</h2>
          {r.missing_records.length === 0 ? <span className="muted">None.</span> : (
            <ul className="mono" style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {r.missing_records.slice(0, 10).map((m, i) => <li key={i}>{keyOf(m)}</li>)}
            </ul>
          )}
        </div>
        <div className="card">
          <h2>Only in new org ({fmt(r.extra_records.length)})</h2>
          {r.extra_records.length === 0 ? <span className="muted">None.</span> : (
            <ul className="mono" style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {r.extra_records.slice(0, 10).map((m, i) => <li key={i}>{keyOf(m)}</li>)}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
