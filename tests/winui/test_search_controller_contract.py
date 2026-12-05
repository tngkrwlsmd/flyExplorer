"""Current search ownership, query validation, content and preset contracts."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

R = Path(__file__).resolve().parents[2]


def src(path):
    return (R / path).read_text(encoding="utf-8-sig")


class SearchControllerContracts(unittest.TestCase):
    def test_hidden_search_panel_cannot_start_or_clear_recent(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        source=src("app/winui/m19_features.cpp")
        start=source.index("void MainWindow::OnRunSearch(")
        before_worker=source.index("    SearchController::Request request",start)
        clear=source.index("void MainWindow::OnClearSearchRecent(")
        end=source.index("} // winrt",clear)
        code=r"""
#include <iostream>
#include <string>
#include <vector>
struct IInspectable{};
struct RoutedEventArgs{};
enum class Visibility{Visible,Collapsed};
struct MainWindow{
 struct Panel {
  bool present=true,visible=true;
  explicit operator bool()const{return present;}
  auto Visibility()const -> ::Visibility{return visible?::Visibility::Visible : ::Visibility::Collapsed;}
 } panel;
 struct Control{int* mutations;
  Control Items()const{return *this;}
  void Clear()const{++*mutations;}
  void Text(wchar_t const*)const{++*mutations;}
  void IsEnabled(bool)const{++*mutations;}
 };
 struct Controller{
  int cancelled=0,cleared=0;
  void invalidate(){++cancelled;}
  bool clearRecent(){++cleared;return true;}
 } mSearchController;
 bool mClosing=false,mSearchResultValid=true;
 int mutations=0;
 std::vector<std::wstring> mSearchResultPaths{L"owned"};
 Panel SearchPanel()const{return panel;}
 Control StatusText(){return {&mutations};}
 Control SearchMatches(){return {&mutations};}
 Control SearchLocateButton(){return {&mutations};}
 void RefreshRecentSearchOptions(){++mutations;}
 void OnRunSearch(IInspectable const&,RoutedEventArgs const&);
 void OnClearSearchRecent(IInspectable const&,RoutedEventArgs const&);
};
""" + source[start:before_worker] + "}\n" + source[clear:end] + r"""
int main(){
 int fails=0;
 auto verify=[&](int caseNo,bool allowed,bool clear,char const* name){
  MainWindow w;
  w.panel.visible=caseNo!=1;w.mClosing=caseNo==2;w.panel.present=caseNo!=3;
  if(clear)w.OnClearSearchRecent({},{});else w.OnRunSearch({},{});
  const bool pass=(w.mSearchController.cancelled==(!clear&&allowed))&&
   (w.mSearchController.cleared==(clear&&allowed))&&w.mutations==(allowed?2:0)&&
   (w.mSearchResultValid==(clear||!allowed))&&
   (w.mSearchResultPaths.empty()==(!clear&&allowed));
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';fails+=!pass;
 };
 verify(0,true,false,"visible submit clears and begins new request");
 verify(0,true,true,"visible clear request still goes through");
 verify(1,false,false,"hidden submit leaves old results intact");
 verify(2,false,false,"closing submit leaves old results intact");
 verify(3,false,false,"uninitialized submit cannot mutate state");
 verify(1,false,true,"hidden clear cannot erase recent scopes");
 verify(2,false,true,"closing clear cannot erase recent scopes");
 verify(3,false,true,"uninitialized clear cannot erase recent scopes");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-panel-owner-") as tmp:
            cpp,exe=Path(tmp)/"probe.cpp",Path(tmp)/"probe.exe"
            cpp.write_text(code,encoding="utf-8")
            build=subprocess.run([cc,"-std=c++20",str(cpp),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),8)

    def test_m19_clear_recent_uses_owned_visible_physical_button(self):
        gui=src("tests/winui/test_m19_winui_features.py")
        section=gui.split("# Win.set_focus() can restore",1)[1].split(
            'good(lambda:"저장 0개"',1)[0]
        geometry=gui.split("def clear_search_inside(",1)[1].split(
            "def reveal_search_control(",1)[0]
        reveal=gui.split("def reveal_search_control(",1)[1].split(
            "def owned_search_pointer(",1)[0]
        hit=gui.split("def owned_search_pointer(",1)[1].split("def run(",1)[0]
        click=gui.split("    def click_search(key):",1)[1].split("\n    def ",1)[0]
        for token in (
            "panel.is_visible()", "item.is_visible()", "item.rectangle()",
            "panel.rectangle()", "box.width() >= 32", "box.height() >= 16",
            "box.left >= viewport.left + 2", "box.right <= viewport.right - 2",
            "box.top >= viewport.top + 2", "box.bottom <= viewport.bottom - 2",
        ):
            self.assertIn(token,geometry)
        for token in (
            'clear = key == "SearchClearButton"', 'inside = clear_search_inside(item, panel)',
            'if point == last_point:', 'return item, point', 'last_point = point',
            'scroll.SetScrollPercent(-1, percent)', 'return eventually(probe, label, 8)',
        ):
            self.assertIn(token,reveal)
        for token in (
            'assert item.element_info.process_id == pid', 'if not item.is_enabled():',
            'assert owner == pid', 'if info.process_id != pid:',
            'if info.automation_id == key:', 'if info.automation_id == "SearchPanel":',
        ):
            self.assertIn(token,hit)
        ordered=(
            'focus()', 'scroll.SetScrollPercent(-1, 100)',
            'return owned_search_pointer(item, key, p.pid, owner_at,',
            'item, point = reveal_search_control(element, good, key, pointer)',
            'assert pointer(item) == point',
            'u.GetWindowThreadProcessId(foreground, c.byref(owner))',
            'assert owner.value == p.pid', 'mouse.click(button="left", coords=point)',
        )
        self.assertEqual(sorted(click.index(token) for token in ordered),
                         [click.index(token) for token in ordered])
        self.assertIn('if key in ("SearchContentRegexBox", "SearchClearButton"):',click)
        self.assertIn('hwnd = u.WindowFromPoint(W.POINT(*point))',click)
        self.assertIn('if key == "SearchClearButton" and not clear_search_inside(',click)
        self.assertIn('Desktop(backend="uia").from_point',click)
        self.assertIn('M19_RECENT_CLEAR_POINTER_VERIFIED',click)
        for token in (
            'click_search("SearchClearButton")',
            "M1.9 Clear recent click not acknowledged by owned WinUI",
            "M1.9 Clear recent action reported persistence failure",
            'recall.read_text(encoding="utf-16").strip()==""',
            "M1.9 Clear recent did not persist empty preview history",
        ):
            self.assertIn(token,section)
        self.assertLess(section.index('click_search("SearchClearButton")'),
                        section.index('recall.read_text(encoding="utf-16").strip()==""'))
        self.assertNotIn("safe_click(",section)
        self.assertNotIn("click_input(",section)

    def test_compact_search_preserves_file_panes_and_scrolls_overflow(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring(src("app/winui/MainWindow.xaml"))
        name = "{http://schemas.microsoft.com/winfx/2006/xaml}Name"
        search = next(node for node in root.iter() if node.get(name) == "SearchPanel")
        self.assertTrue(search.tag.endswith("}ScrollViewer"))
        self.assertEqual(search.get("VerticalScrollBarVisibility"), "Auto")
        self.assertEqual(search.get("HorizontalScrollBarVisibility"), "Auto")
        self.assertEqual(search.get("MaxHeight"), "400")
        self.assertEqual(search.get("SizeChanged"), "OnSearchPanelSizeChanged")
        children = {node.get(name) for node in search.iter()}
        self.assertTrue({"SearchRunButton", "SearchCancelButton", "SearchMatches",
                         "SearchLocateButton"} <= children)
        self.assertTrue({"LeftFiles", "RightFiles"}.isdisjoint(children))
        layout = src("app/winui/m19_features.cpp").split(
            "void MainWindow::OnSearchPanelSizeChanged(", 1)[1].split(
            "void MainWindow::OnToggleSearch(", 1)[0]
        self.assertIn("root.ActualHeight()-chrome-minimumFilePane", layout)
        self.assertIn("if(i!=6&&i!=7)", layout)
        self.assertIn("minimumFilePane=160.0", layout)
        self.assertNotIn("AppWindow().Resize", layout)
        main = src("app/winui/MainWindow.xaml.cpp")
        self.assertIn("OnSearchPanelSizeChanged(nullptr,args);", main)

    def test_f11_search_result_location_is_scoped_and_nonmutating(self):
        xaml=src("app/winui/MainWindow.xaml")
        header=src("app/winui/MainWindow.xaml.h")
        feature=src("app/winui/m19_features.cpp")
        controller=src("app/winui/search_controller.h")
        for token in ('SelectionChanged="OnSearchMatchSelectionChanged"',
                      'Click="OnLocateSearchMatch"', 'IsEnabled="False"',
                      '선택한 결과의 폴더로 이동'):
            self.assertIn(token,xaml)
        for token in ("mSearchResultContext", "mSearchResultPaths",
                      "mSearchResultValid", "SelectedSearchMatchPath()"):
            self.assertIn(token,header)
        self.assertIn("static bool sameContext(Context const&,Context const&) noexcept;",controller)
        selection=feature.split("std::wstring MainWindow::SelectedSearchMatchPath()",1)[1].split(
            "void MainWindow::OnSelectSearchRecent(",1)[0]
        for token in ("SearchController::sameContext(",
                      "mSearchResultContext,SearchContext()", "SelectedIndex()",
                      "const auto picked=matches.SelectedItem();", "picked.try_as<TextBlock>()",
                      "matches.Items().IndexOf(picked,liveIndex)",
                      "mSearchResultPaths[static_cast<std::size_t>(index)]",
                      "selected.is_absolute()", "selected.parent_path()",
                      "selected.lexically_normal()!=selected",
                      "QueuePath(mSearchResultContext.side,",
                      "CloseSearchPanel()"):
            self.assertIn(token,selection)
        self.assertNotIn("ShellExecute",selection)
        self.assertNotIn("CreateProcess",selection)
        self.assertIn("mSearchResultPaths=completion.result.matches;",feature)
        self.assertIn("mSearchResultContext=completion.context;",feature)
        self.assertIn("mSearchResultValid=false;",feature)
        self.assertIn("mSearchController.invalidate();",feature)

    def test_controller_owns_lifecycle_and_close_invalidation(self):
        project = src("app/winui/flyExplorer.project-template.xml")
        header = src("app/winui/MainWindow.xaml.h")
        controller = src("app/winui/search_controller.cpp")
        controller_h = src("app/winui/search_controller.h")
        main = src("app/winui/MainWindow.xaml.cpp")
        self.assertIn("search_controller.cpp", project)
        self.assertIn("SearchController mSearchController", header)
        for old in ("mSearchCancel", "mSearchEpoch", "mRecentScopes", "mRecentEdited"):
            self.assertNotIn(old, header)
        for token in (
            "state_->epoch",
            "state_->cancel",
            "ticket=++state_->epoch",
            "completion.ticket!=state_->epoch",
            "state_->closing=true",
            "prepareForClose",
        ):
            self.assertIn(token, controller + controller_h)
        self.assertIn("mSearchController.prepareForClose()", main)

    def test_context_and_recent_state_reject_stale_results(self):
        controller = src("app/winui/search_controller.cpp")
        features = src("app/winui/m19_features.cpp")
        main = src("app/winui/MainWindow.xaml.cpp")
        for field in ("windowIdentity", "side", "tab", "route", "paneFolder", "scope"):
            self.assertIn("a." + field + "==b." + field, controller)
        for token in (
            "sameSearchQuery(a.query,b.query)",
            "readRecentScopes(loaded)",
            "rememberScope(",
            "writeRecentScopes(persist)",
            "recentRevision",
        ):
            self.assertIn(token, controller)
        self.assertIn("mSearchController.accept(", features)
        self.assertIn("Disposition::StaleContext", features)
        self.assertIn("mSearchController.invalidate()", main)

    def test_recent_scope_disappearing_does_not_rewrite_existing_history(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        search=src("app/winui/m19_search.cpp")
        start=search.index(" rememberScope(")
        start=search.rfind(chr(10),0,start)+1
        remember=search[start:search.index("bool readRecentScopes(",start)]
        controller=src("app/winui/search_controller.cpp")
        start=controller.index("SearchController::Acceptance SearchController::accept(")
        accept=controller[start:controller.index("void SearchController::invalidate(",start)]
        fixture=r"""
#include <algorithm>
#include <atomic>
#include <cwctype>
#include <memory>
#include <mutex>
#include <string>
#include <vector>
namespace fxfile::preview {
const std::size_t kRecentMax=8;
bool available=true,canWrite=true;
int writes=0;
bool regularFolder(std::wstring const&){return available;}
std::wstring lower(std::wstring value){
    for(auto& ch:value)ch=std::towlower(ch);
    return value;
}
bool writeRecentScopes(std::vector<std::wstring> const&){++writes;return canWrite;}
"""+remember+r"""
}
struct SearchController {
    enum class Disposition {Ignored,Canceled,StaleContext,Invalid,Applied};
    struct Context{int value=0;};
    struct Completion{
        int ticket=3;
        Context context;
        struct Request{bool remember=true;std::wstring scope=L"new";} request;
        struct Result{bool canceled=false,valid=true,indexUnavailable=false,indexTimedOut=false;} result;
    };
    struct Acceptance{
        Disposition disposition=Disposition::Ignored;
        bool recentSaved=true,recentChanged=false;
    };
    struct State {
        std::mutex mutex;
        bool closing=false,recentReady=true;
        int epoch=3,recentRevision=10;
        std::shared_ptr<std::atomic_bool> cancel;
        std::vector<std::wstring> recent{L"old"};
    } state;
    State* state_=&state;
    static bool sameContext(Context a,Context b){return a.value==b.value;}
    Acceptance accept(Completion const&,Context const&);
};
"""+accept+r"""
int main(){
    for(int i=0;i<5;++i){
        SearchController ctrl;
        SearchController::Completion completion;
        fxfile::preview::writes=0;
        fxfile::preview::available=i!=0&&i!=3;
        fxfile::preview::canWrite=i!=2;
        if(i==3)completion.request.remember=false;
        if(i==4)completion.request.scope=L"old";
        const auto result=ctrl.accept(completion,{});
        if(result.disposition!=SearchController::Disposition::Applied||
           result.recentSaved!=(i!=0&&i!=2)||result.recentChanged!=(i==1)||
           fxfile::preview::writes!=(i==0||i==3?0:1)||
           ctrl.state.recentRevision!=(i==1||i==4?11:10)||
           ctrl.state.recent.front()!=(i==1?L"new":L"old"))
            return i+1;
    }
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-recent-scope-") as tmp:
            root=Path(tmp)
            unit=root/"probe.cpp"
            exe=root/"probe.exe"
            unit.write_text(fixture,encoding="utf-8")
            result=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                str(unit),"-o",str(exe)],capture_output=True,text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,f"recent scope case {result.returncode}")

    def test_clear_recent_updates_the_model_only_after_persistence(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=src("app/winui/search_controller.cpp")
        start=code.index("bool SearchController::clearRecent()")
        end=code.index("} // namespace",start)
        fixture=r"""
#include <mutex>
#include <string>
#include <vector>
namespace fxfile::preview {
bool succeeds=false;
int writes=0;
std::vector<std::wstring> disk{L"old"};
bool writeRecentScopes(std::vector<std::wstring> const& persist){
    ++writes;
    if(!succeeds)return false;
    disk=persist;
    return true;
}
}
struct SearchController {
    struct State {
        bool closing=false,recentReady=false;
        unsigned recentRevision=4;
        std::mutex mutex;
        std::vector<std::wstring> recent{L"old"};
    } state;
    State* state_=&state;
    bool clearRecent();
};
""" + code[start:end] + r"""
int main(){
    SearchController c;
    if(c.clearRecent()||c.state.recent!=std::vector<std::wstring>{L"old"}||
       c.state.recentRevision!=4||c.state.recentReady||fxfile::preview::disk.size()!=1)return 1;
    fxfile::preview::succeeds=true;
    if(!c.clearRecent()||!c.state.recent.empty()||c.state.recentRevision!=5||
       !c.state.recentReady||!fxfile::preview::disk.empty())return 2;
    c.state.closing=true;
    if(c.clearRecent()||fxfile::preview::writes!=2)return 3;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-clear-") as folder:
            root=Path(folder)
            unit=root/"clear.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"recent history transaction case {ran.returncode}")

    def test_query_options_keep_bounded_prethread_validation(self):
        header = src("app/winui/m19_search.h")
        search = src("app/winui/m19_search.cpp")
        controller = src("app/winui/search_controller.cpp")
        for token in (
            "SearchEntryKind",
            "InvalidRegex",
            "kMaxWalk=20000",
            "kMaxDepth=32",
            "kMaxResults=1000",
            "resultLimited",
            "traversalLimited",
            "visited",
            "kMaxExtension=32",
            "std::regex_search",
            "FILE_ATTRIBUTE_REPARSE_POINT",
            "minSizeKb",
            "maxSizeKb",
            "modifiedAfter",
            "modifiedBefore",
            "InvalidSizeRange",
            "InvalidDateRange",
        ):
            self.assertIn(token, header + search + controller)
        start = controller.index("SearchController::StartStatus SearchController::start")
        self.assertLess(
            controller.index("validateRequest(request)", start),
            controller.index("std::thread", start),
        )

    def test_search_scale_separates_traversal_and_display_limits(self):
        header = src("app/winui/m19_search.h")
        search = src("app/winui/m19_search.cpp")
        features = src("app/winui/m19_features.cpp")
        native = src("tests/winui/m19/m19_native_fixture.cpp")
        for token in (
            "kMaxWalk=20000",
            "kMaxDepth=32",
            "kMaxResults=1000",
            "out.visited=walked",
            "out.resultLimited=true",
            "out.traversalLimited=true",
            "SEARCH_SCALE_BEYOND_2500_WALK_AND_100_RESULTS",
            "SEARCH_SCALE_DEPTH_BEYOND_FIVE",
        ):
            self.assertIn(token, header + search + native)
        self.assertIn("처음 ", features)
        self.assertIn("탐색 한도 도달(", features)
        self.assertNotIn("개(제한된 일부 결과)", features)

    def test_content_search_is_bounded_regex_encoding_and_cancellable(self):
        header = src("app/winui/m19_search.h")
        search = src("app/winui/m19_search.cpp")
        bounded = src("src/base/bounded_regex.cpp")
        for token in (
            "contentTerm",
            "contentRegex",
            "InvalidContentTerm",
            "InvalidContentRegex",
            "contentLimited",
            "contentRegexLimited",
            "kMaxContentFileBytes=1024ull*1024ull",
            "kMaxContentSearchBytes=16ull*1024ull*1024ull",
            "kContentChunkBytes=64*1024",
            "enum class SearchContentEncoding",
            "AutoUtf",
            "Korean949",
            "Windows1252",
            "MB_ERR_INVALID_CHARS",
            "FILE_FLAG_OPEN_REPARSE_POINT",
            "if(cancel&&cancel->load())",
            "fxfile::boundedregex::Pattern",
            "kMaxMatchSteps=4ull*1024ull*1024ull",
            "StateKind::Split",
            "CompileResult::Unsupported",
        ):
            self.assertIn(token, header + search + bounded)
        self.assertNotIn("std::wregex", bounded)
        self.assertNotIn("std::regex", bounded)
        self.assertEqual(0, bounded.count("std::thread"))

    def test_content_encoding_prefers_bom_before_explicit_fallback(self):
        search = src("app/winui/m19_search.cpp")
        self.assertIn("return decodeCodePage(949", search)
        self.assertIn("return decodeCodePage(1252", search)
        self.assertLess(
            search.index("bytes[0]==0xff&&bytes[1]==0xfe"),
            search.index("switch(encoding)"),
        )

    def test_search_presets_are_bounded_atomic_and_backward_compatible(self):
        header = src("src/base/search_preset_store.h")
        store = src("src/base/search_preset_store.cpp")
        for token in (
            "kMaxItems=20",
            "search-presets-v1.txt",
            "MOVEFILE_REPLACE_EXISTING",
            "MOVEFILE_WRITE_THROUGH",
            "FILE_ATTRIBUTE_REPARSE_POINT",
            "std::wstring contentTerm",
            "int contentEncoding=0",
            'line==L"schema=1"',
            'line==L"schema=2"',
            'line==L"schema=3"',
            'line==L"schema=4"',
            "bool contentRegex=false",
            'std::wstring text=L"schema=4\\r\\n"',
        ):
            self.assertIn(token, header + store)
        self.assertNotIn("APPDATA\\fxfile", store)
        self.assertNotIn("scope", header)

    def test_px06_cancel_search_invalidates_worker_and_visible_row_paths(self):
        xaml=src("app/winui/MainWindow.xaml")
        header=src("app/winui/MainWindow.xaml.h")
        features=src("app/winui/m19_features.cpp")
        controller=src("app/winui/search_controller.cpp")
        self.assertIn('x:Name="SearchCancelButton" Content="검색 취소"',xaml)
        self.assertIn('IsEnabled="False" Click="OnCancelSearch"',xaml)
        self.assertIn('AutomationProperties.Name="진행 중인 검색 취소"',xaml)
        self.assertIn("void OnCancelSearch(",header)
        begin=features.split("void MainWindow::OnCancelSearch(",1)[1].split(
            "void MainWindow::OnSearchCompleted(",1)[0]
        for token in (
            "mClosing",
            "SearchPanel().Visibility()!=Visibility::Visible",
            "!SearchCancelButton().IsEnabled()",
            "mSearchController.invalidate();",
            "mSearchResultValid=false;",
            "mSearchResultPaths.clear();",
            "SearchMatches().Items().Clear();",
            "SearchLocateButton().IsEnabled(false);",
            "SearchCancelButton().IsEnabled(false);",
            "SearchRunButton().IsEnabled(true);",
            "검색을 취소했습니다 · 표시된 결과 없음",
        ):
            self.assertIn(token,begin)
        self.assertLess(begin.index("mSearchController.invalidate();"),
                        begin.index("SearchMatches().Items().Clear();"))
        run=features.split("void MainWindow::OnRunSearch(",1)[1].split(
            "void MainWindow::OnCancelSearch(",1)[0]
        self.assertIn("SearchCancelButton().IsEnabled(true);",run)
        self.assertIn("SearchCancelButton().IsEnabled(false);",run)
        self.assertLess(run.index("mSearchResultPaths.clear();"),
                        run.index("mSearchController.start("))
        self.assertLess(run.index("SearchMatches().Items().Clear();"),
                        run.index("mSearchController.start("))
        self.assertIn("++state_->epoch;",controller)
        self.assertIn("if(state_->cancel)state_->cancel->store(true);",controller)
        completed=features.split("void MainWindow::OnSearchCompleted(",1)[1].split(
            "std::wstring MainWindow::SelectedSearchMatchPath()",1)[0]
        self.assertLess(completed.index("if(accepted.disposition==Disposition::Ignored)return;"),
                        completed.index("SearchCancelButton().IsEnabled(false);"))
        self.assertIn("SearchCancelButton().IsEnabled(false);",completed)
        self.assertIn("SearchController::sameContext(",features)

    def test_cancel_gui_scrolls_only_its_own_search_panel_for_results(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import Mock

        gui=src("tests/winui/test_px06_search_cancel_gui.py")
        names={"owned_control", "visible_search_control"}
        tree=ast.parse(gui)
        helpers=[node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in names]
        self.assertEqual(len(helpers), 2)
        ns={}
        exec(compile(ast.Module(body=helpers,type_ignores=[]), "<search scroll>", "exec"),ns)
        locate=ns["visible_search_control"]
        result=Mock(element_info=SimpleNamespace(process_id=42))
        pane=Mock(element_info=SimpleNamespace(process_id=42))
        pane.iface_scroll.CurrentVerticallyScrollable=True
        candidate=Mock()
        candidate.exists.side_effect=[False,True]
        candidate.is_visible.return_value=True
        candidate.wrapper_object.return_value=result
        spec=Mock()
        spec.wrapper_object.return_value=pane
        element=lambda name: spec if name=="SearchPanel" else candidate
        self.assertIs(locate(element,"SearchCountText",42),result)
        pane.iface_scroll.SetScrollPercent.assert_called_once_with(-1,100)
        pane.iface_scroll.SetScrollPercent.reset_mock()
        candidate.exists.side_effect=None
        candidate.exists.return_value=False
        pane.element_info.process_id=43
        with self.assertRaisesRegex(AssertionError,"outside the owned process"):
            locate(element,"SearchCountText",42)
        pane.iface_scroll.SetScrollPercent.assert_not_called()
        # A missing optional idle control is not silently accepted for
        # required result data, and does not authorize any foreign action.
        pane.element_info.process_id=42
        self.assertIsNone(locate(element,"SearchLocateButton",42,required=False))
        with self.assertRaisesRegex(AssertionError,"not visible after scrolling"):
            locate(element,"SearchCountText",42)

    def test_dismissing_search_cancels_worker_and_clears_visible_state(self):
        features=src("app/winui/m19_features.cpp")
        self.assertIn("void MainWindow::CloseSearchPanel(){", features)
        close=features.split("void MainWindow::CloseSearchPanel(){",1)[1].split(
            "void MainWindow::OnToggleSearch(",1)[0]
        for token in ("mSearchController.invalidate();", "mSearchResultValid=false;",
                      "mSearchResultPaths.clear();", "SearchMatches().Items().Clear();",
                      "SearchRunButton().IsEnabled(true);",
                      "SearchCancelButton().IsEnabled(false);"):
            self.assertIn(token, close)
        self.assertEqual(features.count("SearchPanel().Visibility(Visibility::Collapsed);"), 1)
        self.assertLess(close.index("mSearchController.invalidate();"),
                        close.index("SearchPanel().Visibility(Visibility::Collapsed);"))
        for side_panel in ("app/winui/bookmark_features.cpp", "app/winui/filter_rule_features.cpp"):
            content=src(side_panel)
            self.assertIn("CloseSearchPanel();", content)
            self.assertNotIn("SearchPanel().Visibility(Visibility::Collapsed);", content)
        done=features.split("void MainWindow::OnSearchCompleted(",1)[1]
        self.assertLess(done.index("SearchPanel().Visibility()!=Visibility::Visible"),
                        done.index("mSearchController.accept(completion,live)"))

    def test_quick_search_and_search_button_use_one_exclusive_panel_transition(self):
        features=src("app/winui/m19_features.cpp")
        window=src("app/winui/MainWindow.xaml.cpp")
        self.assertIn("void MainWindow::ShowSearchPanel(){",features)
        show=features.split("void MainWindow::ShowSearchPanel(){",1)[1].split(
            "void MainWindow::OnToggleSearch(",1)[0]
        visible="SearchPanel().Visibility(Visibility::Visible);"
        for panel in ("WorkspacePanel", "BookmarkPanel", "FilterRulePanel",
                      "RecentActivityPanel", "HomeOverviewPanel"):
            hidden=panel+"().Visibility(Visibility::Collapsed);"
            self.assertLess(show.index(hidden),show.index(visible))
        self.assertEqual(features.count(visible),1)
        toggle=features.split("void MainWindow::OnToggleSearch(",1)[1].split(
            "void MainWindow::OnRunSearch(",1)[0]
        quick=window.split("void MainWindow::OnQuickSearchKeyDown(",1)[1].split(
            "void MainWindow::OnShellSizeChanged(",1)[0]
        self.assertNotIn(visible,quick)
        self.assertIn("ShowSearchPanel();",toggle)
        self.assertLess(quick.index("ShowSearchPanel();"),
                        quick.index("OnRunSearch(nullptr,nullptr);"))
        self.assertIn("SearchScopeBox().Text(hstring(path));",quick)
        self.assertIn("SearchTermBox().Text(hstring(term));",quick)

    def test_invalid_replacement_owns_search_panel_before_validation(self):
        features=src("app/winui/m19_features.cpp")
        submit=features.split("void MainWindow::OnRunSearch(",1)[1].split(
            "void MainWindow::OnCancelSearch(",1)[0]
        self.assertIn("mSearchController.invalidate();",submit)
        self.assertLess(submit.index("mSearchController.invalidate();"),
                        submit.index("mSearchController.start("))
        rejected=submit.split("    if(status==Start::InvalidRequest)",1)[0]
        self.assertIn('SearchCountText().Text(L"검색 결과 없음");',rejected)
        self.assertLess(rejected.index("SearchCancelButton().IsEnabled(false);"),
                        rejected.index('SearchCountText().Text(L"검색 결과 없음");'))
        pattern=submit.split("}else if(status==Start::InvalidPattern){",1)[1].split(
            "}else",1)[0]
        error='정규식이 올바르지 않습니다.'
        self.assertIn('SearchCountText().Text(L"'+error+'");',pattern)
        gui=src("tests/winui/test_px06_search_cancel_gui.py").split(
            "PX06_INVALID_REPLACEMENT_SENT_FROM_OWNED_FOCUS=PASS",1)[1].split(
            "PX06_INVALID_REPLACEMENT_CANCELS_OLD_SEARCH=PASS",1)[0]
        self.assertEqual(gui.count('window_text() == "'+error+'"'),2)
        completed=features.split("void MainWindow::OnSearchCompleted(",1)[1]
        self.assertLess(completed.index("Disposition::Ignored)return;"),
                        completed.index("SearchCountText().Text("))

    def test_search_on_virtual_pane_clears_previous_filesystem_scope(self):
        features=src("app/winui/m19_features.cpp")
        toggle=features.split("void MainWindow::OnToggleSearch(",1)[1].split(
            "void MainWindow::OnRunSearch(",1)[0]
        self.assertIn("pane.active<pane.filesystemPaths.size()?",toggle)
        self.assertIn("pane.filesystemPaths[pane.active]:std::wstring{};",toggle)
        self.assertIn("    SearchScopeBox().Text(hstring(path));",toggle)
        self.assertNotIn("if(!path.empty())SearchScopeBox()",toggle)
        self.assertIn("SearchActiveScopeText().Text(path.empty()?",toggle)
        self.assertIn("검색할 폴더를 직접 지정하세요.",toggle)

    def test_px06_scope_mode_and_partial_result_ui_are_explicit(self):
        xaml=src("app/winui/MainWindow.xaml")
        features=src("app/winui/m19_features.cpp")
        self.assertIn('x:Name="SearchActiveScopeText"',xaml)
        self.assertIn('AutomationProperties.Name="현재 검색 방식과 검색 위치"',xaml)
        run=features.split("void MainWindow::OnRunSearch(",1)[1].split(
            "void MainWindow::OnCancelSearch(",1)[0]
        for token in (
            "const auto submittedScope=context.scope;",
            "const bool useIndex=context.query.mode==",
            'std::wstring(useIndex?L"Windows 인덱스":L"직접 탐색")',
            'L" · 검색 중 · 위치: "+submittedScope',
            "SearchActiveScopeText().Text(hstring(",
        ):
            self.assertIn(token,run)
        done=features.split("void MainWindow::OnSearchCompleted(",1)[1].split(
            "std::wstring MainWindow::SelectedSearchMatchPath()",1)[0]
        for token in (
            'L"Windows 인덱스 · 위치: ":L"직접 탐색 · 위치: "',
            "scopeStatus+=completion.context.scope;",
            "result.resultLimited||result.traversalLimited||",
            "result.contentLimited||result.contentRegexLimited",
            'L" · 일부 결과만 표시됐을 수 있습니다"',
            'L" · 인덱싱된 항목만 검색"',
            'L" · 설정된 탐색 한도 안에서 완료"',
            "SearchActiveScopeText().Text(hstring(scopeStatus));",
            "직접 탐색으로 자동 전환하지 않았습니다",
        ):
            self.assertIn(token,done)
        self.assertLess(done.index("scopeStatus+=completion.context.scope;"),
                        done.index("SearchActiveScopeText().Text(hstring(scopeStatus));"))
        self.assertIn("SearchActiveScopeText().Text(",features.split(
            "void MainWindow::OnToggleSearch(",1)[1].split(
            "void MainWindow::OnRunSearch(",1)[0])

    def test_native_and_owned_gui_cover_compound_content_and_encoding_behavior(self):
        native = src("tests/winui/m19/m19_native_fixture.cpp")
        gui = src("tests/winui/test_m19_winui_features.py")
        for marker in (
            "INVALID_SIZE_RANGE_REJECTED",
            "INVALID_DATE_SYNTAX_REJECTED",
            "CONTENT_TOTAL_IO_BUDGET_16MIB",
            "EXPLICIT_CP949_CONTENT_MATCH",
            "EXPLICIT_WINDOWS1252_CONTENT_MATCH",
            "BOM_OVERRIDES_EXPLICIT_FALLBACK_ENCODING",
            "CONTENT_REGEX_GROUP_ALTERNATION_MATCH",
            "CONTENT_REGEX_UNSUPPORTED_LOOKAROUND_REJECTED",
            "CONTENT_REGEX_ADVERSARIAL_STEP_BUDGET",
            "SEARCH_PRESET_SCHEMA1_BACKWARD_COMPAT",
            "SEARCH_PRESET_SCHEMA2_BACKWARD_COMPAT",
            "SEARCH_PRESET_SCHEMA3_BACKWARD_COMPAT",
        ):
            self.assertIn(marker, native)
        for marker in (
            "REAL_SEARCH_V2_INVALID_REGEX_PRESTART_REJECT_PASS",
            "REAL_CONTENT_SEARCH_PRESET_RESTART_PASS",
            "REAL_CONTENT_REGEX_GROUP_ALTERNATION_PASS",
            "REAL_CONTENT_REGEX_INVALID_PRESTART_REJECT_PASS",
            "REAL_CONTENT_REGEX_PRESET_RESTART_PASS",
            "REAL_CONTENT_ENCODING_CP949_PASS",
            "REAL_CONTENT_ENCODING_WINDOWS1252_PASS",
        ):
            self.assertIn(marker, gui)


    def test_same_pane_right_tap_does_not_invalidate_in_flight_search(self):
        menus=src("app/winui/m22_transfers.cpp")
        main=src("app/winui/MainWindow.xaml.cpp")
        right_tap=menus.split("void MainWindow::OnFileRightTapped(",1)[1].split(
            "void MainWindow::UpdateSort(",1)[0]
        guard="if(workspace.model.activePane!=side){"
        self.assertIn(guard,right_tap)
        self.assertEqual(right_tap.count("ActivatePane(side);"),1)
        self.assertLess(right_tap.index("list.Items().IndexOf(clicked,index)"),
                        right_tap.index(guard))
        self.assertLess(right_tap.index(guard),
                        right_tap.index("list.SelectedItems().Clear();"))
        self.assertLess(right_tap.index("live.model.activePane!=side"),
                        right_tap.index("list.SelectedItems().Clear();"))
        # Same-pane context menus must retain selection and background
        # menu presentation; opposite-pane right-click still activates it.
        self.assertIn("if(!clicked.IsSelected())",right_tap)
        self.assertIn("ShowAppFileContextMenu(side,clicked,",right_tap)
        self.assertIn("ShowAppBackgroundContextMenu(side,list,",right_tap)
        self.assertEqual(right_tap.count("QueueSelectionPresentationUpdate();"),2)
        activate=main.split("void MainWindow::ActivatePane(int side)",1)[1].split(
            "void MainWindow::UpdateActivePaneChrome()",1)[0]
        self.assertIn("mSearchController.invalidate();",activate)
        self.assertIn("CancelTextPreview();",activate)
        # Both normal list taps use the same guarded pane activation.
        tap=main.split("void MainWindow::OnLeftPaneTapped(",1)[1].split(
            "bool MainWindow::FileListOwnsShortcutInput(",1)[0]
        self.assertIn("ActivatePaneFromListTap(0,sender,args);",tap)
        self.assertIn("ActivatePaneFromListTap(1,sender,args);",tap)
        self.assertIn("if(window.model.activePane!=side)ActivatePane(side);",tap)
        self.assertEqual(tap.count("ActivatePane(side);"),1)

    def test_accepted_active_folder_navigation_releases_search_controls(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main = src("app/winui/MainWindow.xaml.cpp")
        queue = main.split("void MainWindow::QueuePidl(", 1)[1].split(
            "bool MainWindow::QueueNextFolderPage(", 1)[0]
        queue_path = main.split("std::uint64_t MainWindow::QueuePath(", 1)[1].split(
            "void MainWindow::QueuePidl(", 1)[0]
        preview = src("app/winui/m24_preview.cpp")
        helper_start = preview.find("void MainWindow::SuspendTextPreviewForNavigation(")
        preview_helpers = (preview[helper_start:preview.index("void MainWindow::OnRevealTextPreview", helper_start)]
                           if helper_start >= 0 else "")
        features = src("app/winui/m19_features.cpp")
        reset = ""
        if "void MainWindow::ResetInterruptedSearchPresentation(" in features:
            reset = "void MainWindow::ResetInterruptedSearchPresentation(" + features.split(
                "void MainWindow::ResetInterruptedSearchPresentation(", 1)[1].split(
                "void MainWindow::CloseSearchPanel()", 1)[0]
        session = src("app/winui/session_coordinator.cpp")
        start = "void SessionCoordinator::invalidatePendingRestore() noexcept"
        invalidation = start + session.split(start,1)[1].split(
            "void SessionCoordinator::prepareForClose()",1)[0]
        code = r"""
#include <atomic>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
namespace fxfile::shellnav {
 enum class NavigationAction { Open, Refresh };
 struct Location { bool exists; bool valid()const{return exists;} };
}
using fxfile::shellnav::NavigationAction;
enum class Visibility { Visible, Collapsed };
struct Panel{::Visibility value=::Visibility::Visible;auto Visibility()const{return value;}};
struct Button { bool value;bool IsEnabled()const{return value;}void IsEnabled(bool v){value=v;} };
struct Label {std::wstring value=L"original";void Text(const wchar_t* v){value=v;}};
struct SessionCoordinator {
 struct State {std::atomic_uint64_t epoch{4},revision{17};} state;
 State* state_=&state;
 void invalidatePendingRestore() noexcept;
 bool canPublish(std::uint64_t epoch) const {
  return epoch==state.epoch.load()&&state.revision.load()==17;
 }
};
struct MainWindow {
 SessionCoordinator mSessionCoordinator;
 bool mClosing=false;
 struct Snapshot { std::wstring parsingName=L"C:/owned"; fxfile::shellnav::Location folder{true}; };
 struct FolderTab {Snapshot current;auto const& snapshot()const{return current;}};
 struct Pane {unsigned active=0;std::vector<FolderTab> tabs{{}};std::vector<std::wstring> filesystemPaths{L"C:/owned"};};
 struct Model {int activePane=0;Pane panes[2];};
 struct FileList {struct Reveal{void clear(){}} fileCommandReveal;};
 struct Tab {Model model;std::wstring fileOperationNotice;FileList fileLists[2];
             bool fileInfoPaneVisible=true,textPreviewEnabled=true;} tab;
 auto& ActiveWindowTab(){return tab;}
 struct Nav {
  std::uint64_t id=88;int parsing=0,refresh=0;
  std::uint64_t submitActive(Model&,int,fxfile::shellnav::Location,NavigationAction a){
   if(a==NavigationAction::Refresh)++refresh;
   return id;
  }
  std::uint64_t submitParsing(Model&,int,unsigned,std::wstring,bool){++parsing;return id;}
 } nav;
 Nav* mShellNavigation=&nav;
 struct Search{int invalidations=0;void invalidate(){++invalidations;}} mSearchController;
 struct FileOps{void invalidateRenameOwnerOnNavigation(){}} mFileOperations;
 struct {void invalidateOpen(){}} mFileFavorites;
 struct Restore{int resets[2]{};void reset(int side){++resets[side];}} mWorkspaceRestore;
 struct Recent {std::uint64_t ids[2]{};void trackFolderNavigation(int side,std::uint64_t id){ids[side]=id;}} mRecentActivity;
 std::uint64_t mNavigationLoadingRequest=0;
 struct {std::uint64_t route=5;} mAddressSuggestionOwner;
 void HideAddressSuggestions(){mAddressSuggestionOwner.route=0;}
 int previewCancels=0,previewRestarts=0;
 std::uint64_t mTextPreviewSuspendedNavigation=0;
 Label previewBody,previewStatus;
 auto& TextPreviewBody(){return previewBody;}
 auto& TextPreviewStatus(){return previewStatus;}
 void CancelTextPreview(){++previewCancels;}
 void QueueTextPreview(){++previewRestarts;mTextPreviewSuspendedNavigation=0;}
 void SuspendTextPreviewForNavigation(std::uint64_t);
 void ResumeTextPreviewAfterNavigation(std::uint64_t);

 void UpdateNavigationChrome(){}
 Panel panel;Button run{false},cancel{true};Label status,count,scope;
 auto& SearchPanel(){return panel;}
 auto& SearchRunButton(){return run;}
 auto& SearchCancelButton(){return cancel;}
 auto& SearchCountText(){return count;}
 auto& SearchActiveScopeText(){return scope;}
 auto& StatusText(){return status;}
 void ResetInterruptedSearchPresentation(const wchar_t*);
 void TraceG01OwnedStartup(const char*){}
 std::uint64_t QueuePath(int,std::wstring,bool);
 void QueuePidl(int,fxfile::shellnav::Location,NavigationAction);
};
""" + invalidation + reset + preview_helpers + "std::uint64_t MainWindow::QueuePath(" + queue_path + "void MainWindow::QueuePidl(" + queue + r"""
int main(){
 int failures=0;
 auto check=[&](bool ok,const char* name){
  if(!ok){std::cerr<<name<<'\n';++failures;}
 };
 auto still=[](const MainWindow& w){return !w.run.value&&w.cancel.value&&w.scope.value==L"original";};
 MainWindow active;active.QueuePidl(0,{true},NavigationAction::Open);
 check(active.mAddressSuggestionOwner.route==0,"accepted foreground nav retires candidate ownership");
 check(active.mSearchController.invalidations==1&&active.run.value&&!active.cancel.value&&
       active.count.value!=L"original"&&active.scope.value!=L"original","accepted active navigation");
 MainWindow rejected;rejected.nav.id=0;rejected.QueuePidl(0,{true},NavigationAction::Open);
 check(rejected.mSearchController.invalidations==0&&still(rejected),"unaccepted active navigation");
 MainWindow invalid;invalid.QueuePidl(0,{false},NavigationAction::Open);
 check(invalid.mSearchController.invalidations==0&&still(invalid),"invalid location");
 MainWindow other;other.QueuePidl(1,{true},NavigationAction::Open);
 check(other.mSearchController.invalidations==0&&still(other),"opposite pane");
 MainWindow refresh;refresh.QueuePidl(0,{true},NavigationAction::Refresh);
 check(refresh.mSearchController.invalidations==0&&still(refresh),"refresh");
 check(refresh.mAddressSuggestionOwner.route&&rejected.mAddressSuggestionOwner.route&&
       other.mAddressSuggestionOwner.route,"refresh, rejection and background keep candidate ownership");
 MainWindow refusedWithNotice;refusedWithNotice.nav.id=0;
 refusedWithNotice.tab.fileOperationNotice=L"partial operation";
 refusedWithNotice.QueuePidl(0,{true},NavigationAction::Open);
 check(refusedWithNotice.mWorkspaceRestore.resets[0]==0&&
       refusedWithNotice.tab.fileOperationNotice==L"partial operation",
       "refused shell submission must retain workspace recovery and the file warning");
 MainWindow invalidWithNotice;invalidWithNotice.tab.fileOperationNotice=L"partial operation";
 invalidWithNotice.QueuePidl(1,{false},NavigationAction::Open);
 check(invalidWithNotice.mWorkspaceRestore.resets[1]==0&&
       invalidWithNotice.tab.fileOperationNotice==L"partial operation",
       "invalid location must not discard background recovery or the file warning");
 MainWindow acceptedWithNotice;acceptedWithNotice.tab.fileOperationNotice=L"partial operation";
 acceptedWithNotice.QueuePidl(1,{true},NavigationAction::Open);
 check(acceptedWithNotice.mWorkspaceRestore.resets[1]==1&&
       acceptedWithNotice.mWorkspaceRestore.resets[0]==0&&
       acceptedWithNotice.tab.fileOperationNotice==L"partial operation",
       "accepted navigation replaces only its own workspace recovery");
 MainWindow refreshWithNotice;refreshWithNotice.tab.fileOperationNotice=L"partial operation";
 refreshWithNotice.QueuePidl(0,{true},NavigationAction::Refresh);
 check(refreshWithNotice.mWorkspaceRestore.resets[0]==0&&
       refreshWithNotice.tab.fileOperationNotice==L"partial operation",
       "refresh must retain workspace recovery and the file warning");
 MainWindow hidden;hidden.panel.value=Visibility::Collapsed;
 hidden.QueuePidl(0,{true},NavigationAction::Open);
 check(hidden.mSearchController.invalidations==1&&still(hidden),"hidden panel is untouched");
 MainWindow typed;typed.QueuePath(0,L"C:/another",false);
 check(typed.mSearchController.invalidations==1&&typed.run.value&&!typed.cancel.value&&
       typed.nav.parsing==1&&typed.mRecentActivity.ids[0]==88,"typed active location");
 MainWindow refused;refused.nav.id=0;refused.QueuePath(0,L"C:/another",false);
 check(refused.mSearchController.invalidations==0&&still(refused),"rejected typed location");
 MainWindow background;background.QueuePath(1,L"C:/another",false);
 check(background.mSearchController.invalidations==0&&still(background),"background path");
 MainWindow same;same.QueuePath(0,L"C:/owned",true);
 check(same.mSearchController.invalidations==0&&still(same)&&same.nav.refresh==1&&same.nav.parsing==0&&same.mRecentActivity.ids[0]==0,
       "locate command retains its same-folder refresh before closing the panel");
 MainWindow locate;locate.QueuePath(0,L"C:/another",true);
 check(locate.mSearchController.invalidations==0&&still(locate)&&locate.nav.parsing==1,
       "locate command may close its own panel after accepted different-folder navigation");
 check(active.previewCancels==1&&refresh.previewCancels==1,
       "accepted active PIDL navigation cancels the previous preview");
 check(rejected.previewCancels==0&&invalid.previewCancels==0&&other.previewCancels==0,
       "failed, invalid and background PIDL leave active preview alone");
 check(typed.previewCancels==1&&same.previewCancels==1&&locate.previewCancels==1,
       "accepted active paths including search-locate refresh cancel the previous preview");
 check(refused.previewCancels==0&&background.previewCancels==0,
       "rejected or inactive path cannot cancel the active preview");
 MainWindow right;right.tab.model.activePane=1;right.QueuePidl(1,{true},NavigationAction::Open);
 const auto foregroundNotice=right.status.value;
 right.nav.id=99;
 right.QueuePath(0,L"C:/left",false);
 check(right.mNavigationLoadingRequest==88&&right.status.value==foregroundNotice,
       "a background path replaced the foreground loading request");
 right.nav.id=0;
 right.QueuePath(0,L"C:/left",false);
 check(right.mNavigationLoadingRequest==88&&right.status.value==foregroundNotice,
       "a refused background path cleared the foreground loading request");
 right.QueuePidl(0,{false},NavigationAction::Open);
 check(right.status.value==foregroundNotice,"invalid background PIDL changed the status");
 right.QueuePidl(0,{true},NavigationAction::Open);
 check(right.mNavigationLoadingRequest==88&&right.status.value==foregroundNotice,
       "a refused background PIDL cleared the foreground loading request");
 right.nav.id=100;
 right.QueuePidl(0,{true},NavigationAction::Refresh);
 check(right.mNavigationLoadingRequest==88&&right.status.value==foregroundNotice&&right.nav.refresh==1,
       "a background refresh replaced the foreground loading request");
 check(right.previewCancels==1,"active right pane owns preview independent of pane numbering");
 check(active.previewBody.value.empty()&&typed.previewBody.value.empty()&&same.previewBody.value.empty(),
       "accepted foreground navigation hides previously rendered text immediately");
 check(other.previewBody.value==L"original"&&refused.previewBody.value==L"original",
       "background and rejected navigation preserve the current preview");
 MainWindow refusedPathNotice;refusedPathNotice.nav.id=0;
 refusedPathNotice.tab.fileOperationNotice=L"partial operation";
 refusedPathNotice.QueuePath(0,L"C:/new",false);
 check(refusedPathNotice.tab.fileOperationNotice==L"partial operation",
       "refused path must preserve the previous file warning");
 MainWindow samePathNotice;samePathNotice.tab.fileOperationNotice=L"partial operation";
 samePathNotice.QueuePath(0,L"C:/owned",true);
 check(samePathNotice.tab.fileOperationNotice==L"partial operation",
       "same-folder search refresh must preserve the previous file warning");
 MainWindow changedPathNotice;changedPathNotice.tab.fileOperationNotice=L"partial operation";
 changedPathNotice.QueuePath(0,L"C:/new",false);
 check(changedPathNotice.tab.fileOperationNotice==L"partial operation",
       "accepted path change retires the previous file warning");
 MainWindow opaque;opaque.tab.textPreviewEnabled=false;opaque.QueuePath(0,L"C:/another",false);
 check(opaque.previewBody.value==L"original"&&opaque.mTextPreviewSuspendedNavigation==0,
       "navigation does not opt in");
 typed.ResumeTextPreviewAfterNavigation(999);
 check(typed.previewRestarts==0,"an old navigation cannot resume a newer preview");
 typed.ResumeTextPreviewAfterNavigation(88);
 typed.ResumeTextPreviewAfterNavigation(88);
 check(typed.previewRestarts==1,"only the matching navigation resumes, once");
 opaque.ResumeTextPreviewAfterNavigation(88);
 check(opaque.previewRestarts==0,"settling a navigation does not opt in");
 auto restore=[&](const MainWindow& w,bool shouldPublish,const char* name){
  check(w.mSessionCoordinator.canPublish(4)==shouldPublish&&
        w.mSessionCoordinator.state.revision.load()==17,name);
 };
 restore(active,false,"accepted foreground PIDL invalidates the late session");
 restore(rejected,true,"rejected PIDL leaves the restore current");
 restore(invalid,true,"invalid PIDL leaves the restore current");
 restore(other,true,"background PIDL leaves the restore current");
 restore(refresh,true,"a refresh leaves the restore current");
 restore(typed,false,"accepted foreground path invalidates the late session");
 restore(refused,true,"refused path leaves the restore current");
 restore(background,true,"background path leaves the restore current");
 restore(same,false,"an accepted search locate overrides the session");
 restore(locate,false,"accepted different-folder locate overrides the session");
 auto fresh=typed.mSessionCoordinator.state.epoch.fetch_add(1)+1;
 check(typed.mSessionCoordinator.canPublish(fresh),"a newly requested restore may publish");
 return failures!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-nav-controls-") as folder:
            path = Path(folder)
            unit, binary = path / "queue.cpp", path / "queue.exe"
            unit.write_text(code, encoding="utf-8")
            built = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                    str(unit), "-o", str(binary)], capture_output=True, text=True, timeout=40)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


    def test_locate_button_rechecks_result_owner_without_selection_event(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=src("app/winui/MainWindow.xaml.cpp")
        chrome=main.split("void MainWindow::UpdateActivePaneChrome()",1)[1].split(
            "        const bool left=",1)[0]
        features=src("app/winui/m19_features.cpp")
        selection_start=features.index("void MainWindow::OnSearchMatchSelectionChanged(")
        helper_start=features.rfind("void MainWindow::UpdateSearchLocateAvailability()",0,
                                    selection_start)
        projection_start=selection_start if helper_start<0 else helper_start
        projection=features[projection_start:features.index(
            "void MainWindow::OnLocateSearchMatch(")]
        fixture=r"""
#include <cassert>
#include <string>
struct IInspectable {};
struct SelectionChangedEventArgs {};
struct Button {
 bool enabled=true,available=true;
 explicit operator bool()const{return available;}
 void IsEnabled(bool value){enabled=value;}
};
struct MainWindow {
 struct Tab { int identity=1; struct {int activePane=0;} model; } tab;
 int mBookmarkButtonsWindow=1,mBookmarkButtonsPane=0;
 bool live=true,mClosing=false;
 Button locate;
 Tab& ActiveWindowTab(){return tab;}
 void RefreshBookmarks(){}
 Button& SearchLocateButton(){return locate;}
 std::wstring SelectedSearchMatchPath(){return live?L"one":L"";}
 void UpdateActivePaneChrome();
 void UpdateSearchLocateAvailability();
 void OnSearchMatchSelectionChanged(IInspectable const&,SelectionChangedEventArgs const&);
};
""" + projection + "void MainWindow::UpdateActivePaneChrome()" + chrome + r"""
}
int main(){
 MainWindow window;
 window.OnSearchMatchSelectionChanged({},{});
 assert(window.locate.enabled);
 window.live=false; // Selection is retained for an inactive search owner.
 window.tab.model.activePane=1;
 window.UpdateActivePaneChrome();
 assert(!window.locate.enabled);
 window.live=true;
 window.tab.model.activePane=0;
 window.UpdateActivePaneChrome();
 assert(window.locate.enabled);
 window.live=false;
 window.OnSearchMatchSelectionChanged({},{});
 assert(!window.locate.enabled);
 window.live=true;
 window.locate.available=false;
 window.UpdateSearchLocateAvailability();
 assert(!window.locate.enabled);
 window.locate.available=true;
 window.mClosing=true;
 window.UpdateSearchLocateAvailability();
 assert(!window.locate.enabled);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-locate-owner-") as folder:
            path=Path(folder)
            source,exe=path/"probe.cpp",path/"probe.exe"
            source.write_text(fixture,encoding="utf-8")
            result=subprocess.run([compiler,"-std=c++20",str(source),"-o",str(exe)],
                                  text=True,capture_output=True,timeout=40)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_changing_panes_releases_running_search_controls(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        activate = src("app/winui/MainWindow.xaml.cpp").split(
            "void MainWindow::ActivatePane(int side)", 1)[1].split(
            "        const auto& nav=Current();", 1)[0]
        reset = "void MainWindow::ResetInterruptedSearchPresentation(" + src(
            "app/winui/m19_features.cpp").split(
            "void MainWindow::ResetInterruptedSearchPresentation(", 1)[1].split(
            "void MainWindow::CloseSearchPanel()", 1)[0]
        code = r"""
#include <iostream>
#include <string>
namespace fxfile::explorerui {enum class Command{ActivatePane};}
enum class Visibility { Visible, Collapsed };
struct Panel {
 ::Visibility value=::Visibility::Visible;
 auto Visibility()const{return value;}
};
struct Button { bool value; bool IsEnabled()const{return value;} void IsEnabled(bool v){value=v;} };
struct Label { std::wstring value=L"original"; void Text(const wchar_t* text){value=text;} };
struct MainWindow {
 bool mClosing=false;
 struct Tab { struct Model { int activePane=0; } model; } tab;
 auto& ActiveWindowTab(){return tab;}
 struct Ops { int invalidations=0; void invalidateRenameOwnerOnNavigation(){++invalidations;} } mFileOperations;
 struct {void invalidateOpen(){}} mFileFavorites;
 struct Search { int invalidations=0; void invalidate(){++invalidations;} } mSearchController;
 struct Work { bool allow=true; struct Result { bool accepted; };
  Result dispatch(fxfile::explorerui::Command,int){return {allow};} } mWorkspace;
 Panel panel; Button run{true},cancel{false}; Label count,scope;
 int previewCancels=0,addressRetirements=0;
 void CancelTextPreview(){++previewCancels;}
 void HideAddressSuggestions(){++addressRetirements;}

 auto& SearchPanel(){return panel;}
 auto& SearchRunButton(){return run;}
 auto& SearchCancelButton(){return cancel;}
 auto& SearchCountText(){return count;}
 auto& SearchActiveScopeText(){return scope;}
 void ResetInterruptedSearchPresentation(const wchar_t*);
 void ActivatePane(int side);
};
""" + reset + "\nvoid MainWindow::ActivatePane(int side)\n" + activate + r"""
}
int main(){
 int failures=0;
 auto check=[&](bool ok,const char* name){
  if(!ok){std::cerr<<name<<'\n';++failures;}
 };
 auto busy=[](MainWindow& w){w.run.value=false;w.cancel.value=true;};
 MainWindow switched;busy(switched);switched.ActivatePane(1);
 check(switched.addressRetirements==1&&switched.previewCancels==1&&switched.mSearchController.invalidations==1&&switched.run.value&&!switched.cancel.value&&
       switched.count.value!=L"original"&&switched.scope.value!=L"original","running visible search");
 MainWindow same;busy(same);same.ActivatePane(0);
 check(same.addressRetirements==0&&same.previewCancels==1&&same.mSearchController.invalidations==0&&!same.run.value&&same.cancel.value&&
       same.scope.value==L"original","unchanged pane must keep its search");
 MainWindow idle;idle.ActivatePane(1);
 check(idle.mSearchController.invalidations==1&&idle.run.value&&!idle.cancel.value&&
       idle.scope.value==L"original","idle panel should not be rewritten");
 MainWindow hidden;hidden.panel.value=Visibility::Collapsed;busy(hidden);hidden.ActivatePane(1);
 check(hidden.mSearchController.invalidations==1&&hidden.scope.value==L"original","hidden panel untouched");
 MainWindow refused;busy(refused);refused.mWorkspace.allow=false;refused.ActivatePane(1);
 check(refused.previewCancels==0&&refused.mSearchController.invalidations==0&&!refused.run.value&&refused.scope.value==L"original","refused activation");
 return failures!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-pane-controls-") as folder:
            path = Path(folder)
            unit, binary = path / "pane.cpp", path / "pane.exe"
            unit.write_text(code, encoding="utf-8")
            built = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                    str(unit), "-o", str(binary)], capture_output=True, text=True, timeout=40)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_selecting_new_tabs_restores_interrupted_search_controls(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=src("app/winui/MainWindow.xaml.cpp")
        reset="void MainWindow::ResetInterruptedSearchPresentation("+src(
            "app/winui/m19_features.cpp").split(
            "void MainWindow::ResetInterruptedSearchPresentation(",1)[1].split(
            "void MainWindow::CloseSearchPanel()",1)[0]
        body=[]
        for method,anchor in (("OnLeftTabSelectionChanged","Refresh("),
                              ("OnRightTabSelectionChanged","Refresh("),
                              ("SuspendActiveWindowTab","auto& state=")):
            block=source.split("void MainWindow::"+method+"(",1)[1]
            start=block.index("mSearchController.invalidate();")
            body.append(block[start:block.index(anchor,start)])
        close=source.split("void MainWindow::CloseFolderTab(",1)[1]
        begin=close.index("if(activeSearch){")
        body.append(close[begin:close.index("// Accepted search rows",begin)])
        fixture=r"""
#include <string>
enum class Visibility { Visible, Collapsed };
struct Panel { ::Visibility state=::Visibility::Visible; auto Visibility()const{return state;} };
struct Button {bool on; bool IsEnabled()const{return on;}void IsEnabled(bool v){on=v;}};
struct Label {std::wstring value=L"before";void Text(const wchar_t* t){value=t;}};
struct MainWindow {
    bool mClosing=false;
    struct Search {int count=0; void invalidate(){++count;}} mSearchController;
    Panel panel;
    Button run{false},cancel{true};
    Label count,scope;
    auto& SearchPanel(){return panel;}
    auto& SearchRunButton(){return run;}
    auto& SearchCancelButton(){return cancel;}
    auto& SearchCountText(){return count;}
    auto& SearchActiveScopeText(){return scope;}
    void ResetInterruptedSearchPresentation(const wchar_t*);
    void change(int kind,[[maybe_unused]] bool activeSearch=true){switch(kind){
""" + "".join(f"case {i}: {{ {branch} break; }}\n" for i,branch in enumerate(body)) + r"""
    }}
};
""" + reset + r"""
int main(){
    for(int kind=0;kind<4;++kind){
        MainWindow busy;
        busy.change(kind);
        if(busy.mSearchController.count!=1||!busy.run.on||busy.cancel.on||busy.scope.value==L"before")return kind+1;
        MainWindow idle;
        idle.run.on=true;
        idle.cancel.on=false;
        idle.change(kind);
        if(idle.scope.value!=L"before")return kind+5;
        MainWindow hidden;
        hidden.panel.state=Visibility::Collapsed;
        hidden.change(kind);
        if(hidden.scope.value!=L"before")return kind+9;
    }
    MainWindow backgroundClose;
    backgroundClose.change(3,false);
    if(backgroundClose.mSearchController.count||backgroundClose.run.on||
       !backgroundClose.cancel.on||backgroundClose.scope.value!=L"before")return 13;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-tab-controls-") as folder:
            root=Path(folder)
            unit=root/"tab.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"search tab controls case {ran.returncode}")

    def test_search_preset_write_requires_a_successfully_read_model(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=src("app/winui/search_preset_features.cpp")

        def section(start,end):
            index=code.index(start)
            return code[index:code.index(end,index)]

        handlers=section("void MainWindow::InitializeSearchPresets(",
                         "fxfile::searchpresets::Preset MainWindow::SearchPresetFromUi(")
        handlers+=section("void MainWindow::OnSaveSearchPreset(",
                          "void MainWindow::OnApplySearchPreset(")
        handlers+=section("void MainWindow::OnDeleteSearchPreset(","} // namespace winrt::")
        handlers+=section("void MainWindow::RefreshSearchPresetManager(",
                          "void MainWindow::OnSearchPresetSelectionChanged(")
        fixture=Path(__file__).with_name("native_search_preset_store_mutation.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-search-preset-mutation-") as tmp:
            root=Path(tmp)
            (root/"search-preset-mutations.inc").write_text(handlers,encoding="utf-8")
            exe=root/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                  "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),11)

    def test_stale_preset_selection_event_cannot_apply_the_current_index(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code = src("app/winui/search_preset_features.cpp")
        start = code.index("void MainWindow::OnSearchPresetSelectionChanged(")
        end = code.index("void MainWindow::OnNewSearchPreset(", start)
        fixture = Path(__file__).with_name("native_search_preset_selection.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-search-selection-") as root:
            root = Path(root)
            (root / "search-selection.inc").write_text(code[start:end], encoding="utf-8")
            executable = root / "probe.exe"
            build = subprocess.run([compiler, "-std=c++20", "-I", str(root), str(fixture),
                                    "-o", str(executable)], text=True, capture_output=True,
                                   timeout=45)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(executable)], text=True, capture_output=True,
                                    timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 10)


class SearchLocatePresentationContract(unittest.TestCase):
    def test_locating_in_the_current_folder_uses_fresh_owned_snapshot(self):
        app=Path(__file__).resolve().parents[2]/"app/winui"
        ui=(app/"MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        features=(app/"m19_features.cpp").read_text(encoding="utf-8-sig")
        self.assertIn("QueuePath(mSearchResultContext.side,containingFolder,true)",features)
        queue=ui.split("std::uint64_t MainWindow::QueuePath(",1)[1].split(
            "void MainWindow::QueuePidl(",1)[0]
        self.assertIn("const bool refreshCurrent=current&&current->folder.valid()",queue)
        self.assertIn("if(refreshCurrent){",queue)
        self.assertIn("current->parsingName==path||pane.filesystemPaths[pane.active]==path",queue)
        self.assertIn("fxfile::shellnav::NavigationAction::Refresh",queue)
        self.assertIn("mShellNavigation->submitParsing(",queue)
        delivery=ui.split("reveal.completeNavigation(",1)[1].split("sameFolder);",1)[0]
        self.assertIn("(completed.action==Action::Open||",delivery)
        self.assertIn("completed.action==Action::Refresh",delivery)

    def test_only_accepted_search_reveal_without_rows_reports_not_shown(self):
        source=(Path(__file__).resolve().parents[2]/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        result=source.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        self.assertIn("acceptedSearchLocate=true;",result.split("if(reveal.navigationRequest){",1)[1].split("}else if(completed.action",1)[0])
        notice=result.split("auto reportSearchTargetNotShown=",1)[1].split("};",1)[0]
        self.assertIn("!acceptedSearchLocate",notice)
        self.assertIn("completed.side!=ActiveWindowTab().model.activePane",notice)
        self.assertIn("view.SelectedItems().Size()==0",notice)
        self.assertIn("폴더 목록에서 검색 결과를 표시할 수 없습니다.",notice)
        self.assertNotIn("GetFileAttributes",notice)
        self.assertEqual(result.count("reportSearchTargetNotShown();"),2)
        self.assertRegex(result,r"Refresh\(activeStatus,[^;]+\);\s+reportSearchTargetNotShown\(\);")



if __name__ == "__main__":
    unittest.main()
