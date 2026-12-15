// Pure helpers — unit tested in logic.test.ts.
import type { FieldMismatch, Mapping, Transform } from './types';

export function counts(mappings: Mapping[]) {
  return {
    all: mappings.length,
    suggested: mappings.filter((m) => m.status === 'suggested').length,
    approved: mappings.filter((m) => m.status === 'approved').length,
    rejected: mappings.filter((m) => m.status === 'rejected').length,
  };
}

/** Sign-off is only allowed once a person decided every row. */
export function canSignOff(mappings: Mapping[]): boolean {
  return mappings.length > 0 && mappings.every((m) => m.status !== 'suggested') && mappings.some((m) => m.status === 'approved');
}

export function decide(mappings: Mapping[], target: string, status: Mapping['status'], reviewer: string): Mapping[] {
  return mappings.map((m) =>
    m.target === target ? { ...m, status, approved_by: status === 'approved' ? reviewer : null } : m,
  );
}

/** Bulk approve only high-confidence rows that need no unresolved picklist values. */
export function approveConfident(mappings: Mapping[], threshold: number, reviewer: string): Mapping[] {
  return mappings.map((m) =>
    m.status === 'suggested' && m.source && m.confidence >= threshold && !unmappedValues(m.transform).length
      ? { ...m, status: 'approved', approved_by: reviewer }
      : m,
  );
}

export function unmappedValues(t: Transform | null): string[] {
  if (!t || t.type !== 'value_map') return [];
  const mapped = t.params as Record<string, string>;
  return (t.unmapped_values ?? []).filter((v) => !mapped[v]);
}

export function setValueMap(m: Mapping, sourceValue: string, targetValue: string): Mapping {
  if (!m.transform) return m;
  const params = { ...(m.transform.params as Record<string, string>) };
  if (targetValue) params[sourceValue] = targetValue;
  else delete params[sourceValue];
  const all = [...Object.keys(m.transform.params), ...(m.transform.unmapped_values ?? [])];
  const uniq = Array.from(new Set(all));
  return {
    ...m,
    status: m.status === 'approved' ? 'suggested' : m.status, // edits need re-approval
    transform: {
      ...m.transform,
      params,
      unmapped_values: uniq.filter((v) => !params[v]),
      label: `Value map · ${Object.keys(params).length} of ${uniq.length} values matched`,
    },
  };
}

export interface MismatchGroup {
  field: string;
  type: string;
  count: number;
  examples: FieldMismatch[];
}

export function groupMismatches(items: FieldMismatch[], maxExamples = 3): MismatchGroup[] {
  const groups = new Map<string, MismatchGroup>();
  for (const m of items) {
    const k = `${m.field}\u0000${m.mismatch_type}`;
    const g = groups.get(k) ?? { field: m.field, type: m.mismatch_type, count: 0, examples: [] };
    g.count += 1;
    if (g.examples.length < maxExamples) g.examples.push(m);
    groups.set(k, g);
  }
  return [...groups.values()].sort((a, b) => b.count - a.count);
}

export function mismatchLabel(type: string): string {
  return (
    {
      value_mismatch: 'Different value',
      null_mismatch: 'Value missing on one side',
      transform_failed: 'Rule could not convert value',
      type_mismatch: 'Different type',
    } as Record<string, string>
  )[type] ?? type;
}

export function pct(n: number): string {
  return `${Math.round(n * 100)}%`;
}

export function fmt(n: number): string {
  return n.toLocaleString('en-IN');
}
