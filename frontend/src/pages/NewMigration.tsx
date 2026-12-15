import { useState } from 'react';
import { api, pollResult } from '../api';
import UploadBox from '../components/UploadBox';
import MappingStep from '../components/MappingStep';
import TransformStep from '../components/TransformStep';
import ResultsView from '../components/ResultsView';
import type { FileMeta, Mapping, MatchKey, RunResult, Suggestion } from '../types';

const STEPS = ['Sources', 'Mapping', 'Transform', 'Validate'] as const;

export default function NewMigration({ reviewer }: { reviewer: string }) {
  const [step, setStep] = useState(0);
  const [objectName, setObjectName] = useState('Contact');
  const [source, setSource] = useState<FileMeta | null>(null);
  const [target, setTarget] = useState<FileMeta | null>(null);
  const [mappings, setMappings] = useState<Mapping[]>([]);
  const [key, setKey] = useState<MatchKey | null>(null);
  const [unmappedSource, setUnmappedSource] = useState<string[]>([]);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [run, setRun] = useState<RunResult | null>(null);

  async function suggest() {
    if (!source || !target) return;
    setBusy('Suggesting mappings…');
    setError('');
    try {
      const s: Suggestion = await api.suggest(source.file_id, target.file_id);
      setMappings(s.mappings);
      setKey(s.key);
      setUnmappedSource(s.unmapped_source);
      setStep(1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  }

  async function validate() {
    if (!source || !target || !key) return;
    setBusy('Reconciling source and target…');
    setError('');
    setRun(null);
    try {
      const { run_id } = await api.validate(objectName, source.file_id, target.file_id, key, mappings);
      const r = await pollResult(run_id, setRun);
      setRun(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  }

  return (
    <>
      <header className="row between" style={{ alignItems: 'flex-end' }}>
        <div className="stack">
          <h1>New migration</h1>
          <p className="muted" style={{ margin: 0 }}>The tool suggests. You approve. Only approved rules are used.</p>
        </div>
        <label className="stack" style={{ gap: 4, fontSize: 13, color: 'var(--muted)' }}>
          Salesforce object
          <input type="text" value={objectName} onChange={(e) => setObjectName(e.target.value)} disabled={step > 0} />
        </label>
      </header>

      <ol className="steps" aria-label="Progress">
        {STEPS.map((s, i) => (
          <li key={s} className={i === step ? 'current' : i < step ? 'done' : ''} aria-current={i === step ? 'step' : undefined}>
            <span className="num">{i < step ? '✓' : i + 1}</span>
            {s}
          </li>
        ))}
      </ol>

      {error && <div className="notice bad" role="alert">{error}</div>}
      {busy && <div className="notice info" role="status">{busy}</div>}

      {step === 0 && (
        <section className="stack" style={{ gap: 16 }}>
          <div className="grid-cards">
            <UploadBox
              title="Old system export"
              hint="CSV or Excel from the old org, Drupal, or a spreadsheet."
              testId="source-upload"
              meta={source}
              onUploaded={setSource}
              onError={setError}
            />
            <UploadBox
              title="New org export"
              hint="CSV or Excel exported from the new org (Data Loader, Workbench, report). Its columns are the target fields."
              testId="target-upload"
              meta={target}
              onUploaded={setTarget}
              onError={setError}
            />
          </div>
          <div className="row">
            <button className="primary" disabled={!source || !target || !!busy} onClick={suggest}>
              Suggest mapping
            </button>
            {(!source || !target) && <span className="small muted">Upload both files to continue.</span>}
          </div>
        </section>
      )}

      {step === 1 && source && target && (
        <MappingStep
          reviewer={reviewer}
          mappings={mappings}
          onChange={setMappings}
          sourceColumns={source.columns.map((c) => c.name)}
          targetColumns={target.columns.map((c) => c.name)}
          matchKey={key}
          onKeyChange={setKey}
          unmappedSource={unmappedSource}
          onBack={() => setStep(0)}
          onSignOff={() => setStep(2)}
        />
      )}

      {step === 2 && source && (
        <TransformStep
          sourceId={source.file_id}
          objectName={objectName}
          mappings={mappings}
          onBack={() => setStep(1)}
          onNext={() => setStep(3)}
        />
      )}

      {step === 3 && (
        <section className="stack" style={{ gap: 16 }}>
          {!run && (
            <div className="card">
              <h2>Reconcile</h2>
              <p className="muted" style={{ margin: 0 }}>
                Compares every record in <span className="mono">{source?.filename}</span> with{' '}
                <span className="mono">{target?.filename}</span>, matched on{' '}
                <span className="mono">{key?.source_fields.join(' + ')}</span> → <span className="mono">{key?.target_fields.join(' + ')}</span>,
                applying the approved rules.
              </p>
              <div className="row">
                <button onClick={() => setStep(2)}>Back</button>
                <button className="primary" onClick={validate} disabled={!!busy}>Run validation</button>
              </div>
            </div>
          )}
          {run && <ResultsView run={run} />}
          {run && (
            <div className="row">
              <button onClick={() => { setRun(null); setStep(1); }}>Adjust mapping</button>
              <button onClick={validate} disabled={!!busy}>Re-run</button>
              <a className="btn" href="#/">Back to overview</a>
            </div>
          )}
        </section>
      )}
    </>
  );
}
