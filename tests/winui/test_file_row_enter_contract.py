"""Delayed Enter keeps file row identity, without changing list navigation."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FileRowEnterContract(unittest.TestCase):
    def test_discarded_row_cannot_activate_new_selection(self):
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        handler = main.split("row.KeyDown([weak,side](IInspectable const& sender,", 1)
        self.assertEqual(len(handler), 2)
        handler = handler[1].split("row.CanDrag(true);", 1)[0]
        consume = handler.index("args.Handled(true);")
        owns = handler.index("if(!view.Items().IndexOf(sender,currentIndex))return;")
        self.assertLess(handler.index("if(control||shift)return;"), consume)
        self.assertLess(handler.index("FileListOwnsShortcutInput(view,args)"), consume)
        self.assertLess(consume, owns)
        self.assertLess(owns, handler.index("ui->OpenSelectedFolder(side);"))
        self.assertLess(owns, handler.index("ui->ShowExternalWindowsContextMenu(side,true);"))
        self.assertIn("if(!ui||ui->mClosing)return;", handler)


    def test_row_enter_never_dispatches_a_new_selection(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        start = main.index("row.KeyDown([weak,side](IInspectable const& sender,")
        end = main.index("row.CanDrag(true);", start)
        fixture = Path(__file__).with_name("native_file_row_enter.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-row-enter-") as folder:
            tmp = Path(folder)
            (tmp / "file-row-enter.inc").write_text(main[start:end], encoding="utf-8")
            exe = tmp / "probe.exe"
            result = subprocess.run([compiler, "-std=c++20", "-I", str(tmp),
                                     str(fixture), "-o", str(exe)], text=True,
                                    capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 12)

    def test_common_open_keeps_the_selected_live_pane_across_activation(self):
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        opener = main.split("void MainWindow::OpenSelectedFolder(int side)", 1)[1].split(
            "void MainWindow::OnLeftFileDoubleTapped(", 1)[0]
        before, after = opener.split("ActivatePane(side);", 1)
        self.assertIn("side==1&&!ActiveWindowTab().model.split", before)
        self.assertIn("view.Items().IndexOf(picked,currentIndex)", before)
        validate, _ = after.split("auto& session=Current();", 1)
        self.assertIn("ActiveWindowTab().identity!=identity", validate)
        self.assertIn("ActiveWindowTab().model.activePane!=side", validate)
        self.assertIn("view.SelectedItem()!=picked", validate)
        self.assertIn("view.Items().IndexOf(picked,currentIndex)", validate)


if __name__ == "__main__":
    unittest.main()
