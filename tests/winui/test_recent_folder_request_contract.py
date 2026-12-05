"""Check the navigation history write gate with synthetic accepted requests."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class RecentFolderRequest(unittest.TestCase):
    def test_late_navigation_cannot_repopulate_old_history(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        control = (ROOT / "app/winui/recent_activity_controller.h").read_text(encoding="utf-8")
        # Path validation is Windows-specific; this probe uses one fixed synthetic path.
        start = control.index(" static bool acceptable(")
        end = control.index(" void recordFile(", start)
        control = control[:start] + " static bool acceptable(std::wstring const&) {return true;}\n" + control[end:]
        ui = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        submit = "\n".join(line.strip() for line in ui.splitlines()
                           if "mRecentActivity.trackFolderNavigation(side,id);" in line)
        if submit:
            self.assertEqual(submit.count("trackFolderNavigation("), 2)
        result = ui.split("void MainWindow::OnNativeResult(", 1)[1].split(
            "void MainWindow::OnNativeChange(", 1)[0]
        gate = re.search(r"const bool recordRecentFolder=[^;]+;", result)
        write = next(line.strip() for line in result.splitlines()
                     if "mRecentActivity.recordFolder(path);" in line)
        host = control.replace("#pragma once\n", "", 1) + r"""
#include <iostream>
using fxfile::previewactivity::RecentActivityController;
void submit(RecentActivityController& mRecentActivity,int side,std::uint64_t id) {
""" + ("mRecentActivity.trackFolderNavigation(side,id);" if submit else "") + r"""
}
void complete(RecentActivityController& mRecentActivity,int side,std::uint64_t id) {
 struct Completed {int side;std::uint64_t request;} completed{side,id};
 const std::wstring path=L"synthetic";
""" + (gate.group(0) if gate else "") + write + r"""
}
int main(){
 int failures=0;
 auto check=[&](bool pass,const char* name){
  if(!pass)std::cout<<"FAIL "<<name<<'\n';failures+=!pass;
 };
 RecentActivityController c;
 submit(c,0,1);c.enable(true);complete(c,0,1);
 check(c.folders().empty(),"submitted before opt-in");
 c.clear();submit(c,0,2);c.enable(false);c.enable(true);complete(c,0,2);
 check(c.folders().empty(),"off and on");
 c.clear();submit(c,0,3);c.clear();complete(c,0,3);
 check(c.folders().empty(),"clear while pending");
 c.clear();submit(c,0,4);submit(c,1,5);complete(c,0,4);complete(c,1,5);
 check(c.folders().size()==1&&c.folders()[0].visits==2,"both panes retain valid requests");
 if(c.folders().empty())return 1;
 submit(c,0,6);c.removeFolder(L"synthetic");complete(c,0,6);
 check(c.folders().empty(),"removal does not reintroduce folder");
 c.clear();submit(c,0,7);submit(c,0,8);complete(c,0,7);complete(c,1,8);
 check(c.folders().empty(),"superseded request and wrong pane");
 complete(c,0,8);complete(c,0,8);
 check(c.folders().size()==1&&c.folders()[0].visits==1,"new exact request only once");
 return failures?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            src.write_text(host, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", str(src), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
