/* Presentation only: themes, responsive navigation and toolbar labels. */
(() => {
  const root = document.documentElement;
  const validThemes = ['light', 'forest', 'dark'];
  try {
    const saved = localStorage.getItem('koc-theme');
    if (validThemes.includes(saved)) root.dataset.theme = saved;
  } catch {}
  function syncThemes() {
    document.querySelectorAll('button[data-theme]').forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.theme === root.dataset.theme));
    });
  }
  syncThemes();
  new MutationObserver(syncThemes).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  const sidebar = document.querySelector('#studio-sidebar');
  const scrim = document.querySelector('[data-clay-close-menu]');
  const toggle = document.querySelector('[data-clay-menu]');
  const narrow = window.matchMedia('(max-width: 1000px)');
  function closeMenu(returnFocus = false) {
    sidebar?.classList.remove('is-open');
    toggle?.setAttribute('aria-expanded', 'false');
    if (scrim) scrim.hidden = true;
    document.body.classList.remove('clay-menu-open');
    if (returnFocus) toggle?.focus();
  }
  document.addEventListener('click', (event) => {
    const shortcut = event.target.closest('[data-clay-view]');
    if (shortcut) document.querySelector(`.workspace-nav [data-view="${shortcut.dataset.clayView}"]`)?.click();
    const theme = event.target.closest('button[data-theme]');
    if (theme && validThemes.includes(theme.dataset.theme)) {
      root.dataset.theme = theme.dataset.theme;
      try { localStorage.setItem('koc-theme', theme.dataset.theme); } catch {}
    }
    if (event.target.closest('[data-clay-menu]') && sidebar) {
      const open = sidebar.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded', String(open));
      scrim.hidden = !open;
      document.body.classList.toggle('clay-menu-open', open);
      if (open) sidebar.querySelector('a')?.focus();
    } else if (event.target.closest('[data-clay-close-menu]')) closeMenu(true);
    else if (narrow.matches && event.target.closest('#studio-sidebar a, #studio-sidebar [data-studio-tools]')) closeMenu();
  });
  document.addEventListener('keydown', (event) => {
    const account = document.querySelector('#studio-account');
    if (event.key === 'Escape' && account?.open) {
      account.open = false;
      account.querySelector('summary')?.focus();
    }
    const roleSidebar = document.querySelector('#sidebar.open');
    if (event.key === 'Escape' && roleSidebar) {
      roleSidebar.classList.remove('open');
      const roleToggle = document.querySelector('#menu-toggle');
      roleToggle?.setAttribute('aria-expanded', 'false');
      roleToggle?.focus();
    }
    if (event.key === 'Escape' && sidebar?.classList.contains('is-open')) closeMenu(true);
    if (event.key === 'Tab' && sidebar?.classList.contains('is-open')) {
      const items = [...sidebar.querySelectorAll('a, button:not(:disabled)')].filter((item) => item.getClientRects().length);
      const first = items[0], last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    }
    if (event.key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey &&
        !event.target.closest('input, textarea, select, [contenteditable="true"]') &&
        !document.querySelector('dialog[open]')) {
      const search = document.querySelector('.clay-search-trigger');
      if (search) { event.preventDefault(); search.click(); }
    }
  });
  narrow.addEventListener('change', () => closeMenu());
  window.addEventListener('hashchange', () => closeMenu());
  window.addEventListener('storage', (event) => {
    if (event.key === 'koc-theme' && validThemes.includes(event.newValue)) root.dataset.theme = event.newValue;
  });
})();
