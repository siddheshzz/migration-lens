import { useRef, useState } from 'react';
import { api } from '../api';
import { fmt, pct } from '../logic';
import type { FileMeta } from '../types';

interface Props {
  title: string;
  hint: string;
  testId: string;
  meta: FileMeta | null;
  onUploaded: (m: FileMeta) => void;
  onError: (msg: string) => void;
}

function shapeLabel(shape: string): string {
  if (shape.startsWith('date:')) return `Date ${shape.slice(5).replace('%d', 'DD').replace('%m', 'MM').replace('%Y', 'YYYY')}`;
  return ({ phone10: '10-digit phone', 'phone+91': '+91 phone', picklist: 'Few distinct values', text: 'Text', empty: 'Empty' } as Record<string, string>)[shape] ?? shape;
}

export default function UploadBox({ title, hint, testId, meta, onUploaded, onError }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);

  async function send(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    onError('');
    try {
      onUploaded(await api.upload(file));
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card" data-testid={testId}>
      <h2>{title}</h2>
      <div
        className={`drop${over ? ' over' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); send(e.dataTransfer.files[0]); }}
      >
        <span className="muted" style={{ fontSize: 14 }}>{hint}</span>
        <input ref={input} type="file" accept=".csv,.tsv,.xlsx" aria-label={`Choose ${title}`} onChange={(e) => send(e.target.files?.[0])} />
        <button onClick={() => input.current?.click()} disabled={busy}>{busy ? 'Uploading…' : meta ? 'Replace file' : 'Choose file'}</button>
        <span className="small muted">or drop it here · .csv, .tsv, .xlsx</span>
      </div>
      {meta && (
        <div className="stack">
          <div className="row between">
            <span className="mono">{meta.filename}</span>
            <span className="chip ok">{fmt(meta.rows)} rows · {meta.columns.length} columns</span>
          </div>
          <div className="tablebox">
            <table className="t">
              <thead>
                <tr>
                  <th scope="col" style={{ width: '34%' }}>Column</th>
                  <th scope="col" style={{ width: '22%' }}>Looks like</th>
                  <th scope="col" style={{ width: '14%' }}>Filled</th>
                  <th scope="col" style={{ width: '30%' }}>Examples</th>
                </tr>
              </thead>
              <tbody>
                {meta.columns.map((c) => (
                  <tr key={c.name}>
                    <td className="mono">{c.name}{c.unique && <span className="chip info" style={{ marginLeft: 6 }}>unique</span>}</td>
                    <td>{shapeLabel(c.shape)}</td>
                    <td>{c.fill_rate < 0.5 ? <span className="chip warn">{pct(c.fill_rate)}</span> : pct(c.fill_rate)}</td>
                    <td className="small muted">{c.samples.slice(0, 2).join(' · ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
