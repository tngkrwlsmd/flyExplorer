"""V8-B session ownership and lifecycle contracts."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
APP=ROOT/"app"/"winui"

def read(path):
    return path.read_text(encoding="utf-8-sig")

def split_layout_excerpts(main, session, workspace):
    def between(code, function, start, end):
        code=code[code.index(function):]
        a=code.index(start)
        return code[a:code.index(end,a)]

    suspend=between(main,"void MainWindow::SuspendActiveWindowTab()",
        "            mWorkspaceRestore.reset(side);","    void MainWindow::Apply")
    suspend=suspend.split("        }\n",1)[1].rsplit("    }",1)[0]
    save=between(session,"void MainWindow::OnSavePrivateSession(",
        "        return;\n    }","    std::uint32_t width=")
    save=save.split("    }\n",1)[1]
    layout="void MainWindow::ApplyPaneSplitLayout()"
    common=between(main,layout,layout,"    void MainWindow::ApplyActiveWindowTab") if layout in main else ""
    def body(code,fn,end):
        pos=code.index(fn)
        starts=("ApplyPaneSplitLayout();","SecondaryPane().Visibility(")
        start=min(code.index(x,pos) for x in starts if x in code[pos:code.index(end,pos)])
        return code[start:code.index(end,start)]
    return {"suspend":suspend,"save":save,"common":common,
            "workspace":body(workspace,"void MainWindow::ApplyWorkspace(","    SplitButton().Content("),
            "tab":body(main,"void MainWindow::ApplyActiveWindowTab(","        const auto splitLabel="),
            "toggle":body(main,"void MainWindow::OnSplitClicked(","        auto splitButton=")}


class SessionCoordinatorContract(unittest.TestCase):
    def test_restore_uses_only_a_settled_session_file(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        header=read(APP/"session_coordinator.h")
        source=read(APP/"session_coordinator.cpp")
        state=source[source.index("struct SessionCoordinator::SharedState"):
                     source.index("bool SessionCoordinator::autoRestoreAllowed(")]
        workers=source[source.index("bool SessionCoordinator::save("):
                       source.index("bool SessionCoordinator::applyRestore(")]
        fixture=Path(__file__).with_name("native_session_mutation_order.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-session-order-") as tmp:
            root=Path(tmp)
            declaration=header[header.index("namespace fxfile::sessioncoord {"):]
            (root/"session-mutation-class.inc").write_text(declaration,encoding="utf-8")
            (root/"session-mutation-workers.inc").write_text(
                state+workers.replace("std::thread(","TestThread("),encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20","-I",str(root),
                                  "-I",str(ROOT/"src/base"),str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),11,ran.stdout)
            self.assertIn("PASS per-tab restoration projects the selected view into each pane",ran.stdout)

    def test_split_layout_never_persists_stale_grid_measurements(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        excerpts=split_layout_excerpts(*(read(APP/name) for name in (
            "MainWindow.xaml.cpp","m23_session.cpp","m19_features.cpp")))
        fixture=Path(__file__).with_name("native_split_layout_owner.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-split-layout-") as tmp:
            root=Path(tmp)
            for part,source in excerpts.items():
                (root/f"split-{part}.inc").write_text(source,encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),9,result.stdout)

    def test_accepted_window_tab_changes_invalidate_a_late_restore(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read(APP/"MainWindow.xaml.cpp")
        coordinator=read(APP/"session_coordinator.cpp")
        start="void SessionCoordinator::invalidatePendingRestore() noexcept"
        invalidate=start+coordinator.split(start,1)[1].split(
            "void SessionCoordinator::prepareForClose()",1)[0]
        first="bool MainWindow::CreateWindowTab("
        body=first+main.split(first,1)[1].split(
            "void MainWindow::UpdateNavigationChrome()",1)[0]
        fixture=Path(__file__).with_name("native_window_tab_restore_owner.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-window-tab-restore-") as tmp:
            root=Path(tmp)
            (root/"window-tab-restore.inc").write_text(invalidate+body,encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),10)

    def test_name_width_from_older_sessions_matches_current_resize_range(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=read(APP/"session_coordinator.cpp")
        start=source.index("state.fileLists[side].nameColumnWidth=")
        end=source.index(";",start)+1
        fixture=r'''
#include <algorithm>
#include <cstdint>
#include <iostream>
struct Restored {
    struct Pane { std::uint32_t nameColumnWidth; } panes[2];
};
struct Current {
    struct List { double nameColumnWidth{}; } fileLists[2];
};
Current apply(Restored const& source) {
    Current state{};
    for(int side=0;side<2;++side) {
        RESTORE_WIDTH
    }
    return state;
}
int main() {
    const auto legacy=apply({{{80},{600}}});
    const auto edge=apply({{{360},{120}}});
    const auto normal=apply({{{168},{239}}});
    bool ok=legacy.fileLists[0].nameColumnWidth==120 &&
            legacy.fileLists[1].nameColumnWidth==360;
    std::cout << (ok ? "PASS " : "FAIL ") << "legacy_endpoints_normalized\n";
    const bool current=edge.fileLists[0].nameColumnWidth==360 &&
                       edge.fileLists[1].nameColumnWidth==120;
    std::cout << (current ? "PASS " : "FAIL ") << "current_endpoints_preserved\n";
    const bool independent=normal.fileLists[0].nameColumnWidth==168 &&
                           normal.fileLists[1].nameColumnWidth==239;
    std::cout << (independent ? "PASS " : "FAIL ") << "valid_pane_widths_independent\n";
    return !(ok && current && independent);
}
'''.replace("RESTORE_WIDTH",source[start:end])
        with tempfile.TemporaryDirectory(prefix="fly-session-name-width-") as tmp:
            root=Path(tmp)
            cpp=root/"probe.cpp"
            cpp.write_text(fixture,encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                  text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),3,result.stdout)

    def test_main_window_no_longer_owns_session_generation_state(self):
        header=read(APP/"MainWindow.xaml.h")
        self.assertIn("SessionCoordinator mSessionCoordinator",header)
        for token in ("mSessionEpoch","mSessionRevision","mSessionMutation"):
            self.assertNotIn(token,header)

    def test_coordinator_owns_native_lifecycle_and_no_xaml_surface(self):
        header=read(APP/"session_coordinator.h")
        impl=read(APP/"session_coordinator.cpp")
        self.assertIn("class SessionCoordinator final",header)
        self.assertIn("struct SharedState",header)
        for token in ("std::atomic_uint64_t epoch","std::atomic_uint64_t revision",
                      "std::mutex mutation","prepareForClose()",
                      "SessionCoordinator::save","SessionCoordinator::load",
                      "SessionCoordinator::clear"):
            self.assertIn(token,header+"\n"+impl)
        for forbidden in ("Microsoft::UI::Xaml","DispatcherQueue","TabView",
                          "SplitView","MainWindow"):
            self.assertNotIn(forbidden,header)
            self.assertNotIn(forbidden,impl)

    def test_main_window_routes_session_transitions_through_coordinator(self):
        surface=read(APP/"m23_session.cpp")
        for token in ("mSessionCoordinator.capture(","mSessionCoordinator.save(",
                      "mSessionCoordinator.load(","mSessionCoordinator.clear(",
                      "mSessionCoordinator.applyRestore("):
            self.assertIn(token,surface)
        close=read(APP/"MainWindow.xaml.cpp")
        self.assertIn("mSessionCoordinator.prepareForClose();",close)

    def test_accepted_folder_tab_selection_retires_late_restore_delivery(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read(APP/"MainWindow.xaml.cpp")
        coordinator=read(APP/"session_coordinator.cpp")
        invalidate=coordinator.split("void SessionCoordinator::invalidatePendingRestore()",1)[1].split(
            "void SessionCoordinator::prepareForClose()",1)[0]
        code=r"""
#include <atomic>
#include <cstddef>
#include <cstdint>
using std::size_t;
namespace fxfile::explorerui {enum class Command {SelectTab};}
struct Restore {
 struct State {std::atomic<unsigned> epoch{9},revision{4};} state;
 State* state_=&state;
 void invalidatePendingRestore()
""" + invalidate + r"""
};
struct Workspace {
 bool allow=false;
 struct Result {bool accepted;};
 Result dispatch(fxfile::explorerui::Command,int,size_t){return {allow};}
};
struct View {int SelectedIndex(){return 1;}};
struct Window {
 Restore mSessionCoordinator;
 Workspace mWorkspace;
"""
        for side,label in enumerate(("Left","Right")):
            handler=main.split(f"void MainWindow::On{label}TabSelectionChanged(",1)[1]
            gate=handler.split("        if(!mWorkspace.dispatch(",1)[1].split(
                "        mFileOperations.invalidateRenameOwnerOnNavigation();",1)[0]
            code+=f" void choose{side}(View view){{\n        if(!mWorkspace.dispatch("+gate+" }\n"
        code+=r"""
};
int main(){
 for(int side=0;side<2;++side){
  Window w; const auto old=w.mSessionCoordinator.state.epoch.load();
  auto select=[&]{if(side==0)w.choose0({});else w.choose1({});};
  select();
  if(w.mSessionCoordinator.state.epoch.load()!=old)return 1;
  w.mWorkspace.allow=true;select();
  if(w.mSessionCoordinator.state.epoch.load()==old)return 2;
  if(w.mSessionCoordinator.state.revision.load()!=4)return 3;
 }
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-session-tab-owner-") as tmp:
            root=Path(tmp)
            unit,exe=root/"probe.cpp",root/"probe"
            unit.write_text(code,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                  str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,f"restore delivery owner case {run.returncode}")

    def test_save_notice_is_owned_even_when_preflight_fails(self):
        surface=read(APP/"m23_session.cpp")
        save=surface.split("void MainWindow::OnSavePrivateSession(",1)[1].split(
            "void MainWindow::LoadPrivateSession(",1)[0]
        attempt=save.index("const auto notice=++mSessionNotice;")
        self.assertLess(attempt, save.index("if(mFileOperations.busy())"))
        self.assertLess(attempt, save.index("mSessionCoordinator.capture("))
        completion=save.split("[weak,notice,windowIdentity](bool ok)",1)[1]
        self.assertIn("ui&&!ui->mClosing",completion)
        self.assertLess(completion.index("ui->mSessionNotice==notice"),
                        completion.index("ui->StatusText().Text("))

    def test_async_session_status_does_not_replace_other_window_tab_status(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=read(APP/"m23_session.cpp")
        gates=[]
        for handler in ("OnSavePrivateSession","OnClearPrivateSession"):
            part=source.split(f"void MainWindow::{handler}(",1)[1]
            start=part.index("if(auto ui=weak.get()")
            gates.append(part[start:part.index("){",start)+1])
        harness=r"""
#include <cstdint>
#include <initializer_list>
struct UI {
 bool mClosing=false;
 int hits=0;
 std::uint64_t mSessionNotice=8;
 struct Tab{std::uint64_t identity=42;} tab;
 Tab& ActiveWindowTab(){return tab;}
};
struct Weak{UI* ptr; UI* get()const{return ptr;}};
"""
        for i,gate in enumerate(gates):
            harness+=f"""
void complete{i}(Weak weak,std::uint64_t notice,std::uint64_t windowIdentity){{
 {gate} ++ui->hits;
}}
"""
        harness+=r"""
int main(){
 for(auto complete:{complete0,complete1}){
  UI ui;
  complete({&ui},8,42);
  if(ui.hits!=1)return 1;
  ui.tab.identity=43;
  complete({&ui},8,42);
  if(ui.hits!=1)return 2;
  complete({&ui},8,43);
  if(ui.hits!=2)return 3;
  complete({&ui},7,43);
  if(ui.hits!=2)return 4;
  ui.mClosing=true;
  complete({&ui},8,43);
  complete({nullptr},8,43);
  if(ui.hits!=2)return 5;
 }
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-session-status-owner-") as tmp:
            root=Path(tmp)
            unit,exe=root/"probe.cpp",root/"probe"
            unit.write_text(harness,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,f"session status owner case {run.returncode}")

    def test_manual_restore_reports_invalid_session_without_touching_tabs(self):
        impl=read(APP/"session_coordinator.cpp")
        load=impl.split("bool SessionCoordinator::load(",1)[1].split(
            "bool SessionCoordinator::clear(",1)[0]
        self.assertLess(load.index("if(!ok||payload->states.empty())payload.reset();"),
                        load.index("post(["))
        self.assertLess(load.index("ticket!=shared->epoch.load()"),
                        load.index("completion(std::move(payload))"))
        self.assertLess(load.rindex("revisionTicket!=shared->revision.load()"),
                        load.index("completion(std::move(payload))"))
        ui=read(APP/"m23_session.cpp")
        self.assertIn("LoadPrivateSession(false);",ui)
        self.assertIn("LoadPrivateSession(true);",ui)
        restore=ui.split("void MainWindow::LoadPrivateSession(",1)[1].split(
            "void MainWindow::OnRestorePrivateSession(",1)[0]
        self.assertLess(restore.index("mSessionCoordinator.hasPendingMutation()"),
                        restore.index("mWorkspace.reserveRestoreIdentities()"))
        failed=restore.split("if(!payload){",1)[1].split("if(ui->mFileOperations.busy())",1)[0]
        self.assertIn("if(explicitRequest)ui->StatusText().Text(",failed)
        self.assertIn("return;",failed)
        self.assertLess(restore.index("if(!payload){"),
                        restore.index("ui->SuspendActiveWindowTab();"))

    def test_superseded_restore_stops_folder_work(self):
        impl = read(APP/"session_coordinator.cpp")
        load = impl.split("bool SessionCoordinator::load(", 1)[1].split(
            "bool SessionCoordinator::clear(", 1)[0]
        current = load.split("const auto current=", 1)[1].split("};", 1)[0]
        self.assertIn("ticket==shared->epoch.load()", current)
        self.assertIn("revisionTicket==shared->revision.load()", current)
        reading = load.index("fxfile::uisession::load(payload->session)")
        early_exit = "if(!current())return;"
        self.assertLess(load.index(early_exit), reading)
        self.assertLess(load.index(early_exit, reading), load.index("::CoInitializeEx"))
        self.assertIn("i<source.panes[side].tabs.size()&&current()", load)
        self.assertIn("if(ok&&current()){ ok=pane.tabs[i].restoreHistoryPaths(",
                      " ".join(load.split()))
        self.assertLess(load.index("if(uninit)::CoUninitialize();"),
                        load.rindex(early_exit))
        self.assertLess(load.rindex(early_exit), load.index("post(["))

    def test_workspace_and_schema_owners_remain_separate(self):
        workspace=read(APP/"window_workspace_controller.h")
        coordinator=read(APP/"session_coordinator.h")
        session_h=read(ROOT/"src"/"base"/"ui_session.h")
        session_cpp=read(ROOT/"src"/"base"/"ui_session.cpp")
        self.assertIn("std::vector<WindowTabState> states_",workspace)
        self.assertNotIn("std::vector<WindowTabState> states_",coordinator)
        self.assertIn("std::vector<WindowTab> windowTabs",session_h)
        self.assertIn("if(version==1)return decodeV1",session_cpp)
        self.assertIn("if(version==2)return decodeV2",session_cpp)
        self.assertIn("if(version==3)return decodeV3",session_cpp)
        self.assertIn("if(version==4)return decodeV4",session_cpp)
        self.assertIn("if(version==5)return decodeV5",session_cpp)
        for path in (ROOT/"src"/"base").glob("ui_session.*"):
            body=read(path)
            self.assertNotIn("Microsoft::UI::Xaml",body)
            self.assertNotIn("DispatcherQueue",body)

    def test_project_compiles_coordinator_as_app_component(self):
        project=read(APP/"flyExplorer.project-template.xml")
        self.assertIn('<ClInclude Include="session_coordinator.h" />',project)
        self.assertIn('<ClCompile Include="session_coordinator.cpp">',project)

    def test_private_session_format_is_versioned_bounded_and_reparse_safe(self):
        body=read(ROOT/"src"/"base"/"ui_session.cpp")
        for token in ("'F','X','S','E','S','S','2','3'",
                      "FILE_ATTRIBUTE_REPARSE_POINT","DRIVE_FIXED",
                      "MaxSize=524288","MaxWindowTabs=10","MaxPaneTabs=8",
                      "MaxHistory=16","checksum(bytes,bytes.size()-4)",
                      "MOVEFILE_REPLACE_EXISTING",
                      "if(version==1)return decodeV1",
                      "if(version==2)return decodeV2",
                      "if(version==3)return decodeV3",
                      "if(version==4)return decodeV4",
                      "if(version==5)return decodeV5"):
            self.assertIn(token,body)
        self.assertIn("winui-session-v1.bin",body)
        self.assertIn("MOVEFILE_WRITE_THROUGH",body)
        self.assertNotIn("fxfile\\\\conf",body)

    def test_session_controls_and_owned_gui_remain_opt_in_and_profile_isolated(self):
        xaml=read(APP/"MainWindow.xaml")
        gui=read(ROOT/"tests"/"winui"/"test_m23_gui.py")
        for control in ("SaveSessionButton","RestoreSessionButton","ClearSessionButton"):
            self.assertIn(control,xaml)
        for forbidden in ("shellclipboard::write(","OpenClipboard(","recycleConfirmed=true"):
            self.assertNotIn(forbidden,gui)

    def test_restore_rejects_invalid_pane_model_before_committing_workspace(self):
        workspace=read(APP/"window_workspace_controller.cpp")
        native=read(ROOT/"src"/"base"/"explorer_ui_state.cpp")
        coordinator=read(APP/"session_coordinator.cpp")
        replace=workspace.split("bool WindowWorkspaceController::replace(",1)[1]
        self.assertIn("!states[i].model.invariant()",replace)
        self.assertLess(replace.index("!states[i].model.invariant()"),
                        replace.index("states_=std::move(states);"))
        self.assertIn("shape(panes[0])&&shape(panes[1])",native)
        self.assertIn("p.routeIds.size()==count",native)
        self.assertIn("p.pending.size()==count",native)
        self.assertIn("p.filesystemPaths.size()==count",native)
        self.assertIn("return workspace.replace(",coordinator)

    def test_restore_worker_receives_a_nonreusable_runtime_identity_block(self):
        ui=read(APP/"m23_session.cpp")
        alloc=read(APP/"window_workspace_controller.cpp")
        worker=read(APP/"session_coordinator.cpp")
        self.assertLess(ui.index("mWorkspace.reserveRestoreIdentities()"),
                        ui.index("mSessionCoordinator.load("))
        self.assertIn("firstIdentity,std::move(post)",ui)
        self.assertIn("nextIdentity_+=kMaxWindowTabs;",alloc)
        self.assertIn("nextIdentity_=(std::max)(nextIdentity_,maxIdentity+1);",alloc)
        self.assertIn("firstIdentity+static_cast<std::uint64_t>(w)",worker)
        self.assertIn("windows.size()>Workspace::kMaxWindowTabs",worker)
        self.assertNotIn("static_cast<std::uint64_t>(w+1)",worker)

    def test_native_restore_fixture_covers_rejection_and_valid_unsplit(self):
        fixture=read(ROOT/"tests"/"winui"/"native_workspace_replace_invariant.cpp")
        self.assertIn('#include "../../app/winui/window_workspace_controller.h"',fixture)
        self.assertIn("assert(controller.replace(std::move(valid),1));",fixture)
        self.assertEqual(fixture.count("rejectedWithoutMutation(std::move(bad));"),5)
        for invalid in ("routeIds.clear();","pending.clear();",
                        "filesystemPaths.clear();",
                        "active=bad[0].model.panes[0].tabs.size();",
                        "bad[0].model.activePane=1;"):
            self.assertIn(invalid,fixture)
        for stable in ("assert(controller.count()==oldCount);",
                       "assert(controller.activeIndex()==oldActive);",
                       "assert(controller.active().identity==oldIdentity);"):
            self.assertIn(stable,fixture)
        self.assertIn("assert(controller.replace(std::move(unsplit),0));",fixture)
        self.assertNotIn("ShellExecute",fixture)
        self.assertNotIn("CreateFile",fixture)

if __name__=="__main__":
    unittest.main()
