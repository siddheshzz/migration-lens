import { useState } from 'react';
import { api } from '../api';
import { fmt } from '../logic';
import type { Mapping, TransformResult } from '../types';

interface Props {
  sourceId: string;
  objectName: string;
  mappings: Mapping[];
  onBack: () => void;
  onNext: () => void;
}

export default function TransformStep({ sourceId, objectName, mappings, onBack, onNext }: Props) {
  const approved = mappings.filter((m) => m.status === 'approved');
  const [required, setRequired] = useState<string[]>(approved.filter((m) => /lastname|legacy_id/i.test(m.target)).map((m) => m.target));
  const [result, setResult] = useState<TransformResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function run() {
    setBusy(true);
    setError('');
    try {
      setResult(await api.transform(sourceId, mappings, required, objectName));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const toggle = (t: string) => setRequired((r) => (r.includes(t) ? r.filter((x) => x !== t) : [...r, t]));
  const rejectCols = result?.rejects[0]
    ? ['__reject_reason__', ...Object.keys(result.rejects[0]).filter((k) => k !== '__reject_reason__')]
    : [];

  return (
    <section className="stack" style={{ gap: 16 }}>
      {error && <div className="notice bad" role="alert">{error}</div>}
      <div className="split">
        <div className="grow card">
          <h2>Build the load file</h2>
          <p className="muted" style={{ margin: 0, fontSize: 14 }}>
            Applies the {approved.length} approved rules to every source row. Rows that break a strict rule or miss a required field
            never load. They go to a rejects file with the reason.
          </p>
          <fieldset style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className="small muted" style={{ marginBottom: 8 }}>Required in the new org (row is rejected if empty)</legend>
            <div className="row" style={{ gap: 8 }}>
              {approved.map((m) => (
                <label key={m.target} className="check" style={{ alignItems: 'center', border: '1px solid var(--line)', borderRadius: 8, padding: '6px 10px' }}>
                  <input type="checkbox" checked={required.includes(m.target)} onChange={() => toggle(m.target)} style={{ margin: 0 }} />
                  <span className="mono">{m.target}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="row">
            <button onClick={onBack}>Back</button>
            <button className="primary" onClick={run} disabled={busy}>{busy ? 'Transforming…' : result ? 'Run again' : 'Run transform'}</button>
          </div>
        </div>

        {result && (
          <div className="panel card" data-testid="transform-result">
            <h2>Result</h2>
            <div className="kpis" style={{ gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
              <div className="kpi"><span className="small muted">Source rows</span><span className="n">{fmt(result.source_rows)}</span></div>
              <div className="kpi"><span className="small muted">Ready to load</span><span className="n">{fmt(result.loaded)}</span></div>
              <div className={`kpi ${result.rejected ? 'warn' : ''}`}><span className="small muted">Rejected</span><span className="n">{fmt(result.rejected)}</span></div>
            </div>
            <div className="row">
              <a className="btn" href={api.outputUrl(result.job_id, result.files.load)} download>Download {result.files.load}</a>
              <a className="btn" href={api.outputUrl(result.job_id, result.files.rejects)} download>Rejects CSV</a>
              <a className="btn" href={api.outputUrl(result.job_id, result.files.mapping)} download>Frozen mapping</a>
            </div>
            <span className="small muted">Load the file with Data Loader or the Bulk API as an upsert on the external ID.</span>
          </div>
        )}
      </div>

      {result && result.load_preview.length > 0 && (
        <div className="stack">
          <h2>Load file preview</h2>
          <div className="tablebox">
            <table className="t" style={{ minWidth: 900 }}>
              <thead>
                <tr>{Object.keys(result.load_preview[0]).map((k) => <th key={k} scope="col" className="mono">{k}</th>)}</tr>
              </thead>
              <tbody>
                {result.load_preview.map((r, i) => (
                  <tr key={i}>{Object.keys(result.load_preview[0]).map((k) => <td key={k} className="mono" style={{ whiteSpace: 'nowrap' }}>{r[k] ?? <br />}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {result && result.rejects.length > 0 && (
        <div className="stack" data-testid="rejects">
          <h2>Rejected rows</h2>
          <div className="tablebox">
            <table className="t" style={{ minWidth: 900 }}>
              <thead>
                <tr>{rejectCols.map((k) => <th key={k} scope="col">{k === '__reject_reason__' ? 'Reason' : k}</th>)}</tr>
              </thead>
              <tbody>
                {result.rejects.map((r, i) => (
                  <tr key={i}>
                    {rejectCols.map((k) => (
                      <td key={k} className={k === '__reject_reason__' ? '' : 'mono'} style={k === '__reject_reason__' ? { color: 'var(--bad)', minWidth: 260 } : { whiteSpace: 'nowrap' }}>
                        {r[k] ?? <br />}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {result && (
        <div className="row">
          <button className="primary" onClick={onNext}>Continue to validation</button>
        </div>
      )}
    </section>
  );
}
