(() => {
  const deviceTheme = matchMedia('(prefers-color-scheme: dark)');
  const themeKey = 'living-library-theme';
  const themeButtons = [...document.querySelectorAll('[data-theme-toggle]')];
  let themeSaved = false;
  function savedTheme() {
    try {
      const saved = localStorage.getItem(themeKey);
      return saved === 'light' || saved === 'dark' ? saved : null;
    } catch { return null; }
  }
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    themeButtons.forEach(button => {
      const label = theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode';
      button.setAttribute('aria-pressed', String(theme === 'dark'));
      button.setAttribute('aria-label', label); button.title = label;
    });
    window.dispatchEvent(new CustomEvent('site-theme-change', { detail: { theme } }));
  }
  themeSaved = savedTheme() !== null;
  applyTheme(document.documentElement.dataset.theme || (deviceTheme.matches ? 'dark' : 'light'));
  themeButtons.forEach(button => button.addEventListener('click', () => {
    themeSaved = true;
    const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    applyTheme(theme);
    try { localStorage.setItem(themeKey, theme); } catch { /* The device remains the fallback on reload. */ }
  }));
  deviceTheme.addEventListener('change', event => { if (!themeSaved) applyTheme(event.matches ? 'dark' : 'light'); });
  window.addEventListener('storage', event => {
    if (event.key !== themeKey && event.key !== null) return;
    const saved = savedTheme(); themeSaved = saved !== null;
    applyTheme(saved || (deviceTheme.matches ? 'dark' : 'light'));
  });
  window.addEventListener('pageshow', event => {
    if (!event.persisted) return;
    const saved = savedTheme(); themeSaved = saved !== null;
    applyTheme(saved || (deviceTheme.matches ? 'dark' : 'light'));
  });

  const storySearch = document.getElementById('story-search');
  if (storySearch) {
    const cards = [...document.querySelectorAll('[data-story-card]')];
    const results = document.getElementById('story-results');
    const empty = document.getElementById('story-empty');
    const promptDialog = document.getElementById('prompt-dialog');
    if (promptDialog && typeof promptDialog.showModal === 'function') {
      const promptText = document.getElementById('prompt-dialog-text');
      cards.forEach(card => {
        const button = card.querySelector('.prompt-toggle');
        button.hidden = false;
        button.addEventListener('click', () => {
          const storyLink = card.querySelector('h2 a');
          document.getElementById('prompt-dialog-title').textContent = storyLink.textContent;
          document.getElementById('prompt-dialog-meta').textContent = card.querySelector('.eyebrow').textContent;
          promptText.textContent = card.querySelector('.story-prompt').textContent;
          document.getElementById('prompt-dialog-reader').href = storyLink.href;
          promptDialog.showModal();
          promptText.scrollTop = 0;
        });
      });
      document.getElementById('story-grid').classList.add('has-prompt-dialog');
      promptDialog.addEventListener('click', event => {
        if (event.target !== promptDialog) return;
        const bounds = promptDialog.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right ||
            event.clientY < bounds.top || event.clientY > bounds.bottom) promptDialog.close();
      });
    }
    const params = new URLSearchParams(location.search);
    storySearch.value = params.get('q') || '';
    function filterStories() {
      const query = storySearch.value.trim().toLocaleLowerCase();
      let visible = 0;
      cards.forEach(card => {
        const show = card.dataset.search.includes(query);
        card.hidden = !show;
        if (show) visible += 1;
      });
      results.textContent = `${visible} ${visible === 1 ? 'story' : 'stories'}`;
      empty.hidden = visible !== 0;
    }
    storySearch.addEventListener('input', () => {
      filterStories();
      const query = storySearch.value.trim();
      const search = query ? '?' + new URLSearchParams({ q: query }) : '';
      history.replaceState(null, '', location.pathname + search);
    });
    filterStories();
  }
})();
