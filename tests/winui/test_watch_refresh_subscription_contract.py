"""Execute the production completion's watcher rebind decision in a host."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class WatchRefreshSubscription(unittest.TestCase):
    def test_native_watcher_token_survives_same_folder_refresh(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        a=src.index("StatusText().Text(hstring(ActiveWindowTab().fileOperationNotice));")
        a=src.index("\n",a)
        b=src.index("ScheduleOwnedShellProviderVisualCaptureIfNeeded",a)
        host=r'''
#include <iostream>
#include <string>
#include <vector>
enum class Action {Refresh,Open};
struct Result {int side;Action action;};
struct Pane {std::size_t active=0;std::vector<std::wstring> filesystemPaths{L"local"};};
struct Window {struct Model {Pane panes[2];} model;} window;
Window& ActiveWindowTab(){return window;}
bool mOwnedShellNotifyTest;
bool forceSent;
void UpdateWatch(int,bool force){forceSent=force;}
bool run(Result completed,bool testShell,bool hasPath,bool expectForce){
 mOwnedShellNotifyTest=testShell;
 window.model.panes[completed.side].filesystemPaths[0]=hasPath?L"local":L"";
 WATCH
 return forceSent==expectForce;
}
int main(){
 bool ok[]={run({0,Action::Refresh},false,true,false),
            run({1,Action::Refresh},true,true,false),
            run({0,Action::Open},false,true,true),
            run({0,Action::Refresh},true,true,true),
            run({0,Action::Refresh},false,false,true)};
 for(bool pass:ok)std::cout<<pass;
 for(bool pass:ok)if(!pass)return 1;
}
'''.replace("WATCH",src[a:b])
        with tempfile.TemporaryDirectory() as temp:
            cpp, exe=Path(temp)/"watch.cpp",Path(temp)/"watch"
            cpp.write_text(host,encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                           check=True,capture_output=True,text=True)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout)


if __name__=="__main__":
    unittest.main()
