// Understood-chips logic for the Ask screen. Pure, no React; tested in understood.test.ts.
import type { Understood } from '../../api/types';

export interface Chip {
  field: string;
  text: string;
  changed: boolean;
}

/** Build the chip list: metric, each filter, period, comparison — in that order. */
export function chipsOf(u: Understood): Chip[] {
  const changed = new Set(u.changed);
  const chips: Chip[] = [];
  chips.push({ field: 'metric', text: u.metric.label, changed: changed.has('metric') });
  for (const [key, value] of Object.entries(u.filters)) {
    chips.push({ field: key, text: value, changed: changed.has(key) });
  }
  chips.push({ field: 'period', text: u.period.label, changed: changed.has('period') });
  chips.push({ field: 'compare', text: u.compare, changed: changed.has('compare') });
  return chips;
}

/** Return a new Understood with one field edited. Leaves the original unchanged. */
export function editUnderstood(u: Understood, field: string, value: string): Understood {
  const trimmed = value.trim();
  // Empty or unchanged → no edit.
  if (!trimmed) return u;

  if (field === 'metric') {
    if (trimmed === u.metric.label) return u;
    return markChanged({ ...u, metric: { ...u.metric, label: trimmed } }, field);
  }
  if (field === 'period') {
    if (trimmed === u.period.label) return u;
    return markChanged({ ...u, period: { ...u.period, label: trimmed } }, field);
  }
  if (field === 'compare') {
    if (trimmed === u.compare) return u;
    return markChanged({ ...u, compare: trimmed }, field);
  }
  // Everything else is a filter.
  const current = u.filters[field];
  if (trimmed === current) return u;
  return markChanged({ ...u, filters: { ...u.filters, [field]: trimmed } }, field);
}

function markChanged(u: Understood, field: string): Understood {
  if (u.changed.includes(field)) return u;
  return { ...u, changed: [...u.changed, field] };
}
