import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import revisions


KERNEL = "6.18.64-Unraid"


def release(kernel=KERNEL):
    names = [revisions.MODULE, revisions.MODULE + ".sha256", revisions.MANIFEST,
             f"arctic-fan-controller-{kernel}.zip"]
    return {
        "tag_name": "kernel-" + kernel, "draft": False, "prerelease": False,
        "assets": [{"name": name, "url": name, "digest": "sha256:abc"} for name in names],
    }


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "commit": "a" * 40, "target": {"kernelrelease": KERNEL},
            "module": {"sha256": "abc"}, "kernel_source": {"sha256_verified": True},
        }
        api = patch.object(revisions, "api", return_value=self.manifest)
        self.api = api.start()
        self.addCleanup(api.stop)

    def test_skip_complete_current_or_newer(self):
        self.assertTrue(revisions.needs_build(KERNEL, release(), 2)[0])
        for value in (2, 3):
            self.manifest["driver_revision"] = value
            self.assertFalse(revisions.needs_build(KERNEL, release(), 2)[0])
        with self.assertRaises(ValueError):
            revisions.needs_build(KERNEL, release(), 2, manual=True)

    def test_incomplete_or_mixed_release(self):
        self.manifest["driver_revision"] = 2
        for index in range(4):
            item = release()
            del item["assets"][index]
            self.assertTrue(revisions.needs_build(KERNEL, item, 2)[0])
        self.manifest["module"]["sha256"] = "different"
        self.assertTrue(revisions.needs_build(KERNEL, release(), 2)[0])

    @patch.object(revisions, "ROOT")
    def test_automatic_selection(self, root):
        (root / "kernel-blacklist.txt").read_text.return_value = "# test\n6.18.68-Unraid\n"
        pages = [[release(), release("6.18.68-Unraid")],
                 [dict(release("6.18.29-Unraid"), draft=True), release("unrelated")]]
        self.api.side_effect = [pages, self.manifest]
        self.assertEqual(revisions.plan("push", 2), [KERNEL])
        self.manifest["driver_revision"] = 2
        self.api.side_effect = [pages, {"tag_name": "6.18.71-Unraid"}, self.manifest]
        self.assertEqual(revisions.plan("schedule", 2), ["6.18.71-Unraid"])
        self.api.side_effect = [pages, self.manifest]
        self.assertEqual(revisions.plan("push", 2), [])

    def test_manual_bypasses_blacklist(self):
        with patch.dict(os.environ, INPUT_KERNELRELEASE="6.18.68-Unraid"):
            self.assertEqual(revisions.plan("workflow_dispatch", 2), ["6.18.68-Unraid"])
        with patch.dict(os.environ, INPUT_KERNELRELEASE=""):
            with self.assertRaises(ValueError):
                revisions.plan("workflow_dispatch", 2)

    def test_invalid_is_not_legacy(self):
        for value in [False, True, 0, -1, "2", 1.5, None, 2**31]:
            self.manifest["driver_revision"] = value
            with self.assertRaises(ValueError):
                revisions.needs_build(KERNEL, release(), 2)

    def test_policy_order(self):
        loader = "MINIMUM_DRIVER_REVISION=1\nPREFERRED_DRIVER_REVISION=2\n"
        revisions.check_policy(loader, 3)
        with self.assertRaises(ValueError):
            revisions.check_policy(loader, 1)
        with self.assertRaises(ValueError):
            revisions.check_policy(loader.replace("=1", "=3"), 3)
        with self.assertRaises(ValueError):
            revisions.check_policy(loader.replace("=1", "=0"), 3)


if __name__ == "__main__":
    unittest.main()
