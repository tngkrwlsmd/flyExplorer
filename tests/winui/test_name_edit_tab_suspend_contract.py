"""Execute the actual suspended-tab cleanup with an open name editor."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class NameEditTabSuspend(unittest.TestCase):
    def test_name_editor_only_handles_live_unhandled_keys(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/FileToolbar.xaml.cpp").read_text(encoding="utf-8-sig")
        start=source.index("void FileToolbar::OnNameKeyDown(")
        end=source.index("void FileToolbar::OnToggleLeftFilter(",start)
        fixture=Path(__file__).with_name("native_name_editor_key_routing.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-name-editor-key-") as tmp:
            folder=Path(tmp)
            (folder/"name-editor-key-routing.inc").write_text(source[start:end],encoding="utf-8")
            exe=folder/"probe.exe"
            build=subprocess.run([cc,"-std=c++20","-I",tmp,str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),6)

    def test_returning_to_old_tab_does_not_restore_armed_name_edit(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        start = source.index("    void MainWindow::SuspendActiveWindowTab()")
        end = source.index("    void MainWindow::ApplyPaneSplitLayout()", start)
        code = r"""
#include <iostream>
#include <optional>
#include <string>
struct MainWindow {
 struct Draft {int owner;};
 std::optional<Draft> mPendingNameEdit;
 int active=0,previewCancels=0;
 struct Bar {
  int ended=0;
  bool open=false;
  std::wstring text;
  void EndNameEdit(){++ended;open=false;text.clear();}
 } bar;
 struct FileOps{void invalidateRenameOwnerOnNavigation(){}} mFileOperations;
 struct Search{void invalidate(){}} mSearchController;
 struct Nav{void suspend(int){}} nav,*mShellNavigation=&nav;
 struct Detail{void cancel(int){}} mFileDetails;
 struct Restore{void reset(int){}} mWorkspaceRestore;
 struct List {struct Reveal {void clear(){}} fileCommandReveal;void invalidate(){}};
 struct State {int model=0;List fileLists[2];} state;
 State& ActiveWindowTab(){return state;}
 Bar* fileBar(){return &bar;}
 void CancelTextPreview(){++previewCancels;}
 void ResetInterruptedSearchPresentation(wchar_t const*){}
 void SuspendActiveWindowTab();
};
""" + source[start:end] + r"""
int main(){
 int fails=0;
 auto check=[&](bool pass,const char* label){if(!pass)std::cout<<"FAIL "<<label<<'\n';fails+=!pass;};
 MainWindow w;
 w.mPendingNameEdit=MainWindow::Draft{0};w.bar.open=true;w.bar.text=L"old";
 w.SuspendActiveWindowTab();w.active=1;
 check(!w.mPendingNameEdit&&!w.bar.open&&w.bar.text.empty()&&w.bar.ended==1,
       "departing window invalidates draft and clears toolbar");
 w.SuspendActiveWindowTab();w.active=0;
 check(!w.mPendingNameEdit&&!w.bar.open&&w.bar.ended==1,
       "round trip cannot arm stale draft and does not reclear untouched editor");
 w.mPendingNameEdit=MainWindow::Draft{0};w.bar.open=true;w.bar.text=L"new";
 check(w.mPendingNameEdit&&w.bar.open&&w.bar.text==L"new"&&w.previewCancels==2,
       "new draft and navigation cleanup still work");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            unit.write_text(code, encoding="utf-8")
            build = subprocess.run([cc, "-std=c++17", str(unit), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
