/* Generated for GitHub Pages: public API origin only; no secrets. */
window.FSS_PAGES_MODE = true;
window.FSS_APP_BASE_PATH = "/fss-glpi-project";
window.FSS_API_BASE_URL = "";
/* Public runtime configuration only. Never put passwords, API keys or database data here. */
(() => {
  const pagesMode = Boolean(window.FSS_PAGES_MODE);
  const rawBasePath = String(window.FSS_APP_BASE_PATH || '').trim().replace(/\/$/, '');
  const safeBasePath = rawBasePath === '' || (/^\/[A-Za-z0-9/_-]+$/.test(rawBasePath) && !rawBasePath.includes('..'));
  const appBasePath = safeBasePath ? rawBasePath : '';
  const configFailure = !safeBasePath ? 'Le chemin de déploiement du portail est invalide.' : '';
  window.FSS_API_BASE_URL = window.FSS_API_BASE_URL || '';
  const configured = String(window.FSS_API_BASE_URL).trim();

  const publish = (apiBaseUrl, configurationError = '') => {
    const config = Object.freeze({ apiBaseUrl, appBasePath, pagesMode, configurationError: configurationError || configFailure });
    window.FSS_PORTAL_CONFIG = config;
    window.fssPortalPath = route => {
      const path = '/' + String(route || '').replace(/^\/+/, '');
      const parsedPath = new URL(path, location.origin);
      if (pagesMode && ['/magasin', '/magasin/login'].includes(parsedPath.pathname)) parsedPath.pathname += '/';
      return appBasePath + parsedPath.pathname + parsedPath.search + parsedPath.hash;
    };
    window.fssApiUrl = path => {
      if (config.configurationError) throw new Error(config.configurationError);
      return apiBaseUrl ? new URL(path, apiBaseUrl).href : path;
    };
  };

  if (!configured) {
    publish('', configFailure || (pagesMode
      ? 'Connexion non disponible : l’URL HTTPS du backend FSS doit être configurée.'
      : ''));
    return;
  }

  let parsed;
  try { parsed = new URL(configured); }
  catch { publish('', 'FSS_API_BASE_URL doit être une origine HTTPS absolue.'); return; }

  const local = ['localhost', '127.0.0.1', '[::1]'].includes(parsed.hostname);
  if ((parsed.protocol !== 'https:' && !(local && parsed.protocol === 'http:' && location.hostname === 'localhost'))
      || parsed.username || parsed.password || parsed.search || parsed.hash || !['', '/'].includes(parsed.pathname)) {
    publish('', 'FSS_API_BASE_URL doit être une origine HTTPS de confiance (HTTP uniquement en développement local).');
    return;
  }

  publish(parsed.origin);
})();
