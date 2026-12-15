export interface ColumnProfile {
  name: string;
  fill_rate: number;
  distinct: number;
  unique: boolean;
  samples: string[];
  shape: string;
}

export interface FileMeta {
  file_id: string;
  filename: string;
  rows: number;
  columns: ColumnProfile[];
}

export interface Transform {
  type: string;
  params: Record<string, unknown>;
  strict: boolean;
  label?: string;
  unmapped_values?: string[];
}

export type Decision = 'suggested' | 'approved' | 'rejected';

export interface Mapping {
  source: string | null;
  target: string;
  confidence: number;
  reason: string;
  status: Decision;
  transform: Transform | null;
  source_samples: string[];
  target_samples: string[];
  default?: string | null;
  approved_by?: string | null;
}

export interface MatchKey {
  source_fields: string[];
  target_fields: string[];
  reason?: string;
}

export interface Suggestion {
  mappings: Mapping[];
  key: MatchKey | null;
  unmapped_source: string[];
}

export interface TransformResult {
  job_id: string;
  source_rows: number;
  loaded: number;
  rejected: number;
  load_preview: Record<string, string | null>[];
  rejects: Record<string, string | null>[];
  files: { load: string; rejects: string; mapping: string };
}

export interface FieldMismatch {
  key: string;
  field: string;
  source_value: string | null;
  target_value: string | null;
  expected_value: string | null;
  mismatch_type: string;
}

export interface ValidationSummary {
  source_count: number;
  target_count: number;
  matched_count: number;
  missing_count: number;
  extra_count: number;
  duplicate_count_source: number;
  duplicate_count_target: number;
  mismatch_count: number;
  quality_issue_count: number;
  relationship_issue_count: number;
  passed: boolean;
}

export interface ValidationResult {
  run_id: string;
  config_name: string;
  summary: ValidationSummary;
  field_mismatches: FieldMismatch[];
  missing_records: Record<string, unknown>[];
  extra_records: Record<string, unknown>[];
}

export interface RunResult {
  run_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  result?: ValidationResult | null;
  error_message?: string | null;
}

export interface RunSummary {
  run_id: string;
  config_name: string;
  status: string;
  passed: boolean | null;
  source_count: number;
  target_count: number;
  mismatch_count: number;
  created_at: string;
  completed_at: string | null;
}
