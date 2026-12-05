"""G01 active-pane status ownership during independent left/right native results."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
MAIN = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
NAV = (ROOT / "app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")


class G01ActivePaneStatusContract(unittest.TestCase):
    def test_start_folder_respects_explicit_location_before_default_lookup(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        a=MAIN.index("    std::filesystem::path StartFolder()")
        b=MAIN.index("\n    }",a)+len("\n    }")
        code=r"""
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <system_error>
static int lookups, frees;
static bool directoryAvailable, parsed;
static wchar_t command[]=L"flyExplorer";
static wchar_t* args[]={command,nullptr,nullptr};
wchar_t const* GetCommandLineW(){return command;}
wchar_t** CommandLineToArgvW(wchar_t const*,int* count){
 *count=args[1]?2:1;return parsed?args:nullptr;
}
void LocalFree(wchar_t**){++frees;}
namespace mockfs {
struct path{
 std::wstring value;
 path()=default;
 path(wchar_t const* p):value(p){}
 bool empty()const{return value.empty();}
};
path current_path(){
 ++lookups;
 if(!directoryAvailable)throw std::runtime_error("unavailable working directory");
 return path(L"cwd");
}
path current_path(std::error_code& error)noexcept{
 ++lookups;
 if(!directoryAvailable){error=std::make_error_code(std::errc::no_such_file_or_directory);return {};}
 return path(L"cwd");
}
}
""" + MAIN[a:b].replace("std::filesystem::","mockfs::") + r"""
int main(){
 int failed=0;
 wchar_t folder[]=L"C:/requested",shell[]=L"shell:MyComputerFolder",flag[]=L"--test",empty[]=L"";
 auto run=[&](wchar_t* arg,bool read,bool haveArgv,wchar_t const* expected,int expectedReads,const char* label){
  args[1]=arg;directoryAvailable=read;parsed=haveArgv;lookups=frees=0;
  bool pass=false;
  try{pass=StartFolder().value==expected&&lookups==expectedReads&&frees==static_cast<int>(haveArgv);}
  catch(...){}
  std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failed+=!pass;
 };
 run(folder,false,true,folder,0,"explicit folder independent from missing working directory");
 run(shell,false,true,shell,0,"explicit virtual location independent from missing working directory");
 run(nullptr,false,true,shell,1,"missing default directory can open the virtual root");
 run(flag,false,true,shell,1,"startup flags are not interpreted as folder names");
 run(nullptr,true,false,L"cwd",1,"failed command parsing still uses default directory");
 run(empty,true,true,L"cwd",1,"empty argument falls back to the working directory");
 return failed?1:0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-start-folder-") as tmp:
            cpp,exe=Path(tmp)/"probe.cpp",Path(tmp)/"probe.exe"
            cpp.write_text(code,encoding="utf-8")
            build=subprocess.run([cc,"-std=c++20",str(cpp),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),6)

    def test_success_for_inactive_right_tab_does_not_mask_left_failure(self):
        result = MAIN.split("void MainWindow::OnNativeResult(", 1)[1].split(
            "void MainWindow::OnNativeChange(", 1)[0]
        # The active block also owns grouping-state recovery before details.
        branch = result.rsplit("if(completed.active){", 1)[1].split(
            "}else RefreshTabs(completed.side);", 1)[0]
        self.assertIn("hstring activeStatus=StatusText().Text();", branch)
        self.assertIn(
            "if(ownsAddress){",
            branch)
        self.assertIn("const bool ownsAddress=completed.side==ActiveWindowTab().model.activePane;",
                      branch)
        self.assertIn("activeStatus=completed.recovered?", branch)
        self.assertIn("Refresh(activeStatus,true);", branch)
        self.assertLess(
            branch.index("hstring activeStatus=StatusText().Text();"),
            branch.index("if(ownsAddress){"))
        self.assertLess(
            branch.index("if(ownsAddress){"),
            branch.index("Refresh(activeStatus,true);"))
        self.assertNotIn("Refresh(completed.recovered?", branch)

    def test_watcher_refresh_does_not_overwrite_other_panes_status(self):
        change = MAIN.split("void MainWindow::OnNativeChange(", 1)[1].split(
            "void MainWindow::RefreshTabs(", 1)[0]
        dispatch = "mShellNavigation->handleChange(model,route,token)"
        owner = "pane.routeIds[pane.active]!=route"
        self.assertIn(dispatch, change)
        self.assertIn(owner, change)
        self.assertLess(change.index(dispatch), change.index(owner))
        self.assertEqual(change.count("->handleChange("), 1)
        self.assertIn("const auto side=model.activePane;", change)
        self.assertIn("pane.active>=pane.routeIds.size()", change)
        self.assertIn("Change::Queued", change)
        self.assertIn("Change::InvalidTarget", change)
        self.assertIn("Change::SubmitFailed", change)
        self.assertGreater(change.index("StatusText().Text("), change.index(owner))

    def test_controller_active_is_tab_specific_not_current_pane(self):
        self.assertIn("completed.active=tab==pane.active;", NAV)
        self.assertIn("for(int side=0;side<2;++side)", NAV)


if __name__ == "__main__":
    unittest.main()
