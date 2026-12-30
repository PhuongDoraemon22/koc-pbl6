// A fixed collection of original, locally served artwork. Order is versioned.
export const coverArt = [
  ['garden', 'light', 'classic'],
  ['atelier', 'dark', 'modern'],
  ['ribbon', 'light', 'editorial'],
  ['stilllife', 'dark', 'poem'],
  ['terrace', 'light', 'classic'],
  ['tide', 'dark', 'poem'],
  ['nocturne', 'light', 'classic'],
  ['orchard', 'dark', 'editorial'],
  ['paperbloom', 'dark', 'editorial'],
  ['mobile', 'dark', 'modern'],
  ['dune', 'dark', 'poem'],
  ['aurora', 'light', 'modern'],
  ['mosaic', 'dark', 'modern'],
  ['meadow', 'light', 'poem'],
  ['coral', 'light', 'editorial'],
  ['prism', 'dark', 'modern'],
];
const artByKey = new Map(coverArt.map((art) => [art[0], art]));
const collections = new Map();

function hash(value) {
  let result = 2166136261;
  for (const ch of value)
    result = Math.imul(result ^ ch.charCodeAt(0), 16777619);
  return result >>> 0;
}

// Keep existing assignments; use an unclaimed artwork before reusing any image.
// Sorted IDs make the initial allocation independent of API/display order.
export function allocateCoverArt(rows, previous = new Map()) {
  const assigned = new Map(
    [...previous].filter(
      ([id, key]) => typeof id === 'string' && artByKey.has(key),
    ),
  );
  const usage = new Map(coverArt.map(([key]) => [key, 0]));
  for (const key of assigned.values()) usage.set(key, usage.get(key) + 1);
  const ids = [...new Set(rows.map((row) => row.id))].sort();
  for (const id of ids) {
    if (assigned.has(id)) continue;
    const start = hash(id) % coverArt.length;
    const candidates = coverArt.map(
      (_, i) => coverArt[(start + i) % coverArt.length],
    );
    const leastUsed = Math.min(...usage.values());
    const [key] = candidates.find(([key]) => usage.get(key) === leastUsed);
    assigned.set(id, key);
    usage.set(key, usage.get(key) + 1);
  }
  return assigned;
}

// Over larger catalogues, still keep every image on the visible 12-book shelf unique.
export function visibleCoverArt(rows, assigned) {
  const selected = new Map();
  const used = new Set();
  const ids = [...new Set(rows.map((row) => row.id))].sort();
  for (const id of ids) {
    const key = assigned.get(id);
    if (artByKey.has(key) && !used.has(key)) {
      selected.set(id, artByKey.get(key));
      used.add(key);
    }
  }
  for (const id of ids) {
    if (selected.has(id)) continue;
    const start = hash(id) % coverArt.length;
    const candidates = coverArt.map(
      (_, i) => coverArt[(start + i) % coverArt.length],
    );
    const art = candidates.find(([key]) => !used.has(key)) || candidates[0];
    selected.set(id, art);
    used.add(art[0]);
  }
  return selected;
}

export function campaignCoverArt(rows, { collection, catalog = [] } = {}) {
  const scope = collection || 'preview';
  const storageKey = `koc-campaign-cover-art:v1:${scope}`;
  let assigned = collections.get(scope);
  if (!assigned) {
    assigned = new Map();
    if (collection) {
      try {
        const saved = JSON.parse(localStorage.getItem(storageKey) || '[]');
        if (Array.isArray(saved))
          assigned = new Map(
            saved.filter((entry) => Array.isArray(entry) && entry.length === 2),
          );
      } catch {
        // Storage can be disabled or contain an older/invalid value.
      }
    }
  }
  const updated = allocateCoverArt([...catalog, ...rows], assigned);
  collections.set(scope, updated);
  if (collection && (updated.size !== assigned.size || !assigned.size)) {
    try {
      localStorage.setItem(storageKey, JSON.stringify([...updated]));
    } catch {
      // The in-memory collection still keeps navigation consistent.
    }
  }
  return visibleCoverArt(rows, updated);
}
