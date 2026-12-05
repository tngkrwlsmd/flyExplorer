"""Exercise the real file clipboard writer with a synthetic Win32 API."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FileClipboardWriteError(unittest.TestCase):
    def test_failed_win32_operations_cannot_report_success(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler not available")
        src = (ROOT / "src/base/shell_clipboard_core.cpp").read_text(encoding="utf-8")
        writer = src[src.index("DWORD write(HWND"):src.index("DWORD writePathsText(")]
        host = r"""
#include <cstring>
#include <iostream>
#include <vector>
using DWORD=unsigned;
using UINT=unsigned;
using HWND=int;
using HGLOBAL=void*;
constexpr DWORD ERROR_SUCCESS=0, ERROR_INVALID_PARAMETER=87, ERROR_NOT_ENOUGH_MEMORY=8,
 ERROR_NOT_SUPPORTED=50, ERROR_BUSY=170, ERROR_ACCESS_DENIED=5, ERROR_WRITE_FAULT=29;
constexpr UINT GMEM_MOVEABLE=2, CF_HDROP=15, DROPEFFECT_MOVE=2, DROPEFFECT_COPY=1, effectType=99;
struct Payload { bool move=false; };
enum Phase { Good, Empty, File, Effect };
Phase phase;
DWORD error;
int closed, freed, offered, allocations;
unsigned char memory[2][64];
bool IsWindow(HWND h){return h==1;}
bool encode(Payload const&,std::vector<unsigned char>& x){x={1,2,3};return true;}
HGLOBAL GlobalAlloc(UINT,std::size_t){return memory[allocations++];}
void GlobalFree(HGLOBAL){++freed;}
void* GlobalLock(HGLOBAL h){return h;}
void GlobalUnlock(HGLOBAL){}
UINT RegisterClipboardFormatW(wchar_t const*){return effectType;}
bool OpenClipboard(HWND){return true;}
bool EmptyClipboard(){return phase!=Empty;}
void CloseClipboard(){++closed;}
DWORD GetLastError(){return error;}
HGLOBAL SetClipboardData(UINT t,HGLOBAL h){
 if(t==effectType)++offered;
 return (phase==File&&t==CF_HDROP)||(phase==Effect&&t==effectType)?nullptr:h;
}
""" + writer + r"""
int main(){
 int fail=0;
 auto check=[&](Phase s,DWORD last,DWORD expected,int released,int effects){
  phase=s;error=last;closed=freed=offered=allocations=0;
  const auto got=write(1,Payload{true});
  const bool pass=got==expected&&closed==1&&freed==released&&offered==effects;
  if(!pass) std::cout<<"phase "<<s<<" returned "<<got<<", freed "<<freed<<", effect "<<offered<<'\n';
  fail+=!pass;
 };
 check(Good,0,0,0,1);
 check(Empty,0,ERROR_ACCESS_DENIED,2,0);
 check(File,0,ERROR_WRITE_FAULT,2,0);
 check(File,123,123,2,0);
 check(Effect,0,ERROR_WRITE_FAULT,1,1);
 check(Effect,456,456,1,1);
 check(Good,0,0,0,1);
 return fail?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            cpp.write_text(host, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", str(cpp), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
