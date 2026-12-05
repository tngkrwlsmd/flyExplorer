"""Host-run the production selected-row gates without opening a Shell menu."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ExternalContextRows(unittest.TestCase):
    def test_launch_and_status_reject_reused_rows(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT / "app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        body = source.split("void MainWindow::ShowExternalWindowsContextMenu(", 1)[1]
        launch = body[body.index("   auto row=list.SelectedItems().GetAt(i)"):
                      body.index("   path=indexed->parsingName;")]
        completion = body[body.index("         auto row=value.try_as<ListViewItem>();"):
                          body.index("         actualSelection.push_back(indexed->parsingName);")]
        host = r'''
#include <cstdint>
#include <iostream>
#include <string>
struct ListViewItem {
 template<class T> T try_as()const{return {};}
 explicit operator bool()const{return true;}
 std::uint64_t Tag()const{return 91;}
};
struct Result {
 ListViewItem GetAt(int)const{return {};}
};
struct View {Result SelectedItems()const{return {};}};
struct Item {std::wstring parsingName=L"new target";bool isFileSystem()const{return true;}};
struct Session {
 Item value;
 Item const* indexedItem(std::size_t)const{return &value;}
};
namespace winrt{template<class T>T unbox_value(std::uint64_t v){return v;}}
using winrt::unbox_value;
struct Status {void Text(wchar_t const*){}};
Status StatusText(){return {};}
struct Window {
 bool member=true;
 std::wstring rendered=L"new target";
 bool IsCurrentRenderedFileRow(int,View const&,ListViewItem const&,
                             std::uint64_t,std::wstring const& path){
     return member&&rendered==path;
 }
 void launch(bool& called){
  [[maybe_unused]] int side=0,i=0;View list;Session session;
  LAUNCH
  called=true;
 }
};
void completion(Window* ui,bool& called){
 [[maybe_unused]] int side=0;
 [[maybe_unused]] View selection;
 ListViewItem value;
 int tab=0;struct {Session tabs[1];} pane;
 COMPLETION
 called=true;
}
int main(){
 Window w;
 bool outcomes[6]{};
 w.launch(outcomes[0]);completion(&w,outcomes[1]);
 w.member=false;
 w.launch(outcomes[2]);completion(&w,outcomes[3]);
 w.member=true;w.rendered=L"old target";
 w.launch(outcomes[4]);completion(&w,outcomes[5]);
 for(bool b:outcomes)std::cout<<b;
 return outcomes[0]&&outcomes[1]&&!outcomes[2]&&!outcomes[3]&&
    !outcomes[4]&&!outcomes[5]?0:1;
}
'''.replace("LAUNCH", launch).replace("COMPLETION", completion)
        with tempfile.TemporaryDirectory() as d:
            cpp, exe = Path(d) / "host.cpp", Path(d) / "host"
            cpp.write_text(host, encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                           check=True,capture_output=True,text=True)
            result = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
