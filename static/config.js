/* Public runtime configuration only. Never place secrets in this file. */
(() => {
  const failClosed = message => {
    window.FSS_PORTAL_CONFIG = Object.freeze({ apiBaseUrl: '', configurationError: message });
    console.error(message);
  };

  // Set this to the API origin at build/deploy time, e.g. https://api.faculty.example.edu.
  window.FSS_API_BASE_URL = window.FSS_API_BASE_URL || '';
  const configured = String(window.FSS_API_BASE_URL).trim();
  if (!configured) {
    window.FSS_PORTAL_CONFIG = Object.freeze({ apiBaseUrl: '', configurationError: '' });
    return;
  }

  let parsed;
  try { parsed = new URL(configured); }
  catch { failClosed('FSS_API_BASE_URL must be an absolute HTTPS origin.'); return; }

  const local = ['localhost', '127.0.0.1', '[::1]'].includes(parsed.hostname);
  if ((parsed.protocol !== 'https:' && !(local && parsed.protocol === 'http:' && location.hostname === 'localhost'))
      || parsed.username || parsed.password || parsed.search || parsed.hash || !['', '/'].includes(parsed.pathname)) {
    failClosed('FSS_API_BASE_URL must be a trusted HTTPS origin (HTTP is allowed only for local development).');
    return;
  }

  window.FSS_PORTAL_CONFIG = Object.freeze({ apiBaseUrl: parsed.origin, configurationError: '' });
})();
