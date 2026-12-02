(() => {
  const storageKey = 'matrixlab-theme';
  const systemTheme = window.matchMedia('(prefers-color-scheme: dark)');
  const themeColor = document.querySelector('meta[name="theme-color"]');
  let preference;
  try {
    preference = localStorage.getItem(storageKey);
  } catch {
    // The theme still works for this session if storage is unavailable.
  }
  if (preference !== 'light' && preference !== 'dark') preference = null;

  let toggle;
  function applyTheme() {
    const theme = preference ?? (systemTheme.matches ? 'dark' : 'light');
    document.documentElement.dataset.theme = theme;
    if (themeColor) themeColor.content = theme === 'dark' ? '#0e131f' : '#f5f6fb';
    toggle?.setAttribute('aria-checked', String(theme === 'dark'));
    document.dispatchEvent(new Event('matrixlab:themechange'));
  }
  applyTheme();
  systemTheme.addEventListener('change', () => {
    if (!preference) applyTheme();
  });
  document.addEventListener('DOMContentLoaded', () => {
    toggle = document.getElementById('theme-toggle');
    if (!toggle) return;
    toggle.innerHTML = `<span class="theme-track" aria-hidden="true">
      <svg class="theme-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>
      <svg class="theme-moon" viewBox="0 0 24 24"><path d="M20.8 14a9 9 0 0 1-10.9-10.9A9 9 0 1 0 20.8 14Z"/></svg>
      <span class="theme-thumb"></span>
    </span>`;
    toggle.setAttribute('aria-checked', String(document.documentElement.dataset.theme === 'dark'));
    toggle.addEventListener('click', () => {
      preference = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      try {
        localStorage.setItem(storageKey, preference);
      } catch {
        // Keep the selection in memory.
      }
      applyTheme();
    });
  });
})();
