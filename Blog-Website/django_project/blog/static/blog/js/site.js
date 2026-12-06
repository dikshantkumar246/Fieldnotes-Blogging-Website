(() => {
  const root = document.documentElement;
  const themeToggle = document.querySelector('[data-theme-toggle]');
  const themeColorMeta = document.querySelector('meta[name="theme-color"]');

  const getStoredPreference = (key) => {
    try {
      return window.localStorage.getItem(key);
    } catch (error) {
      console.warn('Browser storage is unavailable; using a temporary preference.', error);
      return null;
    }
  };

  const storePreference = (key, value) => {
    try {
      window.localStorage.setItem(key, value);
    } catch (error) {
      console.warn('Unable to save the preference in browser storage.', error);
    }
  };

  const preferredTheme = getStoredPreference('fieldnotes-theme');
  const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  const initialTheme = preferredTheme === 'light' || preferredTheme === 'dark'
    ? preferredTheme
    : systemPrefersDark ? 'dark' : 'light';

  const setTheme = (theme) => {
    root.dataset.theme = theme;
    if (themeToggle) {
      const nextTheme = theme === 'dark' ? 'light' : 'dark';
      themeToggle.setAttribute('aria-label', `Switch to ${nextTheme} theme`);
      themeToggle.setAttribute('aria-pressed', String(theme === 'dark'));
    }
    if (themeColorMeta) {
      themeColorMeta.content = theme === 'dark' ? '#111915' : '#fbfaf7';
    }
  };

  setTheme(initialTheme);

  if (themeToggle) {
    themeToggle.addEventListener('click', () => {
      const nextTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
      setTheme(nextTheme);
      storePreference('fieldnotes-theme', nextTheme);
    });
  }

  const header = document.querySelector('.site-header');
  const menuButton = document.querySelector('.menu-toggle');
  const navigation = document.querySelector('#primary-navigation');

  if (header && menuButton && navigation) {
    menuButton.addEventListener('click', () => {
      const isExpanded = menuButton.getAttribute('aria-expanded') === 'true';
      menuButton.setAttribute('aria-expanded', String(!isExpanded));
      navigation.classList.toggle('nav-open', !isExpanded);
      header.classList.toggle('header-menu-open', !isExpanded);
    });

    navigation.addEventListener('click', (event) => {
      if (event.target instanceof HTMLAnchorElement) {
        menuButton.setAttribute('aria-expanded', 'false');
        navigation.classList.remove('nav-open');
        header.classList.remove('header-menu-open');
      }
    });
  }

  const content = document.querySelector('#id_content');
  if (content) {
    const count = document.createElement('span');
    count.className = 'word-count';
    count.setAttribute('aria-live', 'polite');
    content.insertAdjacentElement('afterend', count);

    const updateWordCount = () => {
      const words = content.value.trim().split(/\s+/).filter(Boolean).length;
      count.textContent = `${words} ${words === 1 ? 'word' : 'words'} · about ${Math.max(1, Math.ceil(words / 200))} min read`;
    };

    content.addEventListener('input', updateWordCount);
    updateWordCount();
  }

  const articleShell = document.querySelector('.article-shell');
  const fontButtons = document.querySelectorAll('[data-font-adjust]');
  if (articleShell && fontButtons.length) {
    const minFontSize = 17;
    const maxFontSize = 25;
    const storedFontSize = Number.parseInt(getStoredPreference('fieldnotes-reading-size'), 10);
    let fontSize = Number.isFinite(storedFontSize)
      ? Math.min(maxFontSize, Math.max(minFontSize, storedFontSize))
      : 19;

    const updateFontSize = () => {
      articleShell.style.setProperty('--reading-font-size', `${fontSize}px`);
    };

    fontButtons.forEach((button) => {
      button.addEventListener('click', () => {
        const adjustment = Number.parseInt(button.dataset.fontAdjust, 10);
        if (!Number.isFinite(adjustment)) {
          return;
        }
        fontSize = Math.min(maxFontSize, Math.max(minFontSize, fontSize + adjustment));
        updateFontSize();
        storePreference('fieldnotes-reading-size', String(fontSize));
      });
    });
    updateFontSize();
  }

  if (document.querySelector('.article-body')) {
    const progress = document.createElement('div');
    progress.className = 'reading-progress';
    progress.setAttribute('role', 'progressbar');
    progress.setAttribute('aria-label', 'Article reading progress');
    progress.setAttribute('aria-valuemin', '0');
    progress.setAttribute('aria-valuemax', '100');
    document.body.append(progress);

    let ticking = false;
    const updateProgress = () => {
      const scrollable = document.documentElement.scrollHeight - window.innerHeight;
      const value = scrollable > 0 ? Math.min(100, Math.max(0, window.scrollY / scrollable * 100)) : 0;
      progress.style.setProperty('--reading-progress', `${value}%`);
      progress.setAttribute('aria-valuenow', String(Math.round(value)));
      ticking = false;
    };

    window.addEventListener('scroll', () => {
      if (!ticking) {
        window.requestAnimationFrame(updateProgress);
        ticking = true;
      }
    }, { passive: true });
    updateProgress();
  }

  document.querySelectorAll('[data-share-url]').forEach((button) => {
    button.addEventListener('click', async () => {
      const url = button.dataset.shareUrl;
      const title = button.dataset.shareTitle || document.title;
      try {
        if (navigator.share) {
          await navigator.share({ title, url });
        } else if (navigator.clipboard) {
          await navigator.clipboard.writeText(url);
          button.textContent = 'Link copied';
          window.setTimeout(() => {
            button.innerHTML = 'Share story <span aria-hidden="true">↗</span>';
          }, 1800);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') {
          return;
        }
        console.error('Unable to share this story.', error);
      }
    });
  });
})();
