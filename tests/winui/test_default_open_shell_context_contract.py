"""Host-run the default-app completion guard without calling a launcher."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


class DefaultOpenShellContext(unittest.TestCase):
    def test_same_file_path_does_not_own_another_shell_folder(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        a=src.index("                [weak,context]{",src.index("const auto start=mFileOpen.request("))
        b=src.index("                [weak,context,openedPath",a)
        guard=src[a:b].strip().removesuffix(",")
        host=r'''
#include <string>
struct Context {unsigned windowTabIdentity=1, tab=2, route=9;int side=0;
 std::wstring visibleFolder=L"same path",visibleShellFolder=L"shell item";};
struct Window {unsigned identity=1;struct Model {int activePane=0;} model;};
struct WindowHost {Window window;Context live;bool mClosing=false;
 Window& ActiveWindowTab(){return window;}
 Context FileOperationContext(int){return live;}
};
struct Weak{WindowHost* ptr;auto get()const{return ptr;}};
int main(){
 WindowHost host;Weak weak{&host};Context context;
 auto owns=GUARD;
 if(!owns())return 1;
 host.live.visibleShellFolder=L"replacement shell item";
 if(owns())return 2;
 host.live.visibleShellFolder=context.visibleShellFolder;
 host.live.visibleFolder=L"another path";
 if(owns())return 3;
 host.live.visibleFolder=context.visibleFolder;
 host.window.identity=3;
 if(owns())return 4;
}
'''.replace("GUARD",guard)
        with tempfile.TemporaryDirectory() as d:
            cpp,exe=Path(d)/"guard.cpp",Path(d)/"guard"
            cpp.write_text(host,encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                           check=True,capture_output=True,text=True)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,"owner case "+str(result.returncode))

if __name__=="__main__":
    unittest.main()
