import type { FileMeta, Mapping, MatchKey, RunResult, RunSummary, Suggestion, TransformResult } from './types';

const BASE = '/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

export const api = {
  upload(file: File): Promise<FileMeta> {
    const form = new FormData();
    form.append('file', file);
    return request('/files', { method: 'POST', body: form });
  },
  suggest(sourceId: string, targetId: string): Promise<Suggestion> {
    return request('/mappings/suggest', json({ source_file_id: sourceId, target_file_id: targetId }));
  },
  transform(sourceId: string, mappings: Mapping[], required: string[], objectName: string): Promise<TransformResult> {
    return request('/transform', json({ source_file_id: sourceId, mappings, required, object_name: objectName }));
  },
  validate(name: string, sourceId: string, targetId: string, key: MatchKey, mappings: Mapping[]): Promise<{ run_id: string }> {
    return request(
      '/validate/mapping',
      json({ name, source_file_id: sourceId, target_file_id: targetId, key, mappings }),
    );
  },
  result(runId: string): Promise<RunResult> {
    return request(`/runs/${runId}/result`);
  },
  runs(): Promise<RunSummary[]> {
    return request('/runs?limit=50');
  },
  outputUrl(jobId: string, name: string): string {
    return `${BASE}/outputs/${jobId}/${encodeURIComponent(name)}`;
  },
};

export async function pollResult(runId: string, onTick?: (r: RunResult) => void, intervalMs = 400, maxTries = 300): Promise<RunResult> {
  for (let i = 0; i < maxTries; i++) {
    const r = await api.result(runId);
    onTick?.(r);
    if (r.status === 'completed' || r.status === 'failed') return r;
    await new Promise((ok) => setTimeout(ok, intervalMs));
  }
  throw new Error('Validation is taking too long. Check the Overview page later.');
}
