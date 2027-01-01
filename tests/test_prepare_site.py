"""Pages artifact 허용 목록(tools/prepare_site.py)과 배포 워크플로 연결."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import langs  # noqa: E402
import prepare_site  # noqa: E402

PUBLIC = ["index.html", "CNAME", "404.html", ".nojekyll", "latest.json", "sitemap.xml", "robots.txt",
          "llms.txt", "rss.xml", "ads.txt", "favicon.ico", "icon-32.png", "apple-icon.png"]
PUBLIC_DIRS = ["_next/static", "assets/brand", "lily", "listen", "admin"]
PRIVATE = ["content/en/2026-01-01.json", "pool/en/001.json", "tools/publish.py", "tests/test_x.py",
           "landing/package.json", "docs/plan.md", "design/a.html", "founder/a.md", ".github/workflows/x.yml",
           "README.md", ".gitignore", "models/kokoro.onnx"]


class PrepareSiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        files = PUBLIC + [d + "/x.txt" for d in PUBLIC_DIRS] + PRIVATE
        files += [f"{c}/2026-01-01/index.html" for c in langs.LANGS]
        for f in files:
            p = self.root / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("x", encoding="utf-8")
        self.out = prepare_site.prepare(self.root, Path(self.tmp.name) / "_site")

    def tearDown(self):
        self.tmp.cleanup()

    def test_public_files_copied(self):
        for f in PUBLIC + [d + "/x.txt" for d in PUBLIC_DIRS]:
            self.assertTrue((self.out / f).is_file(), f)

    def test_every_language_folder_copied(self):
        for c in langs.LANGS:
            self.assertTrue((self.out / c / "2026-01-01" / "index.html").is_file(), c)

    def test_private_paths_excluded(self):
        for f in PRIVATE:
            self.assertFalse((self.out / f).exists(), f)
        for top in ["content", "pool", "tools", "tests", "landing", "docs", "design", "founder", ".github", "models"]:
            self.assertFalse((self.out / top).exists(), top)

    def test_only_allowlisted_top_level(self):
        allowed = set(prepare_site.REQUIRED + prepare_site.FILES + prepare_site.dirs())
        self.assertLessEqual({p.name for p in self.out.iterdir()}, allowed)

    def test_missing_optional_skipped_and_rerun_replaces_out(self):
        (self.root / "rss.xml").unlink()
        (self.out / "stale.txt").write_text("old", encoding="utf-8")
        out = prepare_site.prepare(self.root, self.out)
        self.assertFalse((out / "rss.xml").exists())
        self.assertFalse((out / "stale.txt").exists())

    def test_missing_required_fails(self):
        (self.root / "CNAME").unlink()
        with self.assertRaises(SystemExit):
            prepare_site.prepare(self.root, Path(self.tmp.name) / "_site2")


class WorkflowWiringTest(unittest.TestCase):
    """메일이 걸린 워크플로는 push 뒤 같은 job 에서 배포하고, 배포가 실패하면 한 번 더 배포한 뒤에야 메일을 보낸다."""

    def test_deploy_before_email_with_retry(self):
        for name in ["publish.yml", "weekly.yml", "backfill-word-audio.yml"]:
            text = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
            with self.subTest(name):
                self.assertIn("id-token: write", text)
                self.assertIn("name: github-pages", text)
                i_push = text.index("git push")
                i_prep = text.index("python tools/prepare_site.py")
                i_deploy = text.index("actions/deploy-pages@")
                i_retry = text.index("name: Deploy pages (retry)")
                self.assertLess(i_push, i_prep)
                self.assertLess(i_prep, i_deploy)
                self.assertLess(i_deploy, i_retry)
                self.assertEqual(text.count("actions/deploy-pages@"), 2)
                # 첫 배포는 id 가 deploy 이고 실패를 삼켜야 재시도 조건이 산다
                first = text[text.rfind("- name:", 0, i_deploy):i_retry]
                self.assertIn("id: deploy\n", first)
                self.assertIn("continue-on-error: true", first)
                # 다시 하는 배포는 실패를 삼키지 않는다(둘 다 실패하면 잡이 실패해 메일이 나가지 않는다)
                end = text.find("\n\n", i_retry)
                retry = text[i_retry:] if end < 0 else text[i_retry:end]
                self.assertIn("if: steps.deploy.outcome == 'failure'", retry)
                self.assertNotIn("continue-on-error", retry)
                # Pages 가 Actions 배포라 branch 빌드 요청 API 는 늘 403 이다(2026-11-21 장애)
                self.assertNotIn("gh api -X POST", text)
                if "send_email.py" in text:
                    self.assertLess(i_retry, text.index("send_email.py"))

    def test_artifact_name_per_attempt(self):
        # 올리기와 두 번의 배포가 시도 번호 붙은 같은 이름을 쓴다(다시 돌릴 때 아티팩트 2개로 실패하지 않게, 2026-11-22)
        name = "github-pages-${{ github.run_attempt }}"
        for f in ["publish.yml", "weekly.yml", "backfill-word-audio.yml", "pages.yml"]:
            text = (ROOT / ".github/workflows" / f).read_text(encoding="utf-8")
            with self.subTest(f):
                i_up = text.index("actions/upload-pages-artifact@")
                i_deploy = text.index("actions/deploy-pages@")
                self.assertIn(f"          name: {name}\n", text[i_up:i_deploy])
                for part in text[i_deploy:].split("actions/deploy-pages@"):
                    if part:
                        self.assertIn(f"artifact_name: {name}\n", part.split("- name:")[0])

    def test_weekly_rebuilds_root_menu(self):
        # 주간 복습이 생기면 위 메뉴의 복습 링크가 든 안내, 가입 페이지도 다시 만든다
        text = (ROOT / ".github/workflows/weekly.yml").read_text(encoding="utf-8")
        self.assertLess(text.index("tools/weekly.py"), text.index("publish.rebuild_root()"))
        self.assertLess(text.index("publish.rebuild_root()"), text.index("name: Commit"))

    def test_pages_workflow(self):
        text = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
        self.assertIn("group: pages", text)
        self.assertIn("python tools/prepare_site.py", text)
        self.assertIn("actions/deploy-pages@", text)
        # 아티팩트가 늦게 보이는 일이 있어 같은 실행 안에서 한 번 더 배포한다(2026-11-22)
        self.assertEqual(text.count("actions/deploy-pages@"), 2)
        i_retry = text.index("name: Deploy pages (retry)")
        first = text[text.index("name: Deploy pages"):i_retry]
        self.assertIn("id: deploy\n", first)
        self.assertIn("continue-on-error: true", first)
        retry = text[i_retry:].split("- name:")[0]  # 다시 배포 단계만(뒤의 IndexNow 알림 단계는 실패해도 된다)
        self.assertNotIn("continue-on-error", retry)
        self.assertIn("if: steps.deploy.outcome == 'failure'", retry)


if __name__ == "__main__":
    unittest.main()
