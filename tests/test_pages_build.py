import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_build(*args):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_operational_pages.py"), *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


class GitHubPagesBuildTest(unittest.TestCase):
    def test_pages_home_is_the_real_login_and_preserves_presentation_separately(self):
        result = run_build("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        home = (ROOT / "site/index.html").read_text(encoding="utf-8")
        self.assertIn("<title>FSS Portal · Espace opérationnel", home)
        self.assertIn('<form id="login">', home)
        self.assertIn('name="username"', home)
        self.assertIn('name="password"', home)
        self.assertIn("./assets/app/config.js", home)
        self.assertNotIn('id="setupbox"', home, "public static Pages must never offer first-admin setup")
        presentation = (ROOT / "site/presentation/index.html").read_text(encoding="utf-8")
        self.assertIn("Un portail IT.", presentation)
        self.assertIn("../assets/site.css", presentation)
        for asset in ("config.js", "app.js", "agents.js", "magasin.js", "magasin-login.js", "style.css", "fss-design-system.css"):
            self.assertTrue((ROOT / "site/assets/app" / asset).is_file(), asset)
        self.assertTrue((ROOT / "site/magasin/index.html").is_file())
        self.assertTrue((ROOT / "site/magasin/login/index.html").is_file())

    def test_pages_workflow_builds_and_publishes_only_site_via_actions(self):
        workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("uses: actions/upload-pages-artifact@v5", workflow)
        self.assertIn("path: ./site", workflow)
        self.assertIn("scripts/build_operational_pages.py", workflow)
        self.assertIn("vars.FSS_API_BASE_URL", workflow)
        self.assertFalse((ROOT / ".github" / "workflows" / "jekyll-gh-pages.yml").exists())

    def test_static_site_validates_and_builds_complete_artifact(self):
        result = run_build()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with tempfile.TemporaryDirectory(prefix="fss-pages-test-") as temp_dir:
            output = Path(temp_dir) / "site-output"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_pages.py"),
                    "--build-dir",
                    str(output),
                ],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for relative_path in (
                "index.html",
                "404.html",
                ".nojekyll",
                "presentation/index.html",
                "magasin/index.html",
                "magasin/login/index.html",
                "assets/app/config.js",
                "assets/app/app.js",
                "assets/app/agents.js",
                "assets/app/magasin.js",
                "assets/app/magasin-login.js",
                "assets/app/fss-design-system.css",
                "assets/site.css",
                "assets/site.js",
                "assets/favicon.svg",
                "assets/architecture-overview.webp",
                "assets/stock-architecture.webp",
            ):
                self.assertTrue((output / relative_path).is_file(), relative_path)
            home = (output / "index.html").read_text(encoding="utf-8")
            self.assertIn('<form id="login">', home)
            self.assertNotIn('id="setupbox"', home)

    def test_pages_api_missing_backend_fails_closed_and_project_routes_keep_base_path(self):
        config = (ROOT / "site/assets/app/config.js").read_text(encoding="utf-8")
        self.assertIn('window.FSS_PAGES_MODE = true;', config)
        self.assertIn('"/fss-glpi-project"', config)
        self.assertIn("Connexion non disponible", config)
        scripts = "\n".join((ROOT / "site/assets/app" / name).read_text(encoding="utf-8") for name in ("app.js", "magasin.js", "magasin-login.js"))
        self.assertIn("fssPortalPath", scripts)
        self.assertIn("fssApiUrl", scripts)


if __name__ == "__main__":
    unittest.main()
