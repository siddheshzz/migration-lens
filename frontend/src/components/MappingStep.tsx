import { useMemo, useState } from 'react';
import { approveConfident, canSignOff, counts, decide, pct, setValueMap, unmappedValues } from '../logic';
import type { Mapping, MatchKey } from '../types';

type Filter = 'all' | 'suggested' | 'approved' | 'rejected';

interface Props {
  reviewer: string;
  mappings: Mapping[];
  onChange: (m: Mapping[]) => void;
  sourceColumns: string[];
  targetColumns: string[];
  matchKey: MatchKey | null;
  onKeyChange: (k: MatchKey) => void;
  unmappedSource: string[];
  onBack: () => void;
  onSignOff: () => void;
}

function transformText(m: Mapping): string {
  if (!m.transform) return m.source ? 'Copy as is' : '—';
  return m.transform.label || m.transform.type;
}

export default function MappingStep(p: Props) {
  const [filter, setFilter] = useState<Filter>('all');
  const [focus, setFocus] = useState<string | null>(
    p.mappings.find((m) => m.transform?.type === 'value_map')?.target ?? null,
  );
  const c = counts(p.mappings);
  const rows = useMemo(() => p.mappings.filter((m) => filter === 'all' || m.status === filter), [p.mappings, filter]);
  const focused = p.mappings.find((m) => m.target === focus) ?? null;

  const update = (target: string, fn: (m: Mapping) => Mapping) =>
    p.onChange(p.mappings.map((m) => (m.target === target ? fn(m) : m)));

  function changeSource(target: string, source: string) {
    update(target, (m) => ({
      ...m,
      source: source || null,
      status: 'suggested',
      transform: source === m.source ? m.transform : null,
      confidence: source === m.source ? m.confidence : 0,
      reason: source === m.source ? m.reason : source ? 'Chosen by reviewer' : 'No source column',
    }));
  }

  const blocked = !canSignOff(p.mappings) || !p.matchKey;

  return (
    <section className="stack" style={{ gap: 16 }}>
      <div className="row between">
        <div role="group" aria-label="Filter rows" className="row" style={{ gap: 8 }}>
          {([['all', `All ${c.all}`], ['suggested', `Needs review ${c.suggested}`], ['approved', `Approved ${c.approved}`], ['rejected', `Rejected ${c.rejected}`]] as [Filter, string][]).map(([f, label]) => (
            <button key={f} className="chipbtn" aria-pressed={filter === f} onClick={() => setFilter(f)}>{label}</button>
          ))}
        </div>
        <button className="sm" onClick={() => p.onChange(approveConfident(p.mappings, 0.9, p.reviewer))}>
          Approve all ≥ 90% confidence
        </button>
      </div>

      <div className="split">
        <div className="grow tablebox">
          <table className="t" style={{ minWidth: 680 }} data-testid="mapping-table">
            <thead>
              <tr>
                <th scope="col" style={{ width: '20%' }}>Target field (new org)</th>
                <th scope="col" style={{ width: '22%' }}>Source column</th>
                <th scope="col" style={{ width: '22%' }}>Transform</th>
                <th scope="col" style={{ width: '18%' }}>Confidence</th>
                <th scope="col" style={{ width: '18%' }}>Decision</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((m) => {
                const open = unmappedValues(m.transform);
                return (
                  <tr key={m.target} className={focus === m.target ? 'focus' : ''} data-target={m.target}>
                    <td>
                      <div className="mono">{m.target}</div>
                      <div className="small muted" style={{ marginTop: 4 }}>{m.target_samples.slice(0, 2).join(' · ')}</div>
                    </td>
                    <td>
                      <select aria-label={`Source for ${m.target}`} value={m.source ?? ''} onChange={(e) => changeSource(m.target, e.target.value)} style={{ width: '100%' }}>
                        <option value="">— none —</option>
                        {p.sourceColumns.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                      <div className="small muted" style={{ marginTop: 4 }}>{m.source_samples.slice(0, 2).join(' · ')}</div>
                    </td>
                    <td>
                      <div>{transformText(m)}</div>
                      {m.transform?.strict && <div className="small muted" style={{ marginTop: 4 }}>Strict: failures go to rejects</div>}
                      {open.length > 0 && <div className="small" style={{ color: 'var(--warn)', marginTop: 4 }}>{open.length} value{open.length > 1 ? 's' : ''} not mapped: {open.join(', ')}</div>}
                      {m.transform?.type === 'value_map' && (
                        <button className="sm" style={{ marginTop: 6 }} onClick={() => setFocus(m.target)}>Edit values</button>
                      )}
                      {!m.source && (
                        <input type="text" aria-label={`Default for ${m.target}`} placeholder="Default value (optional)" value={m.default ?? ''}
                          onChange={(e) => update(m.target, (x) => ({ ...x, default: e.target.value || null, status: 'suggested' }))} style={{ marginTop: 6, width: '100%' }} />
                      )}
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{m.confidence ? pct(m.confidence) : '—'}</div>
                      <div className="small muted" style={{ marginTop: 4 }}>{m.reason}</div>
                    </td>
                    <td>
                      {m.status === 'suggested' ? (
                        <div className="stack" style={{ gap: 6, alignItems: 'stretch' }}>
                          <button className="sm ok" disabled={!m.source && !m.default} onClick={() => p.onChange(decide(p.mappings, m.target, 'approved', p.reviewer))}>Approve</button>
                          <button className="sm" onClick={() => p.onChange(decide(p.mappings, m.target, 'rejected', p.reviewer))}>Reject</button>
                        </div>
                      ) : (
                        <div className="stack" style={{ gap: 4 }}>
                          <span className={`chip ${m.status === 'approved' ? 'ok' : 'neutral'}`}>
                            {m.status === 'approved' ? `Approved · ${m.approved_by ?? ''}` : 'Rejected · not migrated'}
                          </span>
                          <button className="sm" style={{ alignSelf: 'flex-start', minHeight: 30 }} onClick={() => p.onChange(decide(p.mappings, m.target, 'suggested', p.reviewer))}>Undo</button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {p.unmappedSource.length > 0 && (
            <p className="small muted" style={{ margin: '10px 2px 0' }}>
              Source columns not used: <span className="mono">{p.unmappedSource.join(', ')}</span>
            </p>
          )}
        </div>

        <aside className="panel stack" style={{ gap: 16, flexBasis: 300 }}>
          <div className="card">
            <span className="small muted">MATCH KEY</span>
            <h2>How records are matched</h2>
            {p.matchKey ? (
              <>
                <div className="row" style={{ gap: 8 }}>
                  <select aria-label="Source key column" value={p.matchKey.source_fields[0]} onChange={(e) => p.onKeyChange({ ...p.matchKey!, source_fields: [e.target.value] })}>
                    {p.sourceColumns.map((s) => <option key={s}>{s}</option>)}
                  </select>
                  <span aria-hidden="true">→</span>
                  <select aria-label="Target key column" value={p.matchKey.target_fields[0]} onChange={(e) => p.onKeyChange({ ...p.matchKey!, target_fields: [e.target.value] })}>
                    {p.targetColumns.map((s) => <option key={s}>{s}</option>)}
                  </select>
                </div>
                {p.matchKey.reason && <span className="small muted">{p.matchKey.reason}</span>}
              </>
            ) : (
              <button className="sm" onClick={() => p.onKeyChange({ source_fields: [p.sourceColumns[0]], target_fields: [p.targetColumns[0]] })}>Choose a key</button>
            )}
          </div>

          {focused?.transform?.type === 'value_map' && (
            <div className="card" data-testid="value-panel">
              <span className="small muted">PICKLIST VALUES</span>
              <h2><span className="mono">{focused.source}</span> → {focused.target}</h2>
              {[...Object.keys(focused.transform.params), ...(focused.transform.unmapped_values ?? [])]
                .filter((v, i, a) => a.indexOf(v) === i)
                .map((v) => {
                  const current = (focused.transform!.params as Record<string, string>)[v] ?? '';
                  return (
                    <label key={v} className="row between" style={{ padding: 8, margin: '0 -8px', borderRadius: 8, background: current ? undefined : '#FFF8EC' }}>
                      <span className="mono">{v}</span>
                      <select aria-label={`Target value for ${v}`} value={current} onChange={(e) => update(focused.target, (m) => setValueMap(m, v, e.target.value))}>
                        <option value="">Send rows to rejects</option>
                        {focused.target_samples.map((t) => <option key={t}>{t}</option>)}
                      </select>
                    </label>
                  );
                })}
              <label className="check">
                <input type="checkbox" checked={focused.transform.strict}
                  onChange={(e) => update(focused.target, (m) => ({ ...m, status: 'suggested', transform: { ...m.transform!, strict: e.target.checked } }))} />
                <span>Strict: any value not in this map goes to the rejects file, never passed through</span>
              </label>
            </div>
          )}

          <div className="card">
            <h2>Sign-off</h2>
            <span className="muted" style={{ fontSize: 14 }}>
              {c.suggested > 0 ? `${c.suggested} row${c.suggested > 1 ? 's' : ''} still need a decision.` : !p.matchKey ? 'Choose a match key.' : 'Every row has a decision.'}
            </span>
            <div className="row">
              <button onClick={p.onBack}>Back</button>
              <button className="primary" disabled={blocked} onClick={p.onSignOff}>Freeze &amp; continue</button>
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}
