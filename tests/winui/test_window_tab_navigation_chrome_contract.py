"""Completion must update committed history chrome after pending resolves."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

def compact(s):
    return re.sub(r"\s+", " ", s)

def double_tap_handlers(source):
    start=source.find("    void MainWindow::OpenDoubleTappedFile(")
    if start<0:
        start=source.index("    void MainWindow::OnLeftFileDoubleTapped(")
    return source[start:source.index("    void MainWindow::OnLeftPaneTapped(",start)]


class WindowTabChromeContract(unittest.TestCase):
    def test_middle_click_opens_only_the_current_rendered_folder_row(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/m23_drag.cpp").read_text(encoding="utf-8-sig")
        start=source.index(" if(point.Properties().IsMiddleButtonPressed()){")
        end=source.index(" if(!point.Properties().IsLeftButtonPressed())",start)
        fixture=Path(__file__).with_name("native_middle_click_folder.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-middle-click-folder-") as tmp:
            folder=Path(tmp)
            (folder/"middle-click-folder.inc").write_text(source[start:end],encoding="utf-8")
            exe=folder/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(folder),str(fixture),
                                   "-o",str(exe)],capture_output=True,text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),12,result.stdout)

    def test_double_tap_requires_the_clicked_live_selected_row(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        app=Path(__file__).resolve().parents[2]/"app/winui/MainWindow.xaml.cpp"
        fixture=Path(__file__).with_name("native_file_double_tap.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-file-double-tap-") as tmp:
            root=Path(tmp)
            (root/"file-double-tap.inc").write_text(
                double_tap_handlers(app.read_text(encoding="utf-8-sig")),encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),13,result.stdout)

    def test_new_folder_tab_reports_only_accepted_navigation_as_loading(self):
        import shutil
        import subprocess
        import tempfile
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT/"app"/"winui"/"MainWindow.xaml.cpp").read_text(encoding="utf-8")
        command = source.split("void MainWindow::OnNewTabClicked(", 1)[1].split(
            "bool MainWindow::CanDetachFolder()", 1)[0]
        code = r"""
#include <cstdint>
#include <cstddef>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using std::size_t;
using hstring=std::wstring;
struct IInspectable{};struct RoutedEventArgs{};
namespace fxfile::shellnav {
 enum class NavigationAction { Open };
 struct Location{bool available;bool valid()const{return available;}};
}
namespace fxfile::explorerui {enum class Command {AddTab};}
struct MainWindow {
 struct Snapshot{bool folder=true;};
 struct Tab{Snapshot value;auto const& snapshot()const{return value;}};
 struct Pane{std::vector<Tab> tabs{1};size_t active=0;};
 struct Window{struct Model{int activePane=0;Pane panes[2];} model;} window;
 auto& ActiveWindowTab(){return window;}
 struct Workspace{bool accept=true;struct Result{bool accepted;};
  Result dispatch(fxfile::explorerui::Command,int){return {accept};}} mWorkspace;
 struct{void invalidateRenameOwnerOnNavigation(){}} mFileOperations;
 struct {void invalidateOpen(){}} mFileFavorites;
 std::uint64_t mNavigationLoadingRequest=900;
 struct Label{hstring text=L"initial";auto Text()const{return text;}
  void Text(hstring value){text=std::move(value);}} status;
 auto& StatusText(){return status;}
 bool acceptsNavigation=true;
 int refreshes=0,queued=0;
 void QueuePidl(int,fxfile::shellnav::Location,fxfile::shellnav::NavigationAction){
  ++queued;mNavigationLoadingRequest=acceptsNavigation?1:0;
  status.Text(acceptsNavigation?L"accepted":L"rejected");
 }
 void Refresh(hstring const& value){++refreshes;status.Text(value);}
 void OnNewTabClicked(IInspectable const&,RoutedEventArgs const&);
};
void MainWindow::OnNewTabClicked(""" + command + r"""
int main(){
 int errors=0;
 auto check=[&](bool ok,const char* n){if(!ok){++errors;std::cerr<<n<<'\n';}};
 MainWindow normal;normal.OnNewTabClicked({},{});
 check(normal.queued==1&&normal.refreshes==1&&normal.status.text==L"새 탭의 폴더를 불러오는 중입니다.","accepted shows new tab loading");
 MainWindow refused;refused.acceptsNavigation=false;refused.OnNewTabClicked({},{});
 check(refused.queued==1&&refused.refreshes==1&&refused.status.text==L"rejected","rejected navigation must keep failure status");
 MainWindow denied;denied.mWorkspace.accept=false;denied.OnNewTabClicked({},{});
 check(!denied.queued&&!denied.refreshes&&denied.status.text==L"initial","rejected tab add must not navigate");
 MainWindow invalid;invalid.window.model.panes[0].tabs[0].value.folder=false;invalid.OnNewTabClicked({},{});
 check(!invalid.queued&&!invalid.refreshes&&invalid.status.text!=L"initial","invalid location must not navigate");
 MainWindow limit;limit.window.model.panes[0].tabs.resize(32);limit.OnNewTabClicked({},{});
 check(!limit.queued&&!limit.refreshes&&limit.status.text!=L"initial","tab limit remains");
 return errors!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-new-tab-status-") as directory:
            root = Path(directory)
            unit, exe = root / "new_tab.cpp", root / "new_tab.exe"
            unit.write_text(code, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                    str(unit), "-o", str(exe)], text=True, capture_output=True, timeout=40)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_g06_window_tabs_and_folder_tabs_have_distinct_accessible_names(self):
        xaml=(ROOT/"app"/"winui"/"MainWindow.xaml").read_text(encoding="utf-8-sig")
        header_xaml=(ROOT/"app"/"winui"/"ShellHeader.xaml").read_text(encoding="utf-8-sig")
        header_cpp=(ROOT/"app"/"winui"/"ShellHeader.xaml.cpp").read_text(encoding="utf-8-sig")
        self.assertIn('AutomationProperties.Name="현재 활성 패널에 새 폴더 탭 만들기"',xaml)
        self.assertIn('AutomationProperties.Name="현재 활성 패널의 폴더 탭 닫기"',xaml)
        self.assertIn('AutomationProperties.Name="왼쪽 폴더 탭"',xaml)
        self.assertIn('AutomationProperties.Name="오른쪽 폴더 탭"',xaml)
        self.assertIn('AutomationProperties.Name="창 작업 공간 탭"',header_xaml)
        self.assertIn('L"작업 공간 창 탭 "+hstring(entries[i].label)',header_cpp)
        main_cpp=(ROOT/"app"/"winui"/"MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        pane_tabs=main_cpp.split("void MainWindow::RefreshTabs(int side)",1)[1].split(
            "void MainWindow::ClearFileDetails(int side)",1)[0]
        self.assertIn('side==0?L"왼쪽 폴더 탭 ":L"오른쪽 폴더 탭 "',pane_tabs)
        self.assertIn("AutomationProperties::SetName(",pane_tabs)
        self.assertIn("view.TabItems().Append(item)",pane_tabs)
        active=main_cpp.split("void MainWindow::UpdateActivePaneChrome()",1)[1].split(
            "void MainWindow::UpdateSelectionChrome()",1)[0]
        for name in (
            "왼쪽 패널에 새 폴더 탭 만들기",
            "오른쪽 패널에 새 폴더 탭 만들기",
            "왼쪽 패널의 현재 폴더 탭 닫기",
            "오른쪽 패널의 현재 폴더 탭 닫기",
        ):
            self.assertIn(name,active)
        self.assertIn("NewTabButton()",active)
        self.assertIn("CloseTabButton()",active)

    def test_native_owned_shell_pointer_viewport_contract(self):
        gui=(ROOT/"tests/winui/test_shell_gui.py").read_text(encoding="utf-8")
        block=gui.split("# A real ListView double click",1)[1].split(
            "def tabnum(side):",1)[0]
        for guard in (
            "def native_nested_selected():",
            "current[0].select()",
            "len(live)==1 and live[0].is_selected()",
            "len(navitems)==1 and navitems[0].is_selected()",
            'element("LeftFiles").rectangle()',
            "max(rowrect.left,viewrect.left)",
            "max(rowrect.top,viewrect.top)",
            "assert x2-x1>=40 and y2-y1>=12",
            'mouse.double_click(button="left",coords=',
            '"absolute native PIDL row double click failed"',
            'safe_click(element("BackButton"))',
        ):
            self.assertIn(guard,block)
        self.assertNotIn("navitems[0].double_click_input()",block)
        a=block.index("assert len(navitems)==1 and navitems[0].is_selected()")
        b=block.index("assert x2-x1>=40 and y2-y1>=12")
        c=block.index('mouse.double_click(button="left",coords=')
        d=block.index('"absolute native PIDL row double click failed"')
        self.assertLess(a,b)
        self.assertLess(b,c)
        self.assertLess(c,d)

    def test_v7_selected_folder_enter_keeps_real_navigation_gate(self):
        gui=(ROOT/"tests/winui/test_v7_window_tabs_gui.py").read_text(
            encoding="utf-8")
        setup=gui.split("def nested_rows():",1)[1].split(
            "# Explorer Ctrl+T",1)[0]
        for token in (
            "if len(current)!=1:return False",
            "current[0].select()",
            "return len(selected)==1 and selected[0].is_selected()",
            'element("LeftFiles").set_focus()',
            "assert len(selected)==1 and selected[0].is_selected()",
            'send_keys("{ENTER}")',
            '"v7 tab A did not commit navigation to empty Nested folder"',
        ):
            self.assertIn(token,setup)
        self.assertNotIn("double_click_input()",setup)
        selected=setup.index("assert len(selected)==1 and selected[0].is_selected()")
        self.assertLess(selected,setup.index('send_keys("{ENTER}")'))
        self.assertLess(setup.index('send_keys("{ENTER}")'),
                        setup.index("element(\"BackButton\").is_enabled()"))
        # Both real GUI gestures enter the same folder-opening command.
        cpp=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(
            encoding="utf-8-sig")
        mouse=cpp.split("void MainWindow::OnLeftFileDoubleTapped(",1)[1].split(
            "void MainWindow::OnRightFileDoubleTapped(",1)[0]
        keyboard=cpp.split("void MainWindow::OnLeftFileKeyDown(",1)[1].split(
            "void MainWindow::OnRightFileKeyDown(",1)[0]
        self.assertIn("OpenDoubleTappedFile(0,sender,args);",mouse)
        gate=cpp.split("void MainWindow::OpenDoubleTappedFile(",1)[1].split(
            "void MainWindow::OnLeftFileDoubleTapped(",1)[0]
        self.assertLess(gate.index("view.Items().IndexOf(row,index)"),
                        gate.index("OpenSelectedFolder(side);"))
        self.assertIn("OpenSelectedFolder(0);",keyboard)

    def test_v7_address_draft_keeps_focus_through_enter(self):
        gui=(ROOT/"tests/winui/test_v7_window_tabs_gui.py").read_text(
            encoding="utf-8")
        visit=gui.split("def visit(side,path,child):",1)[1].split(
            "# Capture validates",1)[0]
        self.assertIn('box=element("AddressBox")',visit)
        self.assertIn("focus()\n            box.set_edit_text(str(path))",visit)
        draft=visit.index("box.set_edit_text(str(path))")
        commit=visit.index('box.type_keys("{ENTER}",set_foreground=True)')
        self.assertLess(draft,commit)
        self.assertNotIn("focus()",visit[draft:commit])
        self.assertIn("box.get_value().casefold()==str(path).casefold()",visit)
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(
            encoding="utf-8-sig")
        lost=source.split("void MainWindow::OnAddressLostFocus(",1)[1].split(
            "void MainWindow::OnAddressDisplayClicked(",1)[0]
        self.assertIn("AddressBox().Text(hstring(FriendlyAddress(address)))",lost)

    def test_v7_private_session_seeds_inactive_window_panes_before_save(self):
        gui=(ROOT/"tests/winui/test_v7_window_tabs_gui.py").read_text(
            encoding="utf-8")
        section=gui.split('if os.environ.get("FLY_V7_WINDOW_TABS_SESSION")=="YES":',1)[1]
        a=section.index("click_tab(0)")
        a_right=section.index('visit(1,Path(owned)/"Right","Secondary")')
        b=section.index("click_tab(1)")
        b_left=section.index('visit(0,Path(owned)/"Right","Secondary")')
        b_right=section.index('visit(1,Path(owned)/"Left","Nested")')
        save=section.index('safe_click(element("SaveSessionButton"))')
        self.assertLess(a,a_right)
        self.assertLess(a_right,b)
        self.assertLess(b,b_left)
        self.assertLess(b_left,b_right)
        self.assertLess(b_right,save)
        self.assertIn('"session tab A left route changed during right seeding"',section)
        self.assertIn('"session tab B route changed during A local seeding"',section)
        self.assertIn('profile.is_file() and profile.stat().st_size>=96',section)
        # Never replace the product's fail-closed local-folder validation.
        session=(ROOT/"src/base/ui_session.cpp").read_text(encoding="utf-8")
        self.assertIn('!validPane(tab.panes[0])||!validPane(tab.panes[1])',session)

    def test_pane_tab_refresh_preserves_existing_focusable_items(self):
        source=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        refresh=source.split("void MainWindow::RefreshTabs(int side)",1)[1].split(
            "void MainWindow::ClearFileDetails(int side)",1)[0]
        self.assertNotIn(".Clear()",refresh)
        self.assertIn("while(view.TabItems().Size()>count)",refresh)
        self.assertIn("while(view.TabItems().Size()<count)",refresh)
        self.assertIn("view.TabItems().GetAt(i).as<TabViewItem>()",refresh)
        self.assertIn("if(view.SelectedIndex()!=selected)",refresh)
        self.assertIn("mPopulatingTabs=true",refresh)
        self.assertIn("mPopulatingTabs=false",refresh)

    def test_navigation_chrome_recomputes_from_active_history(self):
        source=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        header=(ROOT/"app/winui/MainWindow.xaml.h").read_text(encoding="utf-8")
        self.assertIn("void UpdateNavigationChrome();",header)
        helper=source.split("void MainWindow::UpdateNavigationChrome()",1)[1].split(
            "void MainWindow::Refresh(",1)[0]
        self.assertIn("pane.pending[pane.active]!=0",helper)
        self.assertIn("nav.canBack()&&!pending",helper)
        self.assertIn("nav.canForward()&&!pending",helper)
        self.assertIn("nav.snapshot().folder.valid()",helper)

    def test_pending_navigation_disables_up_and_blocks_history_shortcuts(self):
        code=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        chrome=code.split("void MainWindow::UpdateNavigationChrome()",1)[1].split(
            "void MainWindow::Refresh(",1)[0]
        self.assertIn("UpButton().IsEnabled(!pending&&",chrome)
        active=code.split("void MainWindow::ActivatePane(",1)[1].split(
            "void MainWindow::UpdateActivePaneChrome()",1)[0]
        self.assertIn("const bool navigationPending=",active)
        self.assertIn("UpButton().IsEnabled(!navigationPending&&",active)
        for start,end in (
            ("OnBackClicked","OnForwardClicked"),
            ("OnForwardClicked","OnUpClicked"),
            ("OnUpClicked","HideAddressSuggestions"),
        ):
            body=code.split("void MainWindow::"+start+"(",1)[1].split(
                "void MainWindow::"+end+"(",1)[0]
            self.assertIn("pane.active>=pane.pending.size()||pane.pending[pane.active]",body)
            self.assertLess(body.index("pane.pending[pane.active]"),body.index("QueuePidl("))
            self.assertIn("return;",body)

    def test_resolved_no_change_and_errors_recompute_chrome(self):
        source=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        complete=source.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        for current,next_kind in (
            ("NoChange","Failed"),
            ("Failed","Rejected"),
            ("Rejected","Extended"),
        ):
            block=complete.split("if(completed.kind==Kind::"+current+")",1)[1].split(
                "if(completed.kind==Kind::"+next_kind+")",1)[0]
            self.assertIn("UpdateNavigationChrome()",block,current)
        refresh=source.split("void MainWindow::Refresh(",1)[1].split(
            "bool MainWindow::OpenFolder(",1)[0]
        self.assertIn("UpdateNavigationChrome()",refresh)

    def test_f06_middle_click_targets_clicked_filesystem_folder(self):
        drag=compact((ROOT/"app/winui/m23_drag.cpp").read_text(encoding="utf-8"))
        main=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        head=(ROOT/"app/winui/MainWindow.xaml.h").read_text(encoding="utf-8")
        declaration=head.split("void OpenFolderInNewPaneTab(",1)[1].split(");",1)[0]
        self.assertIn("int side,std::wstring path,",declaration)
        self.assertIn("Button const& breadcrumbOwner={nullptr}",declaration)
        self.assertIn("IsMiddleButtonPressed()",drag)
        self.assertIn("pane.pending[pane.active]",drag)
        self.assertIn("pane.tabs[pane.active].indexedItem(",drag)
        self.assertIn("indexed->isFolder()&&indexed->isFileSystem()",drag)
        self.assertIn("const auto path=indexed->parsingName;",drag)
        self.assertIn("OpenFolderInNewPaneTab(side,path);",drag)
        self.assertIn("args.Handled(true);",drag)
        open_tab=main.split("void MainWindow::OpenFolderInNewPaneTab(",1)[1].split(
            "void MainWindow::OnNewTabClicked(",1)[0]
        for fragment in ("model.split","kMaxTabsPerPane","Command::AddTab,side",
                         "mWorkspaceRestore.reset(side);","QueuePath(side,std::move(path));",
                         "DispatcherQueue().TryEnqueue(", "originWindow",
                         "active.routeIds[active.active]!=originRoute"):
            self.assertIn(fragment,open_tab)

    def test_f06_breadcrumb_middle_click_uses_tagged_segment(self):
        main=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        snippet=main.split("void MainWindow::UpdateBreadcrumb(",1)[1].split(
            "void MainWindow::OnBreadcrumbSegmentClicked(",1)[0]
        self.assertIn("button.AddHandler(UIElement::PointerPressedEvent()",snippet)
        self.assertIn("IsMiddleButtonPressed()",snippet)
        self.assertIn("unbox_value<hstring>(target.Tag())",snippet)
        self.assertIn("OpenFolderInNewPaneTab(",snippet)
        self.assertIn("args.Handled(true);",snippet)

    def test_friendly_virtual_alias_never_rewrites_real_paths(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        friendly_start=source.index("    std::wstring FriendlyAddress(")
        friendly_end=source.index("    std::wstring CompactAddress(",friendly_start)
        resolve_start=source.index("    std::wstring ResolveFriendlyAddress(")
        resolve_end=source.index("    bool SupportsSortableMetadataDrive(",resolve_start)
        fixture=Path(__file__).with_name("native_friendly_address.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-friendly-address-") as tmp:
            folder=Path(tmp)
            (folder/"friendly-address.inc").write_text(
                source[friendly_start:friendly_end]+source[resolve_start:resolve_end],
                encoding="utf-8")
            exe=folder/"probe"
            build=subprocess.run([compiler,"-std=c++20","-I",str(folder),
                                  str(fixture),"-o",str(exe)],capture_output=True,
                                 text=True,timeout=30)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),9)

    def test_f06_quoted_absolute_and_unc_address_preserve_inner_path(self):
        main=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        portion=main.split("std::wstring ResolveFriendlyAddress(",1)[1].split(
            "bool SupportsSortableMetadataDrive(",1)[0]
        self.assertIn('find_first_not_of(L" \\t\\r\\n")',portion)
        self.assertIn('value[first]==L\'"\' && value[last]==L\'"\'',portion)
        self.assertIn("value.substr(first+1,last-first-1)",portion)
        self.assertNotIn("replace(",portion)
        address=main.split("void MainWindow::OnAddressKeyDown(",1)[1].split(
            "void MainWindow::OnAddressGotFocus(",1)[0]
        self.assertIn("const auto requested=ResolveFriendlyAddress(",address)
        self.assertIn("OpenFolder(requested);",address)

    def test_f06_address_suggestions_are_bounded_and_in_memory(self):
        xaml=(ROOT/"app/winui/MainWindow.xaml").read_text(encoding="utf-8")
        impl=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        header=(ROOT/"app/winui/MainWindow.xaml.h").read_text(encoding="utf-8")
        self.assertIn('<TextBox x:Name="AddressBox"',xaml)
        self.assertIn('TextChanged="OnAddressTextChanged"',xaml)
        self.assertIn('x:Name="AddressSuggestionPanel"',xaml)
        self.assertIn("void UpdateAddressSuggestions();",header)
        scope=impl.split("void MainWindow::UpdateAddressSuggestions()",1)[1].split(
            "void MainWindow::OnAddressTextChanged(",1)[0]
        collect=impl.split("MainWindow::CollectAddressSuggestions(",1)[1].split(
            "void MainWindow::UpdateAddressSuggestions()",1)[0]
        for phrase in ("choiceLimit=exactTarget?1:8", "choices.reserve(choiceLimit)",
                       "choices.size()>=choiceLimit", "inspected<2048",
                       "CompareStringOrdinal(", "pane.tabs", "nameIndex()",
                       "static_cast<size_t>(2048)", "isFolder()&&known[i].isFileSystem()"):
            self.assertIn(phrase,collect)
        for phrase in ("CollectAddressSuggestions(draft)", "AddressSuggestionRows()",
                       "panel.Visibility(Visibility::Visible)"):
            self.assertIn(phrase,scope)
        for forbidden in ("directory_iterator","GetFileAttributes",
                          "FindFirstFile","submitParsing(","CoCreateInstance("):
            self.assertNotIn(forbidden,collect+scope)
        self.assertIn("void MainWindow::OnAddressSuggestionClicked(",impl)
        self.assertIn("OpenFolder(path);",impl)
        self.assertIn("AddressSuggestionPanel().Visibility(Visibility::Collapsed)",impl)
        self.assertNotIn("AddressSuggestionPopup",impl)
        self.assertNotIn("<Popup ",xaml)

    def test_f06_address_chrome_tracks_committed_not_pending_request(self):
        src=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        keydown=src.split("void MainWindow::OnAddressKeyDown(",1)[1].split(
            "void MainWindow::OnAddressGotFocus(",1)[0]
        self.assertIn("const auto requested=ResolveFriendlyAddress(",keydown)
        self.assertIn("OpenFolder(requested);",keydown)
        self.assertIn("const auto committed=Current().snapshot().parsingName;",keydown)
        self.assertIn("AddressBox().Text(hstring(FriendlyAddress(committed)))",keydown)
        self.assertIn("UpdateBreadcrumb(committed)",keydown)
        failed=src.split("if(completed.kind==Kind::Failed)",1)[1].split(
            "if(completed.kind==Kind::Rejected)",1)[0]
        self.assertNotIn("AddressBox().Text(",failed)
        self.assertIn("UpdateNavigationChrome()",failed)

    def test_px12_suggestion_submit_preserves_committed_chrome_until_navigation_wins(self):
        src=compact((ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8"))
        choose=src.split("void MainWindow::OnAddressSuggestionClicked(",1)[1].split(
            "void MainWindow::OnAddressKeyDown(",1)[0]
        enter=src.split("void MainWindow::OnAddressKeyDown(",1)[1].split(
            "void MainWindow::OnAddressGotFocus(",1)[0]
        for token in (
            "button.Tag()", "unbox_value<hstring>(button.Tag())",
            "HideAddressSuggestions()", "OpenFolder(path);",
            "const auto committed=Current().snapshot().parsingName;",
            "AddressBox().Text(hstring(FriendlyAddress(committed)));",
            "UpdateBreadcrumb(committed);",
            "AddressBox().Opacity(0.0);",
            "AddressDisplayButton().Visibility(Visibility::Visible);",
        ):
            self.assertIn(token,choose)
        self.assertLess(choose.index("OpenFolder(path);"),
                        choose.index("const auto committed="))
        self.assertLess(choose.index("AddressBox().Opacity(0.0);"),
                        choose.index("AddressBox().Text(hstring(FriendlyAddress(committed)));"))
        for token in ("const auto committed=Current().snapshot().parsingName;",
                      "AddressBox().Text(hstring(FriendlyAddress(committed)));",
                      "UpdateBreadcrumb(committed);"):
            self.assertIn(token,enter)
        failed=src.split("if(completed.kind==Kind::Failed)",1)[1].split(
            "if(completed.kind==Kind::Rejected)",1)[0]
        self.assertNotIn("AddressBox().Text(",failed)
        # No synchronous Shell/file-system inspection belongs in this handler.
        for forbidden in ("GetFileAttributes", "FindFirstFile",
                          "directory_iterator", "submitParsing(", "CoCreateInstance("):
            self.assertNotIn(forbidden,choose)

    def test_f06_quoted_loopback_unc_failure_is_owned_and_nonmutating(self):
        src=(ROOT/"tests/winui/test_shell_gui.py").read_text(encoding="utf-8")
        for fragment in ("FLY_F06_QUOTED_LOOPBACK_UNC",
                         "flyexplorer-f06-owned-no-share",
                         "F06_QUOTED_LOOPBACK_UNC_FAIL_CLOSED_WITH_PRIOR_PANE=PASS",
                         "REAL_WINUI_LOOPBACK_UNC_REJECTED_WITH_PRIOR_FOLDER_PRESERVED",
                         "assert_legacy_profile_unchanged"):
            self.assertIn(fragment,src)
        self.assertNotIn("net share ",src)

    def test_failed_window_tab_probe_separates_route_and_chrome(self):
        harness=(ROOT/"tests/winui/test_v7_window_tabs_gui.py").read_text(encoding="utf-8")
        for token in ("V7_CLEANUP_ROUTE_NESTED","V7_CLEANUP_BACK_EXISTS",
                      "V7_CLEANUP_BACK_ENABLED","V7_CLEANUP_WINDOW_TABS",
                      "V7_CLEANUP_STATUS_PENDING"):
            self.assertIn(token,harness)

if __name__=="__main__":
    unittest.main()
