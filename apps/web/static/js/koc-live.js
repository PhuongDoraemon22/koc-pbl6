import { api, icons } from './ui.js';

export function updateKocSection(slot, markup) {
  if (!slot || slot.kocMarkup === markup) return;
  slot.innerHTML = markup;
  slot.kocMarkup = markup;
  icons();
}

// Only read runs with a saved ID. Never dispatch created/starting jobs here.
export async function refreshRunningJobs(items, skipId, cursor = 0) {
  const running = items.filter(
    (job) => job.status === 'running' && job.run_id && job.id !== skipId,
  );
  const count = Math.min(2, running.length);
  const due = Array.from(
    { length: count },
    (_, i) => running[(cursor + i) % running.length],
  );
  const results = await Promise.allSettled(
    due.map((job) =>
      api(`/api/v1/operations/koc-scans/${job.id}/refresh`, { method: 'POST' }),
    ),
  );
  const updated = new Map();
  results.forEach((result, i) => {
    if (result.status === 'fulfilled') updated.set(due[i].id, result.value);
  });
  return {
    items: items.map((job) => updated.get(job.id) || job),
    cursor: running.length ? (cursor + count) % running.length : 0,
    ok: results.every((result) => result.status === 'fulfilled'),
  };
}
