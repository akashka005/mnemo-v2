import type { CKEState, EntityCategory, ServiceStatus } from '../types/mnemo';

export const CKE_META: Record<
  CKEState,
  {
    label: string;
    glyph: string;
    color: string;
    softBg: string;
    description: string;
  }
> = {
  novel: {
    label: 'Novel',
    glyph: '◆',
    color: '#477BCB',
    softBg: '#EEF3FB',
    description: 'New structured proposition with no prior equivalent in active memory.',
  },
  reinforcing: {
    label: 'Reinforcing',
    glyph: '▲',
    color: '#26966D',
    softBg: '#EBF6F1',
    description: 'Corroborates an existing active fact and strengthens provenance.',
  },
  superseding: {
    label: 'Superseding',
    glyph: '⇄',
    color: '#C28B36',
    softBg: '#F9F3E8',
    description: 'Replaces an older valid-time proposition while preserving history.',
  },
  contested: {
    label: 'Contested',
    glyph: '✕',
    color: '#C45C62',
    softBg: '#FAF0F1',
    description: 'Conflicting claim quarantined pending evidence audit or resolution.',
  },
};

export const ENTITY_CATEGORY_COLORS: Record<EntityCategory, string> = {
  Model: '#315EBD',
  Organization: '#3D5A80',
  Person: '#5E6C84',
  Protocol: '#26966D',
  Dataset: '#7E65A3',
  Metric: '#C28B36',
  Location: '#547AA5',
};

export const SERVICE_STATUS_META: Record<
  ServiceStatus,
  { label: string; glyph: string; color: string }
> = {
  online: { label: 'Online', glyph: '●', color: '#26966D' },
  degraded: { label: 'Degraded', glyph: '◐', color: '#C28B36' },
  offline: { label: 'Offline', glyph: '○', color: '#C45C62' },
  unknown: { label: 'Unknown', glyph: '◌', color: '#626B78' },
};

export function formatUtcTimestamp(iso: string | null | undefined): string {
  if (!iso) return 'Present';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.toISOString().slice(0, 10)} ${d.toISOString().slice(11, 16)} UTC`;
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return 'Open';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().slice(0, 10);
}

export function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function downloadTextFile(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}

export function toCsv(rows: Array<Record<string, string | number | boolean | null | undefined>>): string {
  if (rows.length === 0) return '';
  const headers = Object.keys(rows[0]);
  const escapeCell = (val: unknown): string => {
    const str = val === null || val === undefined ? '' : String(val);
    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };
  return [
    headers.join(','),
    ...rows.map((row) => headers.map((h) => escapeCell(row[h])).join(',')),
  ].join('\n');
}
