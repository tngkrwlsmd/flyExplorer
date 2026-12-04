"""Runtime-only name-filter editor presentation follows its WindowTab."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
SOURCE=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")

class WindowFilterEditorContract(unittest.TestCase):
    def test_shared_boxes_restore_each_window_tabs_presentation(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        def part(start,end):
            i=SOURCE.index(start)
            return SOURCE[i:SOURCE.index(end,i)]
        switch=part("        // These controls are shared, but each WindowTab owns its filter.",
                    "        Refresh(status);")
        toggle=part("    void MainWindow::ToggleNameFilter(","    void MainWindow::OnBackClicked(")
        helper=part("    void SetNameFilterEditorVisible(", "    std::wstring FriendlyAddress(") \
            if "    void SetNameFilterEditorVisible(" in SOURCE else ""
        # WinUI controls project mutable handles; use references with our plain test doubles.
        body=(helper+toggle+"void MainWindow::ApplyFilterEditorTest(){\n"
              "auto& state=ActiveWindowTab();\n"+switch+"}\n")
        body=body.replace("auto box=side==0?", "auto& box=side==0?")
        body=body.replace("TextBox const& box", "TextBox& box")
        with tempfile.TemporaryDirectory(prefix="fly-window-filter-editor-") as tmp:
            folder=Path(tmp)
            (folder/"name-filter.inc").write_text(body,encoding="utf-8")
            exe=folder/"probe.exe"
            src=Path(__file__).with_name("native_window_filter_editor.cpp")
            build=subprocess.run([cc,"-std=c++20","-Wall","-Wextra","-Werror","-I",tmp,
                                  str(src),"-o",str(exe)],capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),6)
