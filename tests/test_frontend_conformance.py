"""Frontend invariants checked against shared styles and generated pages."""

import re
import unittest
from pathlib import Path

from switchproof import docket_studio, routing_studio, studio
from switchproof.report import CSS

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "switchproof"

CONTROLS = (
    "a:focus-visible",
    "button:focus-visible",
    "input:focus-visible",
    "select:focus-visible",
    "textarea:focus-visible",
    "summary:focus-visible",
)

PAGE_MODULES = (
    "report.py",
    "studio.py",
    "docket_studio.py",
    "docket_view.py",
    "routing_studio.py",
    "routing_view.py",
)


class FrontendConformance(unittest.TestCase):
    def test_every_control_has_a_visible_focus_ring(self):
        for selector in CONTROLS:
            self.assertIn(
                selector, CSS, f"{selector} is missing from the shared stylesheet"
            )

    def test_animation_can_be_switched_off(self):
        self.assertIn("prefers-reduced-motion", CSS)

    def test_no_view_strips_the_outline_without_a_keyboard_fallback(self):
        for path in sorted(PACKAGE.glob("*.py")):
            source = path.read_text(encoding="utf-8")
            if re.search(r"outline\s*:\s*(?:none|0)\b", source):
                self.assertIn(
                    "focus-visible",
                    source,
                    f"{path.name} removes the outline without offering a :focus-visible rule",
                )

    def test_pages_are_built_on_the_shared_stylesheet(self):
        for name in PAGE_MODULES:
            source = (PACKAGE / name).read_text(encoding="utf-8")
            self.assertIn(
                "CSS",
                source,
                f"{name} should reuse the shared stylesheet instead of inventing one",
            )

    def test_studio_pages_include_landmarks_and_stay_offline(self):
        policy = (PACKAGE / "sample" / "policy.json").read_text(encoding="utf-8")
        pages = {
            "studio": studio.studio_html(policy),
            "docket_studio": docket_studio.reader_html().decode("utf-8"),
            "routing_studio": routing_studio.html().decode("utf-8"),
        }
        for name, html in pages.items():
            self.assertIn('class="sr skip"', html, f"{name} missing skip link")
            self.assertIn('tabindex="-1"', html, f"{name} missing focusable main")
            self.assertIn('name="viewport"', html, f"{name} missing viewport meta")
            self.assertNotIn("https://", html, f"{name} should not embed external URLs")

    def test_build_allowlist_covers_every_package_module(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "switchproof_build_script", ROOT / "scripts" / "build.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        actual = {p.name for p in PACKAGE.glob("*.py")}
        self.assertEqual(set(mod.PYTHON_MODULES), actual)


if __name__ == "__main__":
    unittest.main()
