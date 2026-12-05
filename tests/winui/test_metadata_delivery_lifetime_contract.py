"""Run the actual metadata worker's delivery gate with a synthetic dispatcher."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class MetadataDeliveryLifetime(unittest.TestCase):
    def test_worker_cancellation_and_duplicate_delivery(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        h = (ROOT / "app/winui/file_metadata_controller.h").read_text(encoding="utf-8")
        h = h.replace('#include "file_list_state.h"', "")
        cpp = (ROOT / "app/winui/file_metadata_controller.cpp").read_text(encoding="utf-8")
        worker = cpp[cpp.index("FileMetadataController::~"):cpp.rindex("} // namespace")]
        code = r"""
#include <chrono>
#include <future>
#include <iostream>
#include <thread>
#include <vector>
namespace fxfile::previewlist {struct FileMetadata {};}
namespace fxfile::isolation {constexpr int kMaxCompleteModelEntries=16;}
constexpr unsigned ERROR_CANCELLED=1223;
""" + h + r"""
namespace fxfile::previewmetadata {
unsigned collectLocalMetadata(std::vector<std::wstring> const& paths,
 const std::shared_ptr<std::atomic_bool>&,
 std::vector<fxfile::previewlist::FileMetadata>& v,bool){v.resize(paths.size());return 0;}
unsigned collectNetworkMetadata(std::vector<std::wstring> const& paths,
 const std::shared_ptr<std::atomic_bool>& token,
 std::vector<fxfile::previewlist::FileMetadata>& v){return collectLocalMetadata(paths,token,v,false);}
""" + worker + r"""
}
int main(){
 using C=fxfile::previewmetadata::FileMetadataController;
 int fails=0;
 auto check=[&](bool yes,const char* s){if(!yes) std::cout<<"FAIL "<<s<<'\n';fails+=!yes;};
 C c;
 unsigned count=0;
 auto start=[&](int side,unsigned id){
  C::Request r;r.side=side;r.route=5;r.ticket=id;r.paths={L"fake"};
  auto ready=std::make_shared<std::promise<C::UiTask>>();
  auto result=ready->get_future();
  if(!c.start(r,[ready](C::UiTask t){ready->set_value(std::move(t));return true;},
       [&](C::Completion){++count;})) throw 1;
  return result.get();
 };
 auto normal=start(0,1);
 auto copy=normal;
 normal(); copy();
 check(count==1,"duplicate completion");
 auto obsolete=start(0,2);
 auto other=start(1,3);
 auto replacement=start(0,4);
 obsolete();other();replacement();
 check(count==3,"replaced job ignored, other pane and replacement finish");
 auto justQueued=start(0,5);
 check(c.inFlight(0,5,5,0)&&!c.inFlight(1,5,5,0)&&!c.inFlight(0,5,6,0),
       "pending launch belongs to exact ticket and pane");
 justQueued={};
 auto drained=[&](unsigned id){
  const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(2);
  while(c.inFlight(0,id,5,0)&&std::chrono::steady_clock::now()<deadline)
      std::this_thread::yield();
  return !c.inFlight(0,id,5,0);
 };
 check(drained(5),"dropped queue entry allows retry");
 C::Request rejected;
 rejected.side=0;rejected.route=5;rejected.ticket=6;rejected.paths={L"fake"};
 auto attempted=std::make_shared<std::promise<void>>();
 auto attempt=attempted->get_future();
 check(c.start(rejected,[attempted](C::UiTask){attempted->set_value();return false;},
               [&](C::Completion){++count;}),"worker starts before rejected post");
 attempt.get();
 check(drained(6),"rejected queue entry allows retry");
 auto close=start(0,7);
 c.prepareForClose();close();
 check(count==3,"queued delivery ignored after close");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            src.write_text(code, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++20", "-pthread", str(src), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
