const tabs = [...document.querySelectorAll('.experiment-tabs [role="tab"]')];

function selectTab(next, updateUrl = false) {
  for (const tab of tabs) {
    const active = tab === next;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById(tab.getAttribute('aria-controls')).hidden = !active;
  }
  if (updateUrl) {
    const hash = next.id === 'heat-tab' ? '#heat-lab' : '#linear-lab';
    history.replaceState(null, '', hash);
  }
  document.dispatchEvent(new CustomEvent('matrixlab:experimentchange', {detail: next.id}));
}

function selectFromUrl() {
  const hash = location.hash;
  selectTab(hash === '#linear-lab' || hash === '#linear-panel' ? tabs[1] : tabs[0]);
}

tabs.forEach((tab, index) => {
  tab.addEventListener('click', () => selectTab(tab, true));
  tab.addEventListener('keydown', event => {
    const indices = { ArrowLeft: 1 - index, ArrowRight: 1 - index, Home: 0, End: 1 };
    if (!Object.hasOwn(indices, event.key)) return;
    event.preventDefault();
    const next = tabs[indices[event.key]];
    selectTab(next, true);
    next.focus();
  });
});
window.addEventListener('hashchange', selectFromUrl);
selectFromUrl();

const downloads = document.querySelector('.lab-download');
downloads.addEventListener('click', event => {
  if (event.target.closest('button')) downloads.open = false;
});
downloads.addEventListener('keydown', event => {
  if (event.key === 'Escape' && downloads.open) {
    downloads.open = false;
    downloads.querySelector('summary').focus();
  }
});
