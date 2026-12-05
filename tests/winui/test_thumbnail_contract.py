"""Bounded shell image thumbnail safety and render contracts."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
R=Path(__file__).resolve().parents[2]
def src(name):return (R/name).read_text(encoding="utf-8")
class ThumbnailContract(unittest.TestCase):
 def test_render_cache_distinguishes_thumbnail_sizes_and_view_modes(self):
  compiler=shutil.which("g++")
  if not compiler:
   self.skipTest("host C++ compiler unavailable")
  app=src("app/winui/MainWindow.xaml.cpp")
  body=app.split("void MainWindow::ScheduleFileDetails(",1)[1]
  start=body.index("        const auto requestedView=")
  end=body.index("        auto const& folder=",start)
  harness=r'''
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>
#include "file_list_state.h"
using namespace fxfile::previewlist;
struct Root {
 Root XamlRoot()const{return *this;}
 explicit operator bool()const{return true;}
 double RasterizationScale()const{return 1.0;}
};
struct Window {
 PaneState fileLists[2];
 struct Active {
  bool running=false;
  bool inFlight(int side,std::uint64_t ticket,std::uint64_t route,
                std::size_t tab,std::size_t count) const {
   return running&&side==0&&ticket==1&&route==4&&tab==0&&count==1;
  }
 } mFileDetails;
 Root RootShell()const{return {};}
 Window& ActiveWindowTab(){return *this;}
 bool schedules(int side,std::uint64_t route,std::size_t tab,bool force) {
    bool requested=false;
    const std::vector<int> items{1};
    auto evaluate=[&]{
''' + body[start:end] + r'''
        (void)thumbnailPixels;
        requested=true;
    };
    evaluate();
    return requested;
 }
};
int main() {
 Window w;
 auto& pane=w.fileLists[0];
 pane.begin(4,0);
 pane.details.resize(1);
 pane.visualPixels=64;
 pane.viewMode=FileViewMode::LargeIcons;
'''
  if "std::uint32_t detailThumbnailPixels" in src("app/winui/file_list_state.h"):
   harness+=" pane.detailThumbnailPixels=96; pane.detailViewMode=FileViewMode::LargeIcons;\n"
  harness+=r'''
 int failed=0;
 auto check=[&](bool ok,char const* label){
    std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n'; failed+=!ok;
 };
 check(!w.schedules(0,4,0,false),"same icon view reuses completed visuals");
 check(w.schedules(0,4,0,true),"explicit refresh bypasses cached visuals");
 pane.viewMode=FileViewMode::ExtraLargeIcons;
 check(w.schedules(0,4,0,false),"equal icon size with larger thumbnail must reschedule");
 pane.visualPixels=32;
 pane.viewMode=FileViewMode::MediumIcons;
'''
  if "std::uint32_t detailThumbnailPixels" in src("app/winui/file_list_state.h"):
   harness+=" pane.detailThumbnailPixels=48; pane.detailViewMode=FileViewMode::Content;\n"
  harness+=r'''
 check(w.schedules(0,4,0,false),"equal icon and thumbnail dimensions must distinguish different view modes");
 check(w.schedules(0,5,0,false),"different route must reschedule");
 check(w.schedules(1,4,0,false),"other pane has an independent visual cache");
 pane.viewMode=FileViewMode::LargeIcons;
 pane.detailViewMode=FileViewMode::LargeIcons;
 pane.visualPixels=64;
 pane.detailThumbnailPixels=96;
 pane.details.clear();
 w.mFileDetails.running=true;
 check(!w.schedules(0,4,0,false),"matching pending request is not canceled and replaced");
 check(w.schedules(0,4,0,true),"forced refresh replaces a pending request");
 check(w.schedules(0,5,0,false),"a new route launches while another is pending");
 check(w.schedules(0,4,1,false),"a different tab launches while another is pending");
 pane.detailThumbnailPixels=48;
 check(w.schedules(0,4,0,false),"a different scale launches while another is pending");
 pane.detailThumbnailPixels=96;
 w.mFileDetails.running=false;
 check(w.schedules(0,4,0,false),"an undelivered or canceled completion can retry");
 return failed?1:0;
}
'''
  with tempfile.TemporaryDirectory(prefix="fly-thumb-render-key-") as folder:
   tmp=Path(folder)
   unit,exe=tmp/"cache.cpp",tmp/"cache.exe"
   unit.write_text(harness,encoding="utf-8")
   cc=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                      "-I",str(R/"app/winui"),str(unit),"-o",str(exe)],
                     capture_output=True,text=True,timeout=45)
   self.assertEqual(cc.returncode,0,cc.stdout+cc.stderr)
   result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=15)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr)
   self.assertEqual(result.stdout.count("PASS "),12)

 def test_both_row_presentations_reject_stale_visual_view_mode(self):
  compiler=shutil.which("g++")
  if not compiler:
   self.skipTest("host C++ compiler unavailable")
  app=src("app/winui/MainWindow.xaml.cpp")
  fill=app.split("void MainWindow::FillFiles(",1)[1].split("void MainWindow::",1)[0]
  gates=[line.strip() for line in fill.splitlines()
         if line.strip().startswith("if(iconMeta")]
  self.assertEqual(len(gates),2)
  harness=r'''
#include "file_list_state.h"
using namespace fxfile::previewlist;
int main() {
 PaneState state;
 FileDetail asset;
 state.viewMode=FileViewMode::LargeIcons;
 state.detailViewMode=FileViewMode::Details;
 bool useVisual=false;
 auto const* iconMeta=&asset;
'''
  for gate in gates:
   harness+=" useVisual=false; "+gate+" useVisual=true; } if(useVisual)return 1;\n"
  harness+=" state.detailViewMode=state.viewMode;\n"
  for gate in gates:
   harness+=" useVisual=false; "+gate+" useVisual=true; } if(!useVisual)return 2;\n"
  harness+=" iconMeta=nullptr;\n"
  for gate in gates:
   harness+=" useVisual=false; "+gate+" useVisual=true; } if(useVisual)return 3;\n"
  harness+="}\n"
  with tempfile.TemporaryDirectory(prefix="fly-thumb-render-owner-") as folder:
   tmp=Path(folder)
   unit,exe=tmp/"render.cpp",tmp/"render.exe"
   unit.write_text(harness,encoding="utf-8")
   cc=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                      "-I",str(R/"app/winui"),str(unit),"-o",str(exe)],
                     capture_output=True,text=True,timeout=45)
   self.assertEqual(cc.returncode,0,cc.stderr)
   result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=15)
   self.assertEqual(result.returncode,0,f"visual render ownership case {result.returncode}")

 def test_in_flight_detail_request_lives_only_through_worker_or_delivery(self):
  compiler=shutil.which("g++")
  if not compiler:
   self.skipTest("host C++ compiler unavailable")
  worker=src("app/winui/file_detail_controller.cpp")
  start=worker.index("namespace fxfile::previewdetail {")
  before_work=worker.index("            using FileDetail=",start)
  after_work=worker.index("            if(cancelToken->load())return;\n            Completion result",before_work)
  # Keep the real validation and delivery; avoid running any Shell reads.
  body=worker[start:before_work].replace("std::thread(", "TestThread(")
  body+="            std::vector<fxfile::previewlist::FileDetail> details;\n"
  body+=worker[after_work:]
  fixture=Path(__file__).with_name("native_thumbnail_request_lifetime.cpp")
  with tempfile.TemporaryDirectory(prefix="fly-thumb-inflight-") as folder:
   root=Path(folder)
   (root/"detail-request.inc").write_text(body,encoding="utf-8")
   exe=root/"probe.exe"
   built=subprocess.run([compiler,"-std=c++20","-I",str(R/"app/winui"),
                         "-I",str(root),str(fixture),"-o",str(exe)],
                        capture_output=True,text=True,timeout=45)
   self.assertEqual(built.returncode,0,built.stderr)
   ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
   self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
   self.assertEqual(ran.stdout.count("PASS "),8)

 def test_completion_checks_the_requested_view_before_rebuilding_rows(self):
  app=src("app/winui/MainWindow.xaml.cpp")
  body=app.split("void MainWindow::ScheduleFileDetails(",1)[1].split(
      "void MainWindow::OnNameColumnWidthChanged(",1)[0]
  self.assertIn("[weak,requestedView](fxfile::previewdetail::FileDetailController::Completion",body)
  self.assertLess(body.index(".viewMode!=requestedView"),body.index("ui->FillFiles(side)"))

 def test_thumbnail_handler_stays_in_one_shot_owned_shell_child(self):
  helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
  for token in ('L"--file-thumbnail"','GetFileAttributesW(part.c_str())',
                'IShellItemImageFactory','SIIGBF_THUMBNAILONLY',
                'GetDIBits','exactWrite(output,pixels.data()'):
   self.assertIn(token,helper)
  app=src("app/winui/MainWindow.xaml.cpp")
  self.assertNotIn("IShellItemImageFactory",app)
  self.assertNotIn("SHGetFileInfoW",app)
 def test_network_and_removable_thumbnail_validation_stays_inside_owned_child(self):
  client=src("src/base/shell_thumbnail_core.cpp")
  helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
  self.assertIn("thumbnailCandidate",client)
  self.assertNotIn("GetDriveTypeW",client)
  self.assertNotIn("GetFileAttributesW",client)
  self.assertIn(r'value.rfind(L"\\\\?\\",0)==0',client)
  self.assertIn(r'value.rfind(L"\\\\.\\",0)==0',client)
  self.assertIn(
      "fxfile::shelltransfer::transferDriveRoot(source,root)",helper)
  self.assertIn("driveType!=DRIVE_FIXED&&driveType!=DRIVE_REMOVABLE&&",helper)
  self.assertIn("driveType!=DRIVE_REMOTE",helper)
  self.assertIn("GetFileAttributesW(part.c_str())",helper)
  self.assertIn("GetFileAttributesExW(path.c_str()",helper)

 def test_virtual_provider_thumbnail_stays_in_exact_owned_visual_helper(self):
  assoc=src("src/base/shell_assoc_type_core.cpp")
  helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
  worker=src("app/winui/file_detail_controller.cpp")
  wire=src("src/base/shell_visual_wire.h")
  for token in ("thumbnailHints","kMaxThumbnailItems",
                "JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE",
                "PROC_THREAD_ATTRIBUTE_HANDLE_LIST"):
   self.assertIn(token,assoc)
  for token in ("SHCreateItemFromIDList(","IShellItemImageFactory",
                "SIIGBF_THUMBNAILONLY",
                "thumbnailWidth,thumbnailHeight",
                "static_cast<std::uint32_t>(thumbnail.size())"):
   self.assertIn(token,helper)
  for token in ("shellThumbnailHints","shellVisual.thumbnailBgra",
                "request.shellProviderRoot"):
   self.assertIn(token,worker)
  for token in ("kMaxThumbnailItems=4","kWantThumbnail=1u",
                "thumbnailPixelBytes"):
   self.assertIn(token,wire)

 def test_bounded_worker_and_stale_route_guards_preserved(self):
  client=src("src/base/shell_thumbnail_core.cpp")
  for token in ('timeoutMs<200','timeoutMs>10000','requestedPixels<16',
                'requestedPixels>128','GetTickCount64',
                'PeekNamedPipe','TerminateProcess(process.value',
                'filename()!=L"FlyShellIsolationHelper.exe"',
                'width>128','height>128'):
   self.assertIn(token,client)
  app=src("app/winui/MainWindow.xaml.cpp")
  worker=src("app/winui/file_detail_controller.cpp")
  for token in ('thumbnailBudget<4','request.viewMode==FileViewMode::MediumIcons||',
                'request.viewMode==FileViewMode::LargeIcons',
                'fxfile::thumbnail::query('):
   self.assertIn(token,worker)
  for token in ('L"Windows Shell image thumbnail"',
                'ActiveWindowTab().fileLists[side].accepts('):
   self.assertIn(token,app)
  template=src("app/winui/flyExplorer.project-template.xml")
  self.assertIn("shell_thumbnail_core.cpp",template)
if __name__=="__main__":unittest.main()
