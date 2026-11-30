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
    themeColor.content = theme === 'dark' ? '#0e131f' : '#f5f6fb';
    toggle?.setAttribute('aria-pressed', String(theme === 'dark'));
    document.dispatchEvent(new Event('matrixlab:themechange'));
  }
  applyTheme();
  systemTheme.addEventListener('change', () => {
    if (!preference) applyTheme();
  });
  document.addEventListener('DOMContentLoaded', () => {
    toggle = document.getElementById('theme-toggle');
    if (!toggle) return;
    toggle.setAttribute('aria-pressed', String(document.documentElement.dataset.theme === 'dark'));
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
