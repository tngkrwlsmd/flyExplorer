"""Exercise the file-command success footer with a denied or accepted refresh."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


class FileCommandRefreshRejection(unittest.TestCase):
    def test_denied_refresh_keeps_the_success_outcome(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        app=(ROOT/"app/winui/m21_commands.cpp").read_text(encoding="utf-8-sig")
        source=app.split("void MainWindow::OnFileCommandCompleted(",1)[1]
        a=source.index("\n QueuePidl(side,")
        if "\n const auto pendingBefore=" in source[:a]:
            a=source.rindex("\n const auto pendingBefore=",0,a)
        b=source.index("\n}",a)
        fixture=r'''
#include <cstdint>
#include <string>
#include <iostream>
#include <vector>
using hstring=std::wstring;
namespace fxfile::shellnav {
 struct Location {explicit Location(int){}};
 enum class NavigationAction {Refresh};
}
struct Tab {struct Snapshot {int folder=1;}; Snapshot snapshot() const{return {};}};
struct Pane {std::size_t active=0;std::vector<Tab> tabs{1};
 std::vector<std::uint64_t> pending{0};};
struct RowNotice {bool cleared=false;void clear(){cleared=true;}};
struct Window {struct FileList{RowNotice fileCommandReveal;} fileLists[1];};
struct Host {
 Pane pane;
 Window window;
 bool accept=false;
 std::wstring status,saved;
 Window& ActiveWindowTab(){return window;}
 Host& StatusText(){return *this;}
 void Text(std::wstring const& msg){status=msg;}
 void QueuePidl(int,fxfile::shellnav::Location,fxfile::shellnav::NavigationAction){
  if(accept)pane.pending[0]=48;
  status=accept?L"loading":L"error";
 }
 void run(bool originActive) {
  int side=0;
  const std::wstring message=L"created";
  auto rememberOrigin=[&](std::wstring const& msg){saved=msg;};
  saved=message;status=message;
  END
 }
};
int main(){
 Host denied, allowed, prior;
 denied.run(true);
 allowed.accept=true;allowed.run(true);
 prior.pane.pending[0]=7;prior.run(true);
 if(denied.saved.find(L"created")!=0||denied.status!=denied.saved||
    denied.saved==L"created"||!denied.window.fileLists[0].fileCommandReveal.cleared)
    return 1;
 if(allowed.status!=L"loading"||allowed.saved!=L"created"||
    allowed.window.fileLists[0].fileCommandReveal.cleared)return 2;
 if(prior.status.find(L"created")!=0||prior.pane.pending[0]!=7)return 3;
}
'''.replace("  END",source[a:b])
        with tempfile.TemporaryDirectory() as d:
            cpp,exe=Path(d)/"host.cpp",Path(d)/"host"
            cpp.write_text(fixture,encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                           check=True,capture_output=True,text=True)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,"completion case %s" % result.returncode)


if __name__=="__main__":
    unittest.main()
