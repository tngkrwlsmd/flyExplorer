"""Run the production transfer completion gate against synthetic reports."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TransferCompletionCancel(unittest.TestCase):
    def test_late_preflight_cancel_and_duplicate_completion(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        cpp = (ROOT / "app/winui/file_operation_controller.cpp").read_text(encoding="utf-8")
        start = cpp.index("FileOperationController::TransferDisposition\n")
        code = cpp[start:cpp.index("FileOperationController::StartStatus", start)]
        h = (ROOT / "app/winui/file_operation_controller.h").read_text(encoding="utf-8")
        signature = h[h.index("    TransferDisposition acceptTransfer("):].split(";", 1)[0] + ";"
        source = r"""
#include <atomic>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <mutex>
#include <optional>
#include <vector>
constexpr int ERROR_SUCCESS=0, ERROR_ALREADY_EXISTS=183, ERROR_CANCELLED=1223;
namespace fxfile::shelltransfer {
 enum class Kind { Move, Recycle };
 enum class Collision { Reject, KeepBoth };
 struct Request { Collision collision=Collision::Reject;Kind kind=Kind::Move; };
 struct Report { int error=ERROR_ALREADY_EXISTS;bool aborted=false;std::vector<int> collisions{4}; };
 struct Progress {std::atomic<bool> cancel{false};};
}
using namespace fxfile::shelltransfer;
struct FileOperationController {
 using Context=int;
 enum class TransferDisposition { Ignored, StaleContext, NeedsCollisionConfirmation, Failed, Succeeded };
 struct TransferCompletion {unsigned ticket=1;Context context=7;Request request;Report report;unsigned skippedCollisions=0;};
 struct PendingTransfer {Request request;Context context;std::vector<int> collisions;unsigned skipped;std::uint64_t token=0;};
 struct State {
  std::mutex mutex;bool closing=false,restoreInFlight=false,busy=true;
  unsigned epoch=1;std::uint64_t confirmationSerial=0;std::optional<PendingTransfer> pending;
  std::shared_ptr<Progress> progress=std::make_shared<Progress>();
 } state,*state_=&state;
 static bool sameContext(int a,int b){return a==b;}
 static bool sameTransferConfirmationContext(int a,int b){return a==b;}
""" + signature + r"""
};
""" + code + r"""
int main(){
 using C=FileOperationController;using D=C::TransferDisposition;
 int failed=0;
 auto check=[&](bool pass,const char* name){if(!pass) std::cout<<"FAIL "<<name<<'\n';failed+=!pass;};
 { C c;C::TransferCompletion r;
   check(c.acceptTransfer(r,7)==D::NeedsCollisionConfirmation&&c.state.pending->token==1,"first collision");
   check(c.acceptTransfer(r,7)==D::Ignored&&c.state.pending->token==1,"duplicate cannot replace token"); }
 { C c;C::TransferCompletion r;c.state.progress->cancel=true;
   check(c.acceptTransfer(r,7)==D::Failed&&!c.state.pending&&!c.state.busy&&r.report.aborted&&
         r.report.error==ERROR_CANCELLED,"late preflight canceled"); }
 { C c;C::TransferCompletion r;c.state.progress->cancel=true;r.report.error=ERROR_SUCCESS;r.report.collisions.clear();
   check(c.acceptTransfer(r,7)==D::Succeeded&&!r.report.aborted,"worker success remains truthful");
   check(c.acceptTransfer(r,7)==D::Ignored,"duplicate success"); }
 { C c;C::TransferCompletion r;r.ticket=2;
   check(c.acceptTransfer(r,7)==D::Ignored&&c.state.busy,"wrong ticket ignored"); }
 { C c;C::TransferCompletion r;
   check(c.acceptTransfer(r,8)==D::StaleContext&&!c.state.pending,"different context"); }
 return failed?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            src.write_text(source, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++20", str(src), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
