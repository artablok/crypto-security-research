"""The schedule must keep checking the scam database and must not produce timestamp-only changes."""
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


class WorkflowTests(unittest.TestCase):
    def test_no_workflow_writes_the_research_log(self):
        for path in WORKFLOWS.glob("*.yml"):
            with self.subTest(path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r">\s*research-log\.txt")

    def test_database_is_still_checked_every_day_and_in_pull_requests(self):
        text = (WORKFLOWS / "main.yml").read_text(encoding="utf-8")
        for part in ("schedule:", "pull_request:", "python -m unittest discover -s tests", "python scripts/update_database.py"):
            self.assertIn(part, text)

    def test_pull_request_checks_remain(self):
        text = (WORKFLOWS / "scam-token-update.yml").read_text(encoding="utf-8")
        for part in ("pull_request:", "validate:", "python -m unittest discover -s tests", "git diff --check"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
