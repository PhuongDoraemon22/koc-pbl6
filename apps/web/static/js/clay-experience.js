/* Local visual preferences and decorative interactions. No network or business writes. */
(() => {
  const root = document.documentElement;
  const valid = ['woman', 'man'];
  let preferred = '';
  try { preferred = localStorage.getItem('koc-web-character') || ''; } catch {}
  function syncCharacter() {
    const selected = valid.includes(preferred) ? preferred : root.dataset.theme === 'dark' ? 'man' : 'woman';
    root.dataset.character = selected;
    document.querySelectorAll('button[data-character]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.character === selected));
    });
  }
  syncCharacter();
  new MutationObserver(syncCharacter).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  document.addEventListener('click', event => {
    const choice = event.target.closest('button[data-character]');
    if (choice && valid.includes(choice.dataset.character)) {
      preferred = choice.dataset.character;
      try { localStorage.setItem('koc-web-character', preferred); } catch {}
      syncCharacter();
    }
  });
  window.addEventListener('storage', event => {
    if (event.key === 'koc-web-character') { preferred = event.newValue || ''; syncCharacter(); }
  });

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const showcase = document.querySelector('.clay-auth-showcase');
  if (showcase) {
    showcase.addEventListener('pointermove', event => {
      if (reduced.matches || event.pointerType === 'touch') return;
      const box = showcase.getBoundingClientRect();
      showcase.style.setProperty('--cast-x', `${((event.clientX - box.left) / box.width - .5) * 12}px`);
      showcase.style.setProperty('--cast-y', `${((event.clientY - box.top) / box.height - .5) * 8}px`);
    });
    const reset = () => { showcase.style.setProperty('--cast-x', '0px'); showcase.style.setProperty('--cast-y', '0px'); };
    showcase.addEventListener('pointerleave', reset);
    reduced.addEventListener('change', reset);
  }

  const dialog = document.querySelector('#clay-surprise-dialog');
  if (!dialog) return;
  const trigger = document.querySelector('[data-clay-surprise]');
  const ideas = [
    'Nếu sản phẩm biết nói, điều đầu tiên nó muốn kể là gì?',
    'Thử quay năm giây đầu chỉ bằng hình ảnh. Để khán giả tự đoán câu chuyện.',
    'Một ngày bình thường, một chi tiết khác thường. Bắt đầu câu chuyện từ đó nhé.',
    'Cùng một ý tưởng, kể bằng ba góc nhìn: người dùng, người làm và người quan sát.',
    'Đưa một khoảnh khắc hậu trường vào câu chuyện. Chất riêng thường nằm ở điều tự nhiên nhất.',
    'Đổi một thông số khó nhớ thành một tình huống thật dễ hình dung.',
    'Hỏi cả đội: điều nhỏ nào hôm nay khiến mọi người mỉm cười?',
  ];
  let last = -1;
  let burstTimer;
  function surprise() {
    const next = (last + 1 + Math.floor(Math.random() * (ideas.length - 1))) % ideas.length;
    last = next;
    dialog.querySelector('[data-surprise-idea]').textContent = ideas[next];
    dialog.querySelector('.clay-surprise-art').classList.remove('is-surprising');
    requestAnimationFrame(() => dialog.querySelector('.clay-surprise-art').classList.add('is-surprising'));
    if (reduced.matches) return;
    dialog.querySelector('.clay-confetti')?.remove();
    const burst = document.createElement('div');
    burst.className = 'clay-confetti';
    burst.setAttribute('aria-hidden', 'true');
    for (let i = 0; i < 24; i++) {
      const piece = document.createElement('span');
      piece.textContent = i % 3 === 0 ? '✦' : '●';
      piece.style.setProperty('--piece-x', `${(i / 23 - .5) * 450}px`);
      piece.style.setProperty('--piece-y', `${-60 - Math.random() * 230}px`);
      piece.style.setProperty('--piece-rotation', `${i * 31}deg`);
      piece.style.setProperty('--piece-delay', `${i % 6 * 25}ms`);
      piece.style.setProperty('--piece-color', ['#c5a1e8', '#e8aaaf', '#eed28c', '#a8c7af'][i % 4]);
      burst.append(piece);
    }
    dialog.append(burst);
    clearTimeout(burstTimer);
    burstTimer = setTimeout(() => burst.remove(), 1800);
  }
  trigger.addEventListener('click', () => { dialog.showModal(); surprise(); });
  dialog.querySelector('[data-surprise-shuffle]').addEventListener('click', surprise);
  dialog.querySelector('[data-surprise-workshop]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { clearTimeout(burstTimer); dialog.querySelector('.clay-confetti')?.remove(); trigger.focus({ preventScroll: true }); });
})();
