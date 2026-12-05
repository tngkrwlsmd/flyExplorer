"""F03: opt-in text UI bridge remains bounded and fails closed on stale panes."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
APP=ROOT/"app/winui"
MAIN=(APP/"MainWindow.xaml.cpp").read_text(encoding="utf-8")
ROUTER=(APP/"m24_preview.cpp").read_text(encoding="utf-8")
CONTROLLER=(APP/"preview_controller.cpp").read_text(encoding="utf-8")
HEADER=(APP/"MainWindow.xaml.h").read_text(encoding="utf-8")
XAML=(APP/"MainWindow.xaml").read_text(encoding="utf-8")

def consent_excerpts(router, main, state):
    local="bool textPreviewEnabled=false;" in state
    toggle=router.index("void MainWindow::OnToggleTextPreview(")
    actions=router[router.index("void MainWindow::SyncTextPreviewToggle(") if local else toggle:
                   router.index("    const int side=state.model.activePane;",toggle)]
    actions+="    ++starts;\n}\n"
    close=main.split("void MainWindow::OnToggleFileInfoPane(",1)[1].split(
        "        ApplyFileInfoPaneLayout();",1)[0]
    close=close.split("        if(!state.fileInfoPaneVisible){",1)[1].rsplit("        }",1)[0]
    layout=main.split("void MainWindow::ApplyFileInfoPaneLayout()",1)[1].split(
        "void MainWindow::UpdateFileInfoPane()",1)[0]
    return local,{"actions":actions,"close":close,
                  "layout":"SyncTextPreviewToggle();" if "SyncTextPreviewToggle();" in layout else "",
                  "state":next((line for line in state.splitlines()
                                if "bool textPreviewEnabled=false;" in line),"")}


class F03WinUIControllerContract(unittest.TestCase):
    def test_initial_utf8_bom_is_not_displayed_or_counted(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start=ROUTER.index("            try{\n                std::string utf8")
        end=ROUTER.index("        })){",start)
        with tempfile.TemporaryDirectory(prefix="fly-preview-bom-") as tmp:
            folder=Path(tmp)
            (folder/"preview-bom-render.inc").write_text(ROUTER[start:end],encoding="utf-8")
            exe=folder/"probe.exe"
            fixture=Path(__file__).with_name("native_preview_bom.cpp")
            build=subprocess.run([compiler,"-std=c++20","-I",tmp,str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),6)

    def test_preview_never_inherits_consent_from_another_window_tab(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        state=(APP/"window_tab_state.h").read_text(encoding="utf-8")
        local,excerpts=consent_excerpts(ROUTER,MAIN,state)
        fixture=Path(__file__).with_name("native_preview_tab_consent.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-preview-consent-") as folder:
            tmp=Path(folder)
            for part,code in excerpts.items():
                (tmp/f"preview-consent-{part}.inc").write_text(code,encoding="utf-8")
            exe=tmp/"probe.exe"
            args=[compiler,"-std=c++20","-I",str(tmp),str(fixture),"-o",str(exe)]
            if local:
                args.insert(1,"-DLOCAL_CONSENT")
            result=subprocess.run(args,text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),7,result.stdout)

    def test_queued_preview_callbacks_do_not_access_closing_window(self):
        source = (ROOT / "app/winui/m24_preview.cpp").read_text(encoding="utf-8-sig")
        names = (
            ("OnFileInfoViewportSizeChanged", "SyncTextPreviewToggle"),
            ("OnToggleTextPreview", "QueueTextPreview"),
        )
        handlers = "\n".join(
            source[source.index(f"void MainWindow::{start}("):
                   source.index(f"void MainWindow::{end}(")]
            for start, end in names
        )
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        fixture = Path(__file__).with_name("native_preview_late_events.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-preview-events-") as tmp:
            path = Path(tmp)
            (path / "preview_events.inc").write_text(handlers, encoding="utf-8")
            exe = path / "probe.exe"
            subprocess.run(
                [compiler, "-std=c++20", "-I", tmp, str(fixture), "-o", str(exe)],
                check=True, capture_output=True, text=True, timeout=45,
            )
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("PASS "), 7, result.stdout)

    def test_first_workspace_id_zero_can_start_preview(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start=CONTROLLER.index("bool PreviewController::start(")
        gate=CONTROLLER[start:CONTROLLER.index("\n    cancel();",start)]
        workspace=(APP/"window_workspace_controller.cpp").read_text(encoding="utf-8")
        self.assertIn("states_.emplace_back(0);",workspace)
        self.assertIn(".window=state.identity,",ROUTER)
        fixture=r"""
#include <string>
#include "file_preview_request_gate.h"
namespace previewpolicy {
bool canonicalLocalPath(std::wstring const& s){return s==L"C:/owned/file.txt";}
}
struct PreviewController {
    struct Request {
        int side=0;
        fxfile::previewgate::Key key;
        std::wstring filePath;
    };
    using Post=bool;
    using Done=bool;
    struct Closing {bool load()const{return value;} bool value=false;} closing_;
    unsigned cancellations=0;
    void cancel(){++cancellations;}
    bool start(Request,Post,Done);
};
"""+gate+r"""
    return true; // Stop at the worker admission boundary.
}
int main(){
    const std::wstring path=L"C:/owned/file.txt";
    PreviewController ctrl;
    PreviewController::Request initial{0,{0,1,7,7,path},path};
    auto request=initial;
    bool failed=!ctrl.start(request,true,true);
    request.key.window=19;
    failed|=!ctrl.start(request,true,true);
    for(int i=0;i<7;++i){
        request=initial;
        if(i==0)request.key.pane=0;
        if(i==1)request.key.tab=0;
        if(i==2)request.key.generation=0;
        if(i==3)request.side=-1;
        if(i==4)request.key.selectedIdentity=L"C:/owned/other.txt";
        if(i==5)request.filePath=request.key.selectedIdentity=L"relative.txt";
        if(i==6)ctrl.closing_.value=true;
        failed|=ctrl.start(request,true,true);
    }
    return failed?1:0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-preview-first-tab-") as tmp:
            unit=Path(tmp)/"probe.cpp"
            exe=Path(tmp)/"probe.exe"
            unit.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                "-I",str(ROOT/"src/base"),str(unit),"-o",str(exe)],
                text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,"valid window identity 0 was rejected or another guard failed")

    def test_preview_owner_is_stable_when_an_earlier_tab_closes(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        begin=ROUTER.index("    request.key={")
        queue=ROUTER[begin:ROUTER.index("    auto dispatcher=",begin)]
        begin=ROUTER.index("            auto const& key=result.ticket.key;")
        completion=ROUTER[begin:ROUTER.index("            auto view=result.side",begin)]
        fixture=r"""
#include "file_preview_request_gate.h"
#include <array>
#include <vector>
using Key=fxfile::previewgate::Key;
struct Pane { std::size_t active=1; std::vector<unsigned> routeIds{40,41};
              std::vector<unsigned> pending{0,0}; };
struct Rows { unsigned visibleRoute=41; std::size_t visibleTab=1; };
struct MainWindow {
    struct State {
        unsigned identity=10;
        bool fileInfoPaneVisible=true;
        struct Model { int activePane=0; std::array<Pane,2> panes; } model;
        std::array<Rows,2> fileLists;
    } state;
    struct Workspace { std::size_t index=1; auto activeIndex() { return index; } } mWorkspace;
    State& ActiveWindowTab() { return state; }
    Key queue() {
        struct { Key key; } request;
        [[maybe_unused]] auto windowIndex=mWorkspace.activeIndex();
        int side=state.model.activePane;
        auto tab=state.model.panes[side].active;
        auto route=state.model.panes[side].routeIds[tab];
        std::wstring path=L"owned.txt";
""" + queue + r"""
        return request.key;
    }
    bool complete(Key const& requestKey,int side=0) {
        bool accepted=false;
        auto finish=[&]{
            auto* ui=this;
            struct { int side; struct { Key key; } ticket; } result{side,{requestKey}};
""" + completion + r"""
            accepted=true;
        };
        finish();
        return accepted;
    }
};
int main() {
    MainWindow ui;
    const auto ticket=ui.queue();
    if(ticket.tab!=41||!ui.complete(ticket))return 1;
    auto wrongTab=ticket;
    wrongTab.tab=40;
    if(ui.complete(wrongTab))return 10;
    --ui.mWorkspace.index;
    if(!ui.complete(ticket))return 2;
    auto& pane=ui.state.model.panes[0];
    pane.routeIds.erase(pane.routeIds.begin());
    pane.pending.erase(pane.pending.begin());
    --pane.active;
    --ui.state.fileLists[0].visibleTab;
    if(!ui.complete(ticket))return 3;
    ui.state.identity=11;
    if(ui.complete(ticket))return 4;
    ui.state.identity=10;
    pane.routeIds[0]=42;
    if(ui.complete(ticket))return 5;
    pane.routeIds[0]=41;
    pane.pending[0]=99;
    if(ui.complete(ticket))return 6;
    pane.pending[0]=0;
    ui.state.fileLists[0].visibleRoute=42;
    if(ui.complete(ticket))return 7;
    ui.state.fileLists[0].visibleRoute=41;
    ui.state.model.activePane=1;
    if(ui.complete(ticket))return 8;
    ui.state.model.activePane=0;
    pane.pending.clear();
    if(ui.complete(ticket))return 9;
    return 0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-preview-owner-") as folder:
            root=Path(folder)
            unit=root/"owner.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",str(ROOT/"src/base"),
                                  str(unit),"-o",str(exe)],capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,f"preview ownership case {run.returncode}")

    def test_live_row_is_required_before_read_and_before_display(self):
        preview=(APP / "m24_preview.cpp").read_text(encoding="utf-8-sig")
        queue=preview.split("void MainWindow::QueueTextPreview()",1)[1]
        start,complete=queue.split("PreviewController::Completion result",1)
        self.assertLess(start.index("IsCurrentFileListSelection(side,view,picked)"),
                        start.index("selected.Tag()"))
        self.assertLess(complete.index("IsCurrentFileListSelection(result.side,view,picked)"),
                        complete.index("selected.Tag()"))
        details=MAIN.split("void MainWindow::UpdateFileInfoPane()",1)[1]
        self.assertLess(details.index("IsCurrentFileListSelection(side,view,picked)"),
                        details.index("selected.Tag()"))

    def test_no_implicit_reads_in_existing_details_pane(self):
        self.assertIn('bool textPreviewEnabled=false',(APP/"window_tab_state.h").read_text(encoding="utf-8"))
        self.assertNotIn('mTextPreviewEnabled',HEADER)
        self.assertIn('Click="OnToggleTextPreview"',XAML)
        self.assertIn('TextPreviewStatus',XAML)
        self.assertIn('TextPreviewBody',XAML)
        self.assertIn('if(!state.textPreviewEnabled||!state.fileInfoPaneVisible){',ROUTER)
        self.assertIn('state.textPreviewEnabled=!state.textPreviewEnabled',ROUTER)
        self.assertIn('QueueTextPreview();',MAIN)
        self.assertIn('mTextPreviewController.prepareForClose();',MAIN)
        self.assertIn('CancelTextPreview();',MAIN)

    def test_background_io_only_and_exact_route_selection(self):
        for token in ('std::thread(', 'GetFileAttributesExW(', 'GetDriveTypeW(',
                      'previewpolicy::Kind::Text', 'previewsupervisor::run(',
                      'ticket.cancel->load()', 'gate_.begin('):
            self.assertIn(token,CONTROLLER)
        for forbidden in ('GetFileAttributesExW(', 'CreateProcessW(', 'ReadFile(',
                          'std::filesystem::file_size(', 'ShellExecute'):
            self.assertNotIn(forbidden,ROUTER)
        for token in ('renderedLogical', 'renderedPaths', 'indexedItem(',
                      'mTextPreviewController.accepts(result.ticket)',
                      'key.selectedIdentity', 'key.generation',
                      'key.window', 'ActiveWindowTab().identity'):
            self.assertIn(token,ROUTER)
        self.assertIn('files.renderedPaths[slot]!=key.selectedIdentity',ROUTER)

    def test_mouse_acceptance_is_distinct_from_uia_fallback(self):
        gui=(ROOT/"tests/winui/test_f03_text_preview_gui.py").read_text(
            encoding="utf-8")
        for token in (
            "FLY_F03_STRICT_PHYSICAL_RESELECT",
            "F03_GUI_STRICT_PHYSICAL_RESELECT=",
            "F03_GUI_RESELECT_PHYSICAL_SINGLE_SELECTION=",
            "F03_GUI_RESELECT_FILENAME_PHYSICAL_CLICK_SELECTED=",
            "F03_GUI_RESELECT_BOTH_ROWS_SELECTED=",
            "WindowFromPoint",
            "GetWindowThreadProcessId",
            "Refuse pointer input at a foreign or obscured pixel",
        ):
            self.assertIn(token,gui)
        self.assertIn("assert physical_single",gui)
        self.assertIn("selection.Select()",gui)

    def test_file_lists_replace_selection_on_plain_click(self):
        # F03 real Windows strict GUI #38655414859 proved that Multiple
        # selection retained Nested after an unmodified readme.txt click.
        # Extended replaces selection on plain click while retaining
        # Ctrl/Shift multi-selection in both file panes.
        root=ET.fromstring(XAML)
        by_name={n.get("{http://schemas.microsoft.com/winfx/2006/xaml}Name"):n
                 for n in root.iter()}
        for name in ("LeftFiles","RightFiles"):
            self.assertEqual(by_name[name].get("SelectionMode"),"Extended")
            self.assertEqual(by_name[name].get("CanDragItems"),"True")
            self.assertEqual(by_name[name].get("CanReorderItems"),"False")
            self.assertEqual(by_name[name].get("SelectionChanged"),
                             "OnFileSelectionChanged")

    def test_reveal_button_is_only_a_focus_and_scroll_shortcut(self):
        root=ET.fromstring(XAML)
        by_name={n.get("{http://schemas.microsoft.com/winfx/2006/xaml}Name"):n
                 for n in root.iter()}
        reveal=by_name["TextPreviewRevealButton"]
        toggle=by_name["TextPreviewToggleButton"]
        self.assertEqual(reveal.get("Click"),"OnRevealTextPreview")
        self.assertEqual(toggle.get("Click"),"OnToggleTextPreview")
        self.assertLess(XAML.index('x:Name="TextPreviewRevealButton"'),
                        XAML.index('x:Name="FileInfoName"'))
        self.assertLess(XAML.index('x:Name="FileInfoModified"'),
                        XAML.index('x:Name="TextPreviewToggleButton"'))
        self.assertNotIn('x:Name="TextPreviewContainer"',XAML)
        self.assertIn('void OnRevealTextPreview(',HEADER)
        self.assertIn('button.Focus(FocusState::Keyboard);',ROUTER)
        self.assertIn('button.StartBringIntoView();',ROUTER)
        shortcut=ROUTER.split('void MainWindow::OnRevealTextPreview(',1)[1].split(
            'void MainWindow::OnToggleTextPreview(',1)[0]
        for forbidden in ('QueueTextPreview(', 'OnToggleTextPreview(',
                          'textPreviewEnabled=', 'TextPreviewBody().Text(',
                          'previewsupervisor::run(', 'GetFileAttributesExW('):
            self.assertNotIn(forbidden,shortcut)
        gui=(ROOT/"tests/winui/test_f03_preview_reveal_gui.py").read_text(
            encoding="utf-8")
        for marker in ('F03_REVEAL_STARTS_OFF=PASS',
                       'F03_REVEAL_KEYBOARD_FOCUS=PASS',
                       'F03_REVEAL_EXPLICIT_OPTIN=PASS',
                       'F03_REVEAL_SCREENSHOT_'):
            self.assertIn(marker,gui)
        self.assertIn('screenshot("top")',gui)
        self.assertIn('screenshot("focused")',gui)

    def test_viewport_resize_preserves_focus_without_reading_or_opting_in(self):
        self.assertIn('SizeChanged="OnFileInfoViewportSizeChanged"', XAML)
        handler=ROUTER.split('void MainWindow::OnFileInfoViewportSizeChanged(',1)[1].split(
            'void MainWindow::OnToggleTextPreview(',1)[0]
        self.assertLess(handler.index('if(mClosing)return;'), handler.index('FileInfoPane()'))
        self.assertIn('!pane||pane.Visibility()!=Visibility::Visible',handler)
        self.assertIn('FocusState()!=FocusState::Unfocused',handler)
        self.assertIn('button.StartBringIntoView();',handler)
        for forbidden in ('QueueTextPreview(', 'OnToggleTextPreview(',
                          'textPreviewEnabled=', 'button.Focus(', 'ReadFile('):
            self.assertNotIn(forbidden,handler)

    def test_build_and_xaml_structure(self):
        tree=ET.parse(APP/"flyExplorer.project-template.xml")
        compiles={x.get("Include","").replace("\\","/")
                  for x in tree.iter() if x.tag.endswith("ClCompile")}
        for unit in ("preview_controller.cpp","m24_preview.cpp"):
            self.assertIn(unit,compiles)
        root=ET.fromstring(XAML)
        ns={"x":"http://schemas.microsoft.com/winfx/2006/xaml"}
        by_name={n.get("{http://schemas.microsoft.com/winfx/2006/xaml}Name"):n
                 for n in root.iter()}
        for name in ("TextPreviewToggleButton","TextPreviewStatus","TextPreviewBody"):
            self.assertIn(name,by_name)

if __name__=="__main__":
    unittest.main()
