"""Focused source contracts for pane tab closing and paste discoverability."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "app" / "winui"


def source(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


class PaneTabClosePasteContract(unittest.TestCase):
    def test_both_panes_request_native_close(self):
        xaml = source("MainWindow.xaml")
        self.assertEqual(xaml.count('TabCloseRequested="OnPaneTabCloseRequested"'), 2)
        impl = source("MainWindow.xaml.cpp")
        for token in ("item.IsClosable(true)", "item.MinWidth(176)", "item.MaxWidth(240)",
                      "void MainWindow::OnPaneTabCloseRequested(",
                      "args.Tab()", "current.routeIds[liveIndex]!=route",
                      "DispatcherQueue().TryEnqueue(",
                      "Command::CloseTabAt,side,index",
                      "if(visible)Refresh(", "RefreshTabs(side);",
                      "pane.tabs.size()<=1",
                      "mShellNavigation->forget(change.releasedRoute)"):
            self.assertIn(token, impl)

    def test_background_close_preserves_active_state_and_sort(self):
        model = (ROOT.parents[1] / "src" / "base" / "explorer_ui_state.cpp").read_text(encoding="utf-8")
        controller = source("window_workspace_controller.cpp")
        self.assertIn("case Command::CloseTabAt:", model)
        self.assertIn("const auto closing=command==Command::CloseTab?pane.active:tab;", model)
        self.assertIn("if(closing<pane.active)--pane.active;", model)
        self.assertIn("if(targetedClose&&closing>=modes.size())return {};", controller)
        self.assertIn("modes.erase(modes.begin()+static_cast<std::ptrdiff_t>(closing))", controller)
        self.assertIn("state.fileLists[side].sortMode=modes[pane.active]", controller)
        self.assertIn("targeted_close_preserves_active_folder_and_pane",
            (ROOT.parents[1] / "tests" / "winui" / "m20" / "m20_native_fixture.cpp").read_text(encoding="utf-8"))
        self.assertIn("tabs.dispatch(Command::CloseTabAt,0,0)",
            (ROOT.parents[1] / "tests" / "winui" / "native_workspace_replace_invariant.cpp").read_text(encoding="utf-8"))

    def test_closing_middle_tab_removes_exact_visual_item(self):
        impl = source("MainWindow.xaml.cpp")
        close = impl.split("void MainWindow::CloseFolderTab(", 1)[1].split(
            "void MainWindow::OnCloseTabClicked(", 1)[0]
        self.assertIn("const auto countBefore=pane.tabs.size();", close)
        self.assertIn("view.TabItems().Size()==countBefore", close)
        self.assertIn("mPopulatingTabs=true;", close)
        self.assertIn("view.TabItems().RemoveAt(static_cast<std::uint32_t>(index))", close)
        self.assertIn("mPopulatingTabs=wasPopulating;", close)
        self.assertNotIn("RemoveAtEnd()", close)

    def test_tab_view_item_keeps_its_original_route(self):
        impl = source("MainWindow.xaml.cpp")
        refresh = impl.split("void MainWindow::RefreshTabs(",1)[1].split(
            "void MainWindow::ClearFileDetails(",1)[0]
        self.assertIn("item.Tag(winrt::box_value(pane.routeIds[view.TabItems().Size()]))",refresh)
        compare=refresh.index("winrt::unbox_value_or<std::uint64_t>(item.Tag(),0)!=route")
        replace=refresh.index("view.TabItems().SetAt(i,replacement)")
        self.assertLess(compare,replace)
        self.assertIn("replacement.Tag(winrt::box_value(route))",refresh)
        close=impl.split("void MainWindow::OnPaneTabCloseRequested(",1)[1].split(
            "void MainWindow::OnSplitClicked(",1)[0]
        self.assertLess(close.index("requested.Tag(),0)!=route"),
                        close.index("DispatcherQueue().TryEnqueue("))

    def test_right_close_respects_split_lifetime_before_dispatch(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        impl=source("MainWindow.xaml.cpp")
        close,tail=impl.split("void MainWindow::OnPaneTabCloseRequested(",1)[1].split(
            "void MainWindow::OnSplitClicked(",1)
        queue=close[close.index("        auto weak=get_weak();"):close.rindex("    }")]
        a=tail.index("        if(!mWorkspace.dispatch(")
        b=tail.index("        mFileOperations.invalidateRenameOwnerOnNavigation();",a)
        fixture=Path(__file__).with_name("native_pane_close_queue_owner.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-tab-close-owner-") as tmp:
            folder=Path(tmp)
            (folder/"pane-close-toggle.inc").write_text(tail[a:b],encoding="utf-8")
            (folder/"pane-close-queue.inc").write_text(queue,encoding="utf-8")
            exe=folder/"probe.exe"
            build=subprocess.run([cc,"-std=c++20","-I",tmp,str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            proc=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
            self.assertEqual(proc.stdout.count("PASS "),8)

    def test_queued_close_uses_stable_route_not_stale_index(self):
        impl = source("MainWindow.xaml.cpp")
        handler = impl.split("void MainWindow::OnPaneTabCloseRequested(", 1)[1].split(
            "void MainWindow::OnSplitClicked(", 1)[0]
        self.assertIn("DispatcherQueue().TryEnqueue([weak,side,identity,route,splitGeneration]", handler)
        self.assertIn("current.routeIds[liveIndex]!=route", handler)
        self.assertIn("if(liveIndex==current.routeIds.size())return;", handler)
        self.assertIn("ui->CloseFolderTab(side,liveIndex);", handler)
        self.assertNotIn("current.routeIds[index]!=route", handler)
        self.assertNotIn("ui->CloseFolderTab(side,index);", handler)

    def test_closed_tab_metadata_and_detail_completions_check_bounds_first(self):
        impl = source("MainWindow.xaml.cpp")
        meta = impl.split("const bool started=mFileMetadata.start(", 1)[1].split(
            "if(!started){", 1)[0]
        detail = impl.split("const bool started=mFileDetails.start(", 1)[1].split(
            "if(!started)listState.invalidateDetails();", 1)[0]
        for callback in (meta, detail):
            self.assertIn("if(ui->mClosing||side<0||side>1)return;", callback)
            bounds = "if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||"
            self.assertIn(bounds, callback)
            self.assertIn("tab>=pane.pending.size()||pane.active!=tab||", callback)
            self.assertIn("pane.routeIds[tab]!=route", callback)
            self.assertLess(callback.index(bounds), callback.index("pane.tabs[tab].snapshot()"))
        self.assertLess(meta.index("current.acceptsMetadata(ticket,route,tab)"),
                        meta.index("pane.tabs[tab].snapshot()"))

    def test_closing_tab_before_active_rebases_route_owned_list_state(self):
        controller = source("window_workspace_controller.cpp")
        list_state = source("file_list_state.h")
        group = source("file_group_tab_cache.h")
        collapse = source("file_group_presentation.h")
        impl = source("MainWindow.xaml.cpp")
        native = (ROOT.parents[1] / "tests" / "winui" /
                  "native_workspace_replace_invariant.cpp").read_text(encoding="utf-8")
        self.assertIn("state.fileLists[side].onTabClosed(closing,result.releasedRoute,side);",
                      controller)
        for term in ("groupTabCache.onTabClosed(removed,closedRoute,side)",
                     "groupCollapse.shiftTabAfterClose(removed,side)",
                     "if(visibleRoute&&visibleTab>removed)--visibleTab",
                     "if(fileCommandReveal.route&&fileCommandReveal.tab>removed)",
                     "if(metadataRoute==closedRoute)invalidateMetadata()",
                     "if(route==closedRoute)invalidateDetails()"):
            self.assertIn(term, list_state)
        self.assertIn("saved.collapse.shiftTabAfterClose(removed,side)", group)
        self.assertIn("collapse_.shiftTabAfterClose(removed,side)", group)
        self.assertIn("void shiftTabAfterClose(std::size_t removed,int side)", collapse)
        close = impl.split("void MainWindow::CloseFolderTab(", 1)[1].split(
            "void MainWindow::OnCloseTabClicked(", 1)[0]
        self.assertIn("if(index<previousActive){", close)
        for call in ("FillFiles(side);", "ScheduleFileMetadata(side);",
                     "ScheduleFileDetails(side);", "UpdateCommandAvailability();"):
            self.assertIn(call, close)
        self.assertIn("list.visibleRoute==activeRoute&&list.visibleTab==0", native)
        self.assertIn("list.groupCollapse.matches(activeRoute,0,0)", native)
        self.assertIn("list.metadataTab==1&&list.tab==1", native)

    def test_search_context_survives_only_same_route_tab_renumber(self):
        controller = source("search_controller.cpp")
        header = source("search_controller.h")
        features = source("m19_features.cpp")
        window = source("MainWindow.xaml.cpp")
        self.assertIn("static bool rebaseAfterEarlierTabClosed(", header)
        impl = controller.split("bool SearchController::rebaseAfterEarlierTabClosed(", 1)[1].split(
            "SearchController::StartStatus SearchController::start(", 1)[0]
        for token in ("!stored.route", "stored.route!=live.route",
                      "stored.tab<=live.tab", "stored.tab=live.tab",
                      "sameContext(stored,live)", "stored.tab=previousTab"):
            self.assertIn(token, impl)
        self.assertIn("a.tab==b.tab", controller)  # Original strict contract remains.
        completed = features.split("void MainWindow::OnSearchCompleted(", 1)[1].split(
            "std::wstring MainWindow::SelectedSearchMatchPath()", 1)[0]
        self.assertLess(completed.index("rebaseAfterEarlierTabClosed("),
                        completed.index("mSearchController.accept("))
        close = window.split("void MainWindow::CloseFolderTab(", 1)[1].split(
            "void MainWindow::OnCloseTabClicked(", 1)[0]
        self.assertIn("!visible&&index<previousActive&&model.activePane==side", close)
        self.assertIn("mSearchResultValid", close)
        self.assertIn("rebaseAfterEarlierTabClosed(mSearchResultContext,live)", close)
        self.assertRegex(close,r"if\(activeSearch\)\s*\{\s*mSearchController\.invalidate\(\);\s*ResetInterruptedSearchPresentation\(")
        locate = features.split("void MainWindow::OnLocateSearchMatch(", 1)[1].split(
            "void MainWindow::OnSelectSearchRecent(", 1)[0]
        self.assertIn("reveal.tab=mSearchResultContext.tab;", locate)

    def test_keyboard_paste_uses_the_originating_file_list(self):
        transfer = source("m22_transfers.cpp")
        start = transfer.index("void MainWindow::HandleFileShortcut(")
        body = transfer[start:]
        paste = body.index("vk==Windows::System::VirtualKey::V")
        ordinary_activation = body.index("if(side!=ActiveWindowTab().model.activePane)ActivatePane(side);")
        self.assertLess(paste, ordinary_activation)
        self.assertIn("PasteFromFileListShortcut(side);", body)

    def test_name_and_recycle_shortcuts_require_the_originating_pane(self):
        handler = source("m22_transfers.cpp").split(
            "void MainWindow::HandleFileShortcut(",1)[1]
        general_activation = handler.index(
            "if(side!=ActiveWindowTab().model.activePane)ActivatePane(side);")
        for key, effect in (
            ("vk==Windows::System::VirtualKey::D)", "RunTransfer("),
            ("vk==Windows::System::VirtualKey::F2)", "BeginFileNameCommand("),
            ("vk==Windows::System::VirtualKey::Delete)", "RunTransfer("),
        ):
            with self.subTest(key=key):
                branch_start = handler.index(key)
                body = handler[branch_start:handler.index("\n }",branch_start)]
                self.assertLess(branch_start,general_activation)
                self.assertLess(body.index("ActivateFileListForShortcut(side)"),
                                body.index(effect))
                self.assertIn("args.Handled(true);",body)

    def test_keyboard_paste_destination_in_synthetic_file_lists(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        transfer = source("m22_transfers.cpp")
        start = transfer.index("bool MainWindow::ActivateFileListForShortcut(")
        end = transfer.index("void MainWindow::HandleFileShortcut(", start)
        fixture = Path(__file__).with_name("native_file_list_paste.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-paste-destination-") as directory:
            tmp = Path(directory)
            (tmp / "file-list-paste.inc").write_text(transfer[start:end], encoding="utf-8")
            exe = tmp / "probe.exe"
            build = subprocess.run([compiler, "-std=c++20", "-I", str(tmp), str(fixture),
                                    "-o", str(exe)], capture_output=True, text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 13)

    def test_clipboard_paste_retains_destination_across_the_read(self):
        transfer = source("m22_transfers.cpp").split(
            "void MainWindow::PasteFromWindowsClipboard(){",1)[1].split(
            "void MainWindow::OnWindowsCopy(",1)[0]
        initial = transfer.index("const auto target=captureTarget();")
        read = transfer.index("shellclipboard::read(data)")
        verify = transfer.index("const auto live=captureTarget();")
        submit = transfer.index("StartTransfer(std::move(request));")
        self.assertLess(initial,read)
        self.assertLess(read,verify)
        self.assertLess(verify,submit)
        self.assertIn("request.destination=target->visibleFolder;",transfer)
        self.assertNotIn("request.destination=pane.filesystemPaths[pane.active];",transfer)

    def test_clipboard_read_cannot_retarget_file_paste_in_host_fixture(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        transfer=source("m22_transfers.cpp")
        begin=transfer.index("void MainWindow::PasteFromWindowsClipboard(){")
        end=transfer.index(" // M2.3 accepted native core",begin)
        probe=r"""
#include <cassert>
#include <functional>
#include <optional>
#include <string>
#include <vector>
constexpr int ERROR_SUCCESS=0;
namespace fxfile::shellclipboard{
struct Payload{std::vector<std::wstring> paths;};
std::function<void()> onRead;
bool supported=true, empty=false;
int reads=0;
int read(Payload& data){
    ++reads;
    onRead();
    if(!supported)return 5;
    if(!empty)data.paths={L"C:/source/a"};
    return ERROR_SUCCESS;
}
}
struct Nav{ std::wstring parsingName=L"owned"; const Nav& snapshot()const{return *this;} };
struct Pane{
    std::size_t active=0;
    std::vector<Nav> tabs{{}};
    std::vector<unsigned> routeIds{42}, pending{0};
    std::vector<std::wstring> filesystemPaths{L"C:/owned"};
};
struct Model{int activePane=0;bool split=true;Pane panes[2];};
struct Window{unsigned identity=1;Model model;};
struct FileOperationController{
    struct Context{
        unsigned windowTabIdentity;
        int side;
        std::size_t tab;
        unsigned route;
        std::wstring visibleFolder, visibleShellFolder;
    };
    bool working=false,modal=false;
    bool busy()const{return working;}
    bool pendingConfirmationToken()const{return modal;}
};
struct MainWindow{
    bool mClosing=false;
    Window w;
    FileOperationController mFileOperations;
    std::wstring status=L"newer status", destination;
    const Window& ActiveWindowTab()const{return w;}
    MainWindow& StatusText(){return *this;}
    void Text(wchar_t const* text){status=text;}
    FileOperationController::Context FileOperationContext(int side)const{
        const auto& pane=w.model.panes[side];
        const auto tab=pane.active;
        return {w.identity,side,tab,pane.routeIds.at(tab),
                pane.filesystemPaths.at(tab),pane.tabs.at(tab).parsingName};
    }
    void PasteFromWindowsClipboard();
};
""" + transfer[begin:end] + r"""
 destination=target->visibleFolder;
}
int main(){
    using namespace fxfile::shellclipboard;
    auto check=[](auto change, bool submit, bool sameStatus, bool valid=true, bool noPaths=false){
        MainWindow w;
        supported=valid;empty=noPaths;
        onRead=[&]{change(w);};
        w.PasteFromWindowsClipboard();
        assert(w.destination==(submit?L"C:/owned":L""));
        assert((w.status==L"newer status")==sameStatus);
    };
    auto unchanged=[](auto&){};
    check(unchanged,true,true);
    check([](auto& w){w.w.model.activePane=1;},false,true);
    check([](auto& w){++w.w.identity;},false,true);
    check([](auto& w){++w.w.model.panes[0].routeIds[0];},false,true);
    check([](auto& w){w.w.model.panes[0].filesystemPaths[0]=L"C:/other";},false,true);
    check([](auto& w){w.w.model.panes[0].tabs[0].parsingName=L"other";},false,true);
    check([](auto& w){w.w.model.panes[0].pending[0]=13;},false,true);
    check([](auto& w){w.mClosing=true;},false,true);
    check([](auto& w){w.mFileOperations.modal=true;},false,true);
    check([](auto& w){++w.w.identity;},false,true,false);
    check(unchanged,false,false,false);
    check(unchanged,false,false,true,true);
    MainWindow closed;closed.mClosing=true;const auto pre=reads;
    closed.PasteFromWindowsClipboard();assert(reads==pre);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-paste-read-guard-") as directory:
            temp=Path(directory)
            fixture,exe=temp/"probe.cpp",temp/"probe.exe"
            fixture.write_text(probe,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                  str(fixture),"-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=temp,text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_paste_visible_and_existing_route_preserved(self):
        toolbar = source("FileToolbar.xaml")
        self.assertIn('DefaultLabelPosition="Right"', toolbar)
        self.assertIn('x:Name="WindowsPasteButton" Style="{StaticResource ExplorerPasteCommandButtonStyle}"', toolbar)
        self.assertIn('ToolTipService.ToolTip="붙여넣기 (Ctrl+V)"', toolbar)
        self.assertEqual(toolbar.count('LabelPosition="Collapsed"'), 8)
        self.assertIn('Click="OnWindowsPaste"', toolbar)
        self.assertIn("void FileToolbar::OnWindowsPaste(", source("FileToolbar.xaml.cpp"))
        self.assertIn("ui->PasteFromWindowsClipboard();", source("MainWindow.xaml.cpp"))


if __name__ == "__main__":
    unittest.main()
