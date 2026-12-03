(() => {
  const root = document.documentElement;
  const preference = matchMedia('(prefers-color-scheme: dark)');
  const control = document.querySelector('[data-theme-control]');
  let choice;
  try { choice = localStorage.getItem('dds-theme'); } catch { /* Standalone file storage can be disabled. */ }
  function paint() {
    const dark = choice === 'dark' || (choice !== 'light' && preference.matches);
    root.dataset.color = dark ? 'dark' : 'light';
    control.textContent = dark ? 'Light mode' : 'Dark mode';
    control.setAttribute('aria-pressed', String(dark));
  }
  control.addEventListener('click', () => {
    choice = root.dataset.color === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('dds-theme', choice); } catch { /* Keep this page's choice. */ }
    paint();
  });
  preference.addEventListener('change', paint);
  paint();
})();
