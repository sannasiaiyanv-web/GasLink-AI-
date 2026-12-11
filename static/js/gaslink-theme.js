/* GasLink AI light/dark theme switch. No dependencies; does not modify Django data. */
(function () {
  'use strict';
  const KEY = 'gaslink-ai-theme';
  const root = document.documentElement;
  let current = 'dark'; // Preserve the existing website appearance by default.
  try {
    const saved = window.localStorage.getItem(KEY);
    if (saved === 'light' || saved === 'dark') current = saved;
  } catch (_) {
    // The toggle still works when browser storage is disabled.
  }

  function setTheme(theme, persist) {
    current = theme === 'light' ? 'light' : 'dark';
    root.setAttribute('data-theme', current);
    root.style.colorScheme = current;
    const button = document.getElementById('gl-theme-toggle');
    if (button) {
      const toLight = current === 'dark';
      button.setAttribute('aria-label', toLight ? 'Switch to light mode' : 'Switch to dark mode');
      button.setAttribute('title', toLight ? 'Switch to light mode' : 'Switch to dark mode');
      button.setAttribute('aria-pressed', String(current === 'light'));
      const symbol = button.querySelector('.gl-theme-toggle-icon');
      const label = button.querySelector('.gl-theme-toggle-text');
      if (symbol) symbol.textContent = toLight ? '☀' : '☾';
      if (label) label.textContent = toLight ? 'Light mode' : 'Dark mode';
    }
    if (persist) {
      try { window.localStorage.setItem(KEY, current); } catch (_) {}
    }
  }

  // Run immediately: loading this script in <head> prevents a theme flash.
  setTheme(current, false);

  function installButton() {
    let button = document.getElementById('gl-theme-toggle');

    // Supports older pages that do not include the button in their template.
    if (!button) {
      const target = document.querySelector('.top-nav-actions') ||
                     document.querySelector('.top-nav-row') ||
                     document.querySelector('.premium-site-header');
      button = document.createElement('button');
      button.id = 'gl-theme-toggle';
      button.className = 'gl-theme-toggle';
      button.type = 'button';
      button.innerHTML = '<span class="gl-theme-toggle-icon" aria-hidden="true"></span><span class="gl-theme-toggle-text"></span>';
      if (target) {
        target.appendChild(button);
      } else {
        button.classList.add('gl-theme-toggle-floating');
        document.body.appendChild(button);
      }
    }

    // Also bind clicks when the button is already written into base.html.
    if (button.dataset.glThemeBound !== 'true') {
      button.addEventListener('click', function () {
        setTheme(current === 'dark' ? 'light' : 'dark', true);
      });
      button.dataset.glThemeBound = 'true';
    }
    setTheme(current, false);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', installButton, { once: true });
  } else {
    installButton();
  }

  window.addEventListener('storage', function (event) {
    if (event.key === KEY) setTheme(event.newValue, false);
  });
})();
