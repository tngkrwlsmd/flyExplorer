"""Pane filter management: WinUI selection events can lag the selected object."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FilterRuleEditorOwnerContract(unittest.TestCase):
    def test_commands_check_editor_before_using_the_rule(self):
        source = (ROOT/"app/winui/filter_rule_features.cpp").read_text(encoding="utf-8-sig")
        for handler, effect in (
            ("OnSaveFilterRule", "mFilterRules.update("),
            ("OnApplyFilterRule", "box.Text("),
            ("OnDeleteFilterRule", "mFilterRules.erase("),
        ):
            with self.subTest(handler=handler):
                body = source.split("void MainWindow::"+handler, 1)[1].split(
                    "\nvoid MainWindow::", 1)[0]
                self.assertLess(body.index("!FilterRuleEditorMatchesSelection("),
                                body.index(effect))

    def test_stale_rule_editor_cannot_mutate_another_rule(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT/"app/winui/filter_rule_features.cpp").read_text(encoding="utf-8-sig")
        start = source.index("void MainWindow::InitializeFilterRules()")
        end = source.index("} // namespace winrt::FlyExplorer::implementation", start)
        fixture = Path(__file__).with_name("native_filter_rule_editor_owner.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-rule-editor-") as folder:
            temp = Path(folder)
            (temp/"filter-rule-events.inc").write_text(source[start:end], encoding="utf-8")
            exe = temp/"probe.exe"
            cc = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                 "-I", str(temp), str(fixture), "-o", str(exe)],
                                text=True, capture_output=True, timeout=45)
            self.assertEqual(cc.returncode, 0, cc.stdout+cc.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 10)


if __name__ == "__main__":
    unittest.main()
