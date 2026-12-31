"""Configuration and CI workflow validation tests for Task 7."""
import json
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - fallback when PyYAML is absent
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent
MOBILE_DIR = REPO_ROOT / "mobile"
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"


def _load_yaml_checked(path: Path) -> dict:
    """Read a YAML file, reject tabs, and parse it cleanly."""
    raw = path.read_text(encoding="utf-8")
    for idx, line in enumerate(raw.splitlines(), start=1):
        if "\t" in line:
            raise AssertionError(f"{path.name}:{idx} contains tab indentation")
    if yaml is not None:
        parsed = yaml.safe_load(raw)
        if not isinstance(parsed, dict):
            raise AssertionError(f"{path.name} did not parse to a YAML mapping")
        return parsed
    return {"_raw": raw}


def _get_workflow_on(data: dict) -> dict:
    """Extract workflow 'on' section (PyYAML 1.1 parses unquoted 'on' as True)."""
    if "on" in data:
        return data["on"]
    if True in data:
        return data[True]
    raise AssertionError("Workflow missing top-level 'on:' trigger mapping")


class TestMobileCapacitorConfig(unittest.TestCase):
    """Validate mobile Capacitor package and config files."""

    def test_mobile_package_json(self):
        pkg_path = MOBILE_DIR / "package.json"
        self.assertTrue(pkg_path.is_file(), f"Missing {pkg_path}")
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))

        self.assertEqual(pkg.get("name"), "little-rubber-duck-mobile")
        self.assertEqual(pkg.get("version"), "2.0.1")
        self.assertIs(pkg.get("private"), True)

        deps = pkg.get("dependencies", {})
        self.assertEqual(deps.get("@capacitor/core"), "^6.2.0")
        self.assertEqual(deps.get("@capacitor/android"), "^6.2.0")

        dev_deps = pkg.get("devDependencies", {})
        self.assertEqual(dev_deps.get("@capacitor/cli"), "^6.2.0")

        scripts = pkg.get("scripts", {})
        self.assertEqual(scripts.get("cap:add:android"), "npx cap add android && python ../tools/install_android_overlay.py")
        self.assertEqual(scripts.get("cap:sync"), "npx cap sync android && python ../tools/install_android_overlay.py")

    def test_mobile_package_lock_exists(self):
        lock_path = MOBILE_DIR / "package-lock.json"
        self.assertTrue(lock_path.is_file(), f"Missing {lock_path}")
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        self.assertEqual(lock.get("name"), "little-rubber-duck-mobile")
        self.assertIn("packages", lock)
        self.assertEqual(lock["version"], "2.0.1")
        self.assertEqual(lock["packages"][""]["version"], lock["version"])

    def test_capacitor_config_json(self):
        cfg_path = MOBILE_DIR / "capacitor.config.json"
        self.assertTrue(cfg_path.is_file(), f"Missing {cfg_path}")
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

        self.assertEqual(cfg.get("appId"), "com.dreamakerl.littlerubberduck")
        self.assertEqual(cfg.get("appName"), "桌面小黄鸭")
        self.assertEqual(cfg.get("webDir"), "www")
        self.assertTrue((MOBILE_DIR / cfg["webDir"]).is_dir())

        server = cfg.get("server", {})
        self.assertEqual(server.get("androidScheme"), "https")
        self.assertNotIn("cleartext", server)

        cap_http = cfg.get("plugins", {}).get("CapacitorHttp", {})
        self.assertIs(cap_http.get("enabled"), True)


class TestGitignoreMobileRules(unittest.TestCase):
    """Validate .gitignore keeps existing rules and ignores mobile build artifacts."""

    def test_gitignore_contains_mobile_artifacts_and_preserves_existing(self):
        gitignore_path = REPO_ROOT / ".gitignore"
        self.assertTrue(gitignore_path.is_file())
        lines = [
            line.strip()
            for line in gitignore_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        for required in (
            "__pycache__/",
            "settings.json",
            "*.exe",
            "*.apk",
            "docs/superpowers/",
            ".worktrees/",
            ".superpowers/",
            "mobile/node_modules/",
            "mobile/android/",
        ):
            self.assertIn(required, lines, f"Missing .gitignore entry: {required}")


class TestGitHubWorkflows(unittest.TestCase):
    """Validate GitHub Pages and Android APK CI workflows."""

    def test_deploy_pages_workflow(self):
        wf_path = WORKFLOWS_DIR / "deploy-pages.yml"
        self.assertTrue(wf_path.is_file(), f"Missing {wf_path}")
        raw = wf_path.read_text(encoding="utf-8")
        data = _load_yaml_checked(wf_path)

        if yaml is not None:
            self.assertEqual(data.get("name"), "Deploy Mobile PWA to GitHub Pages")
            on_cfg = _get_workflow_on(data)
            self.assertIn("workflow_dispatch", on_cfg)
            push_cfg = on_cfg.get("push", {})
            self.assertEqual(push_cfg.get("branches"), ["main"])
            self.assertIn("mobile/www/**", push_cfg.get("paths", []))
            self.assertIn(".github/workflows/deploy-pages.yml", push_cfg.get("paths", []))

            self.assertEqual(
                data.get("permissions"),
                {"contents": "read", "pages": "write", "id-token": "write"},
            )
            self.assertEqual(
                data.get("concurrency"),
                {"group": "pages", "cancel-in-progress": False},
            )

            deploy_job = data.get("jobs", {}).get("deploy", {})
            self.assertEqual(deploy_job.get("runs-on"), "ubuntu-latest")
            self.assertEqual(deploy_job.get("environment", {}).get("name"), "github-pages")

            steps = deploy_job.get("steps", [])
            uses = [s.get("uses", "") for s in steps]
            self.assertIn("actions/checkout@v4", uses)
            self.assertIn("actions/configure-pages@v5", uses)
            self.assertIn("actions/upload-pages-artifact@v3", uses)
            self.assertIn("actions/deploy-pages@v4", uses)

            upload_step = next(
                s for s in steps if s.get("uses") == "actions/upload-pages-artifact@v3"
            )
            self.assertEqual(upload_step.get("with", {}).get("path"), "mobile/www")
        else:
            self.assertIn("actions/deploy-pages@v4", raw)
            self.assertIn("mobile/www", raw)

    def test_build_android_apk_workflow(self):
        wf_path = WORKFLOWS_DIR / "build-android-apk.yml"
        self.assertTrue(wf_path.is_file(), f"Missing {wf_path}")
        raw = wf_path.read_text(encoding="utf-8")
        data = _load_yaml_checked(wf_path)

        if yaml is not None:
            self.assertEqual(data.get("name"), "Build Android APK")
            on_cfg = _get_workflow_on(data)
            self.assertIn("workflow_dispatch", on_cfg)
            push_cfg = on_cfg.get("push", {})
            self.assertEqual(push_cfg.get("branches"), ["main"])
            self.assertIn("mobile/**", push_cfg.get("paths", []))
            self.assertIn(".github/workflows/build-android-apk.yml", push_cfg.get("paths", []))
            self.assertEqual(push_cfg.get("tags"), ["v*"])

            self.assertEqual(data.get("permissions"), {"contents": "read"})

            job = data.get("jobs", {}).get("build-apk", {})
            self.assertEqual(job.get("runs-on"), "ubuntu-latest")
            steps = job.get("steps", [])
            uses = [s.get("uses", "") for s in steps]
            self.assertIn("actions/checkout@v4", uses)
            self.assertIn("actions/setup-node@v4", uses)
            self.assertIn("actions/setup-java@v4", uses)
            self.assertIn("actions/upload-artifact@v4", uses)

            upload_step = next(
                s for s in steps if s.get("uses") == "actions/upload-artifact@v4"
            )
            self.assertEqual(upload_step.get("with", {}).get("name"), "LittleRubberDuck-Android-APK")
            self.assertEqual(upload_step.get("with", {}).get("path"), "LittleRubberDuck-Android.apk")
            self.assertEqual(upload_step.get("with", {}).get("retention-days"), 90)

            run_scripts = "\n".join(s.get("run", "") for s in steps if "run" in s)
            self.assertIn("npm ci --no-audit --no-fund", run_scripts)
            self.assertNotIn("npm install", run_scripts)
            self.assertIn("npx cap add android", run_scripts)
            self.assertIn("npx cap sync android", run_scripts)
            self.assertIn("python3 ../tools/install_android_overlay.py", run_scripts)
            self.assertIn("icon-512.png", run_scripts)
            self.assertIn("if not targets:", run_scripts)
            self.assertIn("No Android launcher icons found!", run_scripts)
            self.assertIn("0.66", run_scripts)
            self.assertIn("network_security_config.xml", run_scripts)
            self.assertIn("networkSecurityConfig", run_scripts)
            self.assertIn('cleartextTrafficPermitted="false"', run_scripts)
            self.assertIn("localhost", run_scripts)
            self.assertIn("127.0.0.1", run_scripts)
            self.assertIn("10.0.2.2", run_scripts)
            self.assertNotIn("usesCleartextTraffic", run_scripts)
            self.assertIn("./gradlew assembleDebug", run_scripts)
            self.assertIn("LittleRubberDuck-Android.apk", run_scripts)
            self.assertNotIn("gh release upload", run_scripts)

            release_job = data.get("jobs", {}).get("attach-release", {})
            self.assertEqual(release_job.get("needs"), "build-apk")
            self.assertEqual(release_job.get("if"), "startsWith(github.ref, 'refs/tags/v')")
            self.assertEqual(release_job.get("runs-on"), "ubuntu-latest")
            self.assertEqual(release_job.get("permissions"), {"contents": "write"})
            release_steps = release_job.get("steps", [])
            download_step = next(
                s for s in release_steps if s.get("uses") == "actions/download-artifact@v4"
            )
            self.assertEqual(download_step.get("with", {}).get("name"), "LittleRubberDuck-Android-APK")
            release_run_scripts = "\n".join(s.get("run", "") for s in release_steps if "run" in s)
            self.assertIn("gh release upload", release_run_scripts)
            release_env = next(
                (s.get("env", {}) for s in release_steps if "gh release upload" in s.get("run", "")),
                {},
            )
            self.assertEqual(release_env.get("GH_REPO"), "${{ github.repository }}")
        else:
            self.assertIn("npm ci --no-audit --no-fund", raw)
            self.assertIn("network_security_config.xml", raw)
            self.assertIn("networkSecurityConfig", raw)
            self.assertNotIn("usesCleartextTraffic", raw)
            self.assertIn("if not targets:", raw)
            self.assertIn("0.66", raw)
            self.assertIn("attach-release:", raw)
            self.assertIn("actions/download-artifact@v4", raw)
            self.assertIn("assembleDebug", raw)
            self.assertIn("LittleRubberDuck-Android.apk", raw)
            self.assertIn("actions/upload-artifact@v4", raw)


if __name__ == "__main__":
    unittest.main()
