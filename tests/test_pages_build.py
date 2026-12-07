import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class GitHubPagesBuildTest(unittest.TestCase):
    def test_pages_workflow_publishes_the_site_directory_only(self):
        workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("uses: actions/upload-pages-artifact@v5", workflow)
        self.assertIn("path: ./site", workflow)
        self.assertFalse((ROOT / ".github" / "workflows" / "jekyll-gh-pages.yml").exists())

    def test_static_site_validates_and_builds_complete_artifact(self):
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
                "assets/site.css",
                "assets/site.js",
                "assets/favicon.svg",
                "assets/architecture-overview.webp",
                "assets/stock-architecture.webp",
            ):
                self.assertTrue((output / relative_path).is_file(), relative_path)


if __name__ == "__main__":
    unittest.main()
