import { describe, expect, it } from 'vitest';
import { approveConfident, canSignOff, decide, groupMismatches, setValueMap, unmappedValues } from './logic';
import type { Mapping } from './types';

const base = (over: Partial<Mapping>): Mapping => ({
  source: 'S', target: 'T', confidence: 0.95, reason: '', status: 'suggested', transform: null,
  source_samples: [], target_samples: [], ...over,
});

describe('approval rules', () => {
  it('blocks sign-off while any row is undecided', () => {
    const ms = [base({ target: 'A', status: 'approved' }), base({ target: 'B' })];
    expect(canSignOff(ms)).toBe(false);
    expect(canSignOff(decide(ms, 'B', 'rejected', 'qa'))).toBe(true);
  });

  it('records who approved', () => {
    const [m] = decide([base({})], 'T', 'approved', 'Soma');
    expect(m.approved_by).toBe('Soma');
  });

  it('bulk approve skips low confidence and unresolved picklists', () => {
    const ms = approveConfident(
      [
        base({ target: 'hi' }),
        base({ target: 'lo', confidence: 0.6 }),
        base({ target: 'pick', transform: { type: 'value_map', params: { A: 'Active' }, strict: true, unmapped_values: ['X'] } }),
        base({ target: 'none', source: null }),
      ],
      0.9,
      'qa',
    );
    expect(ms.map((m) => m.status)).toEqual(['approved', 'suggested', 'suggested', 'suggested']);
  });
});

describe('value maps', () => {
  it('mapping a value clears it from unmapped and asks for re-approval', () => {
    const m = base({ status: 'approved', transform: { type: 'value_map', params: { A: 'Active' }, strict: true, unmapped_values: ['X'] } });
    const next = setValueMap(m, 'X', 'Suspended');
    expect(unmappedValues(next.transform)).toEqual([]);
    expect(next.status).toBe('suggested');
    expect(next.transform?.label).toBe('Value map · 2 of 2 values matched');
  });
});

describe('mismatch grouping', () => {
  it('groups by field and type, biggest first', () => {
    const mk = (field: string, type: string) => ({ key: 'k', field, source_value: 'a', target_value: 'b', expected_value: 'a', mismatch_type: type });
    const g = groupMismatches([mk('Email', 'value_mismatch'), mk('City', 'value_mismatch'), mk('Email', 'value_mismatch')]);
    expect(g[0]).toMatchObject({ field: 'Email', count: 2 });
    expect(g).toHaveLength(2);
  });
});
