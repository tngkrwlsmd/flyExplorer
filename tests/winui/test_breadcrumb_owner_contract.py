"""All breadcrumb navigation comes from a button still in the displayed panel."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class BreadcrumbOwnerContract(unittest.TestCase):
    def test_deferred_breadcrumb_open_keeps_its_display_owner(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        app=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        start=app.index("    void MainWindow::OpenFolderInNewPaneTab(")
        source=app[start:app.index("    void MainWindow::OnNewTabClicked(",start)]
        fixture=Path(__file__).with_name("native_breadcrumb_deferred.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-breadcrumb-deferred-") as tmp:
            root=Path(tmp)
            (root/"breadcrumb-deferred.inc").write_text(source,encoding="utf-8")
            exe=root/"probe.exe"
            args=[compiler,"-std=c++20","-I",str(root),str(fixture),"-o",str(exe)]
            if "Button const& breadcrumbOwner" in source:
                args.insert(1,"-DBREADCRUMB_OWNER_PARAMETER")
            result=subprocess.run(args,text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),11,result.stdout)

    def test_click_and_middle_click_require_a_current_displayed_button(self):
        app = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        update, remaining = app.split("void MainWindow::UpdateBreadcrumb(", 1)[1].split(
            "bool MainWindow::IsLiveBreadcrumbButton(", 1)
        owner, click = remaining.split("void MainWindow::OnBreadcrumbSegmentClicked(", 1)
        click = click.split("void MainWindow::OnQuickSearchKeyDown", 1)[0]
        self.assertLess(update.index("panel.Children().Clear()"), update.index("panel.Children().Append(button)"))
        self.assertIn("mClosing||!button||AddressDisplayButton().Visibility()!=Visibility::Visible", owner)
        self.assertIn("BreadcrumbPanel().Children().IndexOf(button,index)", owner)
        self.assertLess(click.index("!IsLiveBreadcrumbButton(button)"), click.index("OpenFolder("))
        pointer = update.split("PointerRoutedEventArgs const& args", 1)[1]
        self.assertLess(pointer.index("IsMiddleButtonPressed()"), pointer.index("IsLiveBreadcrumbButton(target)"))
        self.assertLess(pointer.index("IsLiveBreadcrumbButton(target)"), pointer.index("OpenFolderInNewPaneTab("))
        self.assertLess(pointer.index("OpenFolderInNewPaneTab("), pointer.index("args.Handled(true)"))


if __name__ == "__main__":
    unittest.main()
