"""Exercise the production CopyFileEx callback without accessing Windows files."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class StagedCopyCancel(unittest.TestCase):
    def test_native_callback_leaves_cleanup_to_identity_guard(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler not available")
        source = (ROOT / "src/base/shell_transfer_core.cpp").read_text(encoding="utf-8")
        callback = source[source.index("struct StagedCopyProgress final"):
                          source.index("void discardOwnedStage(")]
        program = r"""
#include <algorithm>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <iostream>
using DWORD=unsigned;
using HANDLE=int;
using LPVOID=void*;
#define CALLBACK
struct LARGE_INTEGER { long long QuadPart; };
struct Progress { std::atomic<bool> cancel{false}; std::atomic<unsigned> percent{0}; };
struct StageFileIdentity { int id=0; };
constexpr DWORD PROGRESS_CONTINUE=0, PROGRESS_CANCEL=1, PROGRESS_STOP=2, CALLBACK_STREAM_SWITCH=1;
bool readFileIdentity(HANDLE h,StageFileIdentity& id){id.id=h;return h!=0;}
bool readStageIdentity(HANDLE h,StageFileIdentity& id){return readFileIdentity(h,id);}
bool sameStageFile(StageFileIdentity a,StageFileIdentity b){return a.id==b.id;}
""" + callback + r"""
int main(){
 int failures=0;
 auto check=[&](bool pass,const char* name){
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';
  failures+=!pass;
 };
 Progress p;
 StagedCopyProgress value{p,0,1,{4}};
 auto call=[&](DWORD reason,int src,int dst){
  return onStagedCopyProgress({100},{42},{},{},0,reason,src,dst,&value);
 };
 check(call(CALLBACK_STREAM_SWITCH,4,7)==PROGRESS_CONTINUE&&
       value.capturedStage&&value.stageIdentity.id==7&&p.percent==42,"normal");
 p.cancel=true;
 check(call(0,4,7)==PROGRESS_STOP&&value.stageIdentity.id==7,"canceled owned stage");
 value.capturedStage=false;
 check(call(CALLBACK_STREAM_SWITCH,4,0)==PROGRESS_STOP&&
       !value.capturedStage,"canceled unidentified stage");
 p.cancel=false;
 check(call(CALLBACK_STREAM_SWITCH,8,7)==PROGRESS_STOP&&
       value.sourceMismatch,"source replaced");
 return failures?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            cpp.write_text(program, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", str(cpp), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
