"""Window title and tab label use one fallback for the current location."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

class WindowTabTitleContract(unittest.TestCase):
    def test_location_label_uses_current_shell_name_and_path_fallbacks(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        main=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        def part(start,end):
            i=main.index(start)
            return main[i:main.index(end,i)]
        bodies=(part("    std::wstring FriendlyAddress(","    std::wstring CompactAddress(")
                +part("    std::wstring MainWindow::WindowTabLabel(",
                      "    void MainWindow::OnApplyShortcuts("))
        with tempfile.TemporaryDirectory(prefix="fly-window-title-") as tmp:
            folder=Path(tmp)
            (folder/"window-tab-title.inc").write_text(
                bodies.replace("std::filesystem::path(", "FixturePath("),encoding="utf-8")
            exe=folder/"probe.exe"
            src=Path(__file__).with_name("native_window_tab_title.cpp")
            build=subprocess.run([cc,"-std=c++20","-I",tmp,str(src),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),7)

    def test_pane_activation_keeps_the_visible_tab_header_in_sync(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        main=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        start=main.index("    void MainWindow::ActivatePane(")
        end=main.index("    void MainWindow::UpdateActivePaneChrome(",start)
        with tempfile.TemporaryDirectory(prefix="fly-active-pane-title-") as tmp:
            folder=Path(tmp)
            (folder/"window-tab-activate.inc").write_text(main[start:end],encoding="utf-8")
            exe=folder/"probe.exe"
            src=Path(__file__).with_name("native_window_tab_activate.cpp")
            build=subprocess.run([cc,"-std=c++20","-I",tmp,str(src),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),4)

    def test_both_window_title_updates_use_the_same_tab_label(self):
        main=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        for start,end in (("Refresh(","OpenFolder("),("ActivatePane(","UpdateActivePaneChrome(")):
            # A function declaration is unambiguous; end only needs the next method.
            i=main.index("void MainWindow::"+start)
            body=main[i:main.index("MainWindow::"+end,i)]
            self.assertTrue('Title(L"flyExplorer · "+hstring(WindowTabLabel(ActiveWindowTab())));' in body,start)
