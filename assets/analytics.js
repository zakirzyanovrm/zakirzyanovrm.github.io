'use strict';
(() => {
  const script = document.currentScript;
  const id = script?.dataset.measurementId;
  // A production build may also be served locally: never count those previews.
  if (!/^G-[A-Z0-9]+$/.test(id || '') || location.origin !== script.dataset.siteOrigin) return;

  const banner = document.querySelector('#analytics-consent');
  const preferences = document.querySelector('[data-analytics-preferences]');
  const close = document.querySelector('[data-analytics-close]');
  if (!banner || !preferences || !close) return;
  const storageKey = 'research-site-analytics-consent-v1';
  const disableKey = `ga-disable-${id}`;
  let choice = null;
  let initialized = false;
  let returnFocus = false;
  try { choice = localStorage.getItem(storageKey); } catch { /* Storage may be blocked. */ }
  if (choice !== 'granted' && choice !== 'denied') choice = null;

  function clearCookies() {
    // The tag below is explicitly configured with host-only cookies at /.
    for (const cookie of document.cookie.split(';')) {
      const name = cookie.trim().split('=')[0];
      if (/^_ga(?:_|$)/.test(name)) {
        document.cookie = `${name}=; Max-Age=0; Path=/; SameSite=Lax; Secure`;
      }
    }
  }

  function applyChoice() {
    const granted = choice === 'granted';
    window[disableKey] = !granted;
    if (!granted) {
      if (initialized) window.gtag('consent', 'update', { analytics_storage: 'denied' });
      clearCookies();
      return;
    }
    if (initialized) {
      window.gtag('consent', 'update', { analytics_storage: 'granted' });
      return;
    }
    initialized = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('consent', 'default', {
      analytics_storage: 'denied', ad_storage: 'denied',
      ad_user_data: 'denied', ad_personalization: 'denied'
    });
    window.gtag('consent', 'update', { analytics_storage: 'granted' });
    window.gtag('js', new Date());
    window.gtag('config', id, {
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      cookie_domain: 'none',
      cookie_path: '/',
      cookie_flags: 'SameSite=Lax;Secure'
    });
    const tag = document.createElement('script');
    tag.async = true;
    tag.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(id)}`;
    document.head.append(tag);
  }

  function hideBanner() {
    const focusInside = banner.contains(document.activeElement);
    banner.hidden = true;
    if (returnFocus || focusInside) preferences.focus();
    returnFocus = false;
  }

  preferences.hidden = false;
  preferences.addEventListener('click', () => {
    returnFocus = true;
    close.hidden = choice === null;
    banner.hidden = false;
    banner.querySelector('[data-analytics-choice]').focus();
  });
  close.addEventListener('click', hideBanner);
  for (const button of banner.querySelectorAll('[data-analytics-choice]')) {
    button.addEventListener('click', () => {
      choice = button.dataset.analyticsChoice;
      try { localStorage.setItem(storageKey, choice); } catch { /* Apply for this page only. */ }
      applyChoice();
      hideBanner();
    });
  }
  // Keep open tabs in sync when consent is withdrawn elsewhere.
  window.addEventListener('storage', event => {
    if (event.key !== storageKey && event.key !== null) return;
    choice = event.newValue === 'granted' || event.newValue === 'denied' ? event.newValue : null;
    applyChoice();
    banner.hidden = choice !== null;
  });
  applyChoice();
  banner.hidden = choice !== null;
})();
