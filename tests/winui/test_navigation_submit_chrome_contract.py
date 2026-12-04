"""Accepted async requests must publish pending state to navigation chrome."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
CODE=(Path(__file__).resolve().parents[2]/'app/winui/MainWindow.xaml.cpp').read_text(encoding='utf-8-sig')

class NavigationSubmitChrome(unittest.TestCase):
    def test_every_live_submission_updates_chrome_before_loading_feedback(self):
        for name,end,submissions in (
            ('QueuePath','QueuePidl',('submitParsing(',)),
            ('QueuePidl','QueueNextFolderPage',('submitActive(',)),
            ('QueueNextFolderPage','UpdateWatch',('submitPreviousPage(','submitNextPage(')),
            ('OnLoadPreviousFiles','DetailLayoutProfile',('submitPreviousPage(',)),
        ):
            body=CODE.split('MainWindow::'+name+'(',1)[1].split('MainWindow::'+end+'(',1)[0]
            for submit in submissions:
                with self.subTest(method=name,submit=submit):
                    tail=body.split(submit,1)[1]
                    self.assertLess(tail.index('UpdateNavigationChrome();'),tail.index('StatusText().Text('))
                    before_chrome=tail[:tail.index('UpdateNavigationChrome();')]
                    expected=('if(side!=ActiveWindowTab().model.activePane)return;'
                              if name=='OnLoadPreviousFiles' else
                              'side==ActiveWindowTab().model.activePane')
                    self.assertIn(expected,before_chrome)

    def test_continuation_completion_refreshes_before_terminal_and_early_return_paths(self):
        result=CODE.split('void MainWindow::OnNativeResult(',1)[1].split('void MainWindow::OnNativeChange(',1)[0]
        before=result.split('if(completed.kind==Kind::NoChange)',1)[0]
        self.assertIn('if(completed.active&&continuation)UpdateNavigationChrome();',before)

    def test_history_completion_only_reports_for_its_current_view(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        body = CODE.split("void MainWindow::OnNativeResult(", 1)[1]
        begin = body.index("        const bool pageStatusOwner=")
        end = body.index("        if(completed.kind==Kind::Extended){\n            if(completed.active){", begin)
        fixture = Path(__file__).with_name("native_history_status.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-history-status-") as folder:
            tmp = Path(folder)
            (tmp / "history-status.inc").write_text(body[begin:end], encoding="utf-8")
            exe = tmp / "probe.exe"
            result = subprocess.run([compiler, "-std=c++20", "-I", str(tmp),
                                     str(fixture), "-o", str(exe)], capture_output=True,
                                    text=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 12)


if __name__=='__main__':unittest.main()
