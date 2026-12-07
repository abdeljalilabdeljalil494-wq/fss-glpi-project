"""Regression coverage for the shared FSS operational frontend shell and runtime API config."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FrontendDesignSystemTest(unittest.TestCase):
    def test_every_operational_screen_uses_the_shared_theme_and_runtime_config(self):
        for page in ("static/index.html", "static/magasin.html", "static/magasin-login.html"):
            markup = (ROOT / page).read_text(encoding="utf-8")
            with self.subTest(page=page):
                self.assertIn('/static/fss-design-system.css', markup)
                self.assertIn('/static/config.js', markup)
                self.assertIn('fss-skip-link', markup)
                self.assertIn('id="main-content"', markup)
        theme = (ROOT / "static/fss-design-system.css").read_text(encoding="utf-8")
        for token in ("--fss-bg: #071711", "--fss-lime: #a7f36b", "--fss-surface", "--fss-border", "--fss-font"):
            self.assertIn(token, theme)
        self.assertIn("body.admin-page", theme)
        self.assertIn("body.magasin-page", theme)
        self.assertIn("body.magasin-login-page", theme)

    def test_operational_business_views_remain_present_and_real_backend_is_used(self):
        admin = (ROOT / "static/index.html").read_text(encoding="utf-8")
        store = (ROOT / "static/magasin.html").read_text(encoding="utf-8")
        for view in ("dashboard", "tickets", "stocks", "admin", "articles", "agents", "assistant"):
            self.assertIn(f'id="{view}"', admin)
        for view in ("stock", "exchange", "agent", "tix"):
            self.assertIn(f'id="{view}"', store)
        magasin_script = (ROOT / "static/magasin.js").read_text(encoding="utf-8")
        admin_script = (ROOT / "static/app.js").read_text(encoding="utf-8")
        self.assertIn("/api/stock/items", magasin_script)
        self.assertIn("/api/assistant/chat", admin_script)
        self.assertIn("userRole==='user'&&x.user.stock_entity_code){location.replace(window.fssPortalPath?window.fssPortalPath('/magasin/login')", admin_script)
        config = (ROOT / "static/config.js").read_text(encoding="utf-8")
        self.assertNotIn("AI_API_KEY", config)
        self.assertIn("FSS_API_BASE_URL", config)

    def test_runtime_config_accepts_https_and_rejects_insecure_remote_origins(self):
        script = r"""
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync('static/config.js','utf8');
function run(hostname,base,pages=false){const context={window:{FSS_API_BASE_URL:base,FSS_PAGES_MODE:pages,FSS_APP_BASE_PATH:pages?'/fss-glpi-project':''},location:{hostname,origin:'https://'+hostname},URL,console:{error(){}}};vm.runInNewContext(source,context);return context.window;}
if(run('portal.example.edu','https://api.example.edu').FSS_PORTAL_CONFIG.apiBaseUrl!=='https://api.example.edu')process.exit(1);
if(!run('portal.example.edu','http://api.example.edu').FSS_PORTAL_CONFIG.configurationError)process.exit(2);
if(!run('portal.example.edu','https://user:pass@api.example.edu').FSS_PORTAL_CONFIG.configurationError)process.exit(3);
const pages=run('abdeljalilabdeljalil494-wq.github.io','https://api.example.edu',true);
if(pages.fssPortalPath('/magasin?stock=STOCK-02')!=='/fss-glpi-project/magasin/?stock=STOCK-02')process.exit(4);
if(pages.fssApiUrl('/api/auth/login')!=='https://api.example.edu/api/auth/login')process.exit(5);
"""
        subprocess.run(["node", "-e", script], cwd=ROOT, check=True, capture_output=True, text=True)
        for file in ("static/app.js", "static/magasin.js", "static/magasin-login.js"):
            source = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn("fssApiUrl", source, file)
            self.assertIn("credentials:'include'", source, file)


if __name__ == "__main__":
    unittest.main()
