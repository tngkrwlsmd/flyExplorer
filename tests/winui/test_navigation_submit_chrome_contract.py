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

    def test_same_folder_completion_replaces_only_its_own_loading_notice(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=CODE.split("void MainWindow::OnNativeResult(",1)[1]
        start=code.index("        if(completed.kind==Kind::NoChange){")
        finish=code.index("        // Completion.active",start)
        body=code[start:finish]
        owner="        const bool ownsLoadingNotice="
        if owner in code:
            offset=code.index(owner)
            body=code[offset:code.index("#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)",offset)]+body
        fixture=Path(__file__).with_name("native_navigation_nochange_status.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-nochange-status-") as tmp:
            root=Path(tmp)
            (root/"navigation-nochange.inc").write_text(body,encoding="utf-8")
            exe=root/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                  "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),12)

    def test_delayed_toolbar_navigation_respects_confirmation_and_close(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start = CODE.index("    void MainWindow::OnBackClicked(")
        end = CODE.index("    bool MainWindow::AddressSuggestionsMatchEdit(", start)
        fixture = Path(__file__).with_name("native_navigation_button_input.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-nav-button-input-") as folder:
            tmp = Path(folder)
            (tmp / "navigation-button-input.inc").write_text(CODE[start:end], encoding="utf-8")
            exe = tmp / "probe.exe"
            result = subprocess.run([compiler, "-std=c++20", "-I", str(tmp),
                                     str(fixture), "-o", str(exe)], text=True,
                                    capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 15)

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
            self.assertEqual(result.stdout.count("PASS "), 25)


if __name__=='__main__':unittest.main()
