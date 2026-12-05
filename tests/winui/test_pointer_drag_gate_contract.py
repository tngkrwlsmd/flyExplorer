"""Exercise the actual drag timer gate without OS pointer or file access."""
from pathlib import Path
import shutil
import tempfile
import subprocess
import unittest

s = (Path(__file__).resolve().parents[2] / "app/winui/m23_drag.cpp").read_text(
    encoding="utf-8-sig")
poll=s.split('void MainWindow::PollFileRowPointerDrag(){',1)[1].split('std::wstring MainWindow::CurrentPointerDragPath',1)[0].split(
    'fire_and_forget MainWindow::StartFileRowDragAsync',1)[0].strip().removesuffix('}')
fixture=r'''
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>
struct POINT { int x,y; };
enum {VK_LBUTTON,SM_CXDRAG,SM_CYDRAG};
int GetAsyncKeyState(int){return 0x8000;}
bool GetCursorPos(POINT* p){*p={10,10};return true;}
int GetSystemMetrics(int){return 4;}
struct ListViewItem {
 bool valid=true;
 explicit operator bool()const{return valid;}
 std::uint64_t Tag()const{return 7;}
 template<class T> T try_as()const{return T{valid};}
};
template<class T> T unbox_value(std::uint64_t v){return v;}
bool traceOwnedDrag(){return false;}
struct Status {void Text(wchar_t const*){}};
struct MainWindow{
 bool mFileRowPointerArmed=true;
 std::wstring owner=L"original", mFileRowPointerPath=L"original";
 int mFileRowPointerSide=0;
 int starts=0,mFileRowPointerScreenX=0,mFileRowPointerScreenY=0;
 unsigned mFileRowPointerId=99,mFileRowPointerLogical=7;
 ListViewItem mFileRowPointerElement;
 void ResetFileRowPointerDrag(){mFileRowPointerArmed=false;}
 void StartFileRowDragAsync(ListViewItem const&,unsigned){++starts;}
 void StartFileRowDragAsync(ListViewItem const&,unsigned,int,std::uint64_t,std::wstring){++starts;}
 std::wstring CurrentPointerDragPath(int,ListViewItem const&,std::uint64_t){return owner;}
 Status StatusText(){return {};}
 void Poll(){
 POLL
 }
};
int main(){
 MainWindow owned, replaced, reused;
 replaced.owner.clear(); reused.owner=L"reused";
 owned.Poll(); replaced.Poll(); reused.Poll();
 std::cout<<"owned "<<owned.starts<<"; replaced "<<replaced.starts
          <<"; reused "<<reused.starts<<"\n";
 return owned.starts==1&&replaced.starts==0&&reused.starts==0?0:1;
}
'''.replace('POLL',poll)
class PointerDragGate(unittest.TestCase):
    def test_timer_rechecks_replaced_or_reused_source(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        with tempfile.TemporaryDirectory() as td:
            unit, exe = Path(td) / "repro.cpp", Path(td) / "repro"
            unit.write_text(fixture, encoding="utf-8")
            subprocess.run([compiler, "-std=c++20", str(unit), "-o", str(exe)],
                           check=True, capture_output=True, text=True)
            result = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
