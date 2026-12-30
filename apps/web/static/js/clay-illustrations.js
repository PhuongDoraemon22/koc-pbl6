const scenes = new Set([
  'datasets',
  'creators',
  'campaigns',
  'reports',
  'content',
  'teamwork',
]);

// Decorative artwork only; never a creator portrait or a data visualization.
export function clayIllustration(scene) {
  if (!scenes.has(scene)) return '';
  const path = `/static/images/clay-scenes/${scene}-v1`;
  return `<picture class="clay-illustration" data-clay-scene="${scene}" aria-hidden="true"><source srcset="${path}.webp" type="image/webp"><img src="${path}.png" alt="" width="512" height="512" decoding="async"></picture>`;
}
