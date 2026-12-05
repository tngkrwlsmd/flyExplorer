"""F05 feature bridge contract: headings must never be native Shell rows."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
XAML=(ROOT/"app/winui/FileToolbar.xaml").read_text(encoding="utf-8")
TOOL_HEADER=(ROOT/"app/winui/FileToolbar.xaml.h").read_text(encoding="utf-8")
TOOL_CPP=(ROOT/"app/winui/FileToolbar.xaml.cpp").read_text(encoding="utf-8")
WINDOW_HEADER=(ROOT/"app/winui/MainWindow.xaml.h").read_text(encoding="utf-8")
WINDOW_CPP=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
STATE=(ROOT/"app/winui/file_list_state.h").read_text(encoding="utf-8")
TRANSFERS=(ROOT/"app/winui/m22_transfers.cpp").read_text(encoding="utf-8")


def group_count_bridge(window):
    fill=window.split("void MainWindow::FillFiles(int side)",1)[1]
    footer=window.split("void MainWindow::UpdateFooterSummary()",1)[1].split(
        "void MainWindow::QueueSelectionPresentationUpdate()",1)[0]
    more=window.split("void MainWindow::OnLoadMoreFiles(",1)[1].split(
        "void MainWindow::OnLoadPreviousFiles(",1)[0]
    return "\n".join((
        re.search(r"        state\.(?:filteredCount|matchedFilterCount)=.*?;\n(?:(?:        state\.displayableCount=).*?;)?",fill).group(0),
        re.search(r"count=state\.(?:filteredCount|matchedFilterCount);",footer).group(0),
        re.search(r"const auto available=state\.\w+;",more).group(0)))


class F05WinUIGroupIntegrationContract(unittest.TestCase):

    def test_matching_group_disclosure_recovers_keyboard_focus(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        fill=WINDOW_CPP.split("void MainWindow::FillFiles(int side)",1)[1]
        capture=fill[fill.index("        std::wstring focusedPath;"):
                     fill.index("        const bool revealAfterRefresh=")]
        render=fill[fill.index("                const auto title=entry.title;"):
                    fill.index("                disclosure.Content",fill.index("                const auto title=entry.title;"))]
        restore=fill[fill.index("        // Restore keyboard focus"):
                     fill.index("        // The on-screen ListView")]
        test=r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>
using hstring=std::wstring;
namespace winrt{
 template<class T> T unbox_value(std::uint64_t tag){return static_cast<T>(tag);}
 template<class T> T unbox_value(hstring const& tag){return T(tag);}
}
hstring box_value(hstring const& tag){return tag;}
enum class FocusState {Unfocused,Keyboard,Pointer,Programmatic};
// This fixture exercises group-title focus, not address edits. The
// separate folder-refresh presentation contract exercises open drafts.
enum class Visibility {Visible,Collapsed};
struct AddressEditor {double Opacity() const {return 0.0;}};
struct AddressDisplay {auto Visibility() const -> ::Visibility {return ::Visibility::Visible;}};
AddressEditor AddressBox(){return {};}
AddressDisplay AddressDisplayButton(){return {};}

struct Box {
 hstring data;
 explicit operator bool()const{return !data.empty();}
 operator hstring()const{return data;}
};
struct Button {
 std::shared_ptr<::FocusState> focus=std::make_shared<::FocusState>();
 hstring tag;
 Button()=default;
 Button(std::nullptr_t):focus(){}
 explicit operator bool()const{return bool(focus);}
 auto FocusState()const -> ::FocusState{return *focus;}
 void Focus(::FocusState s){*focus=s;}
 auto Tag()const{return Box{tag};}
 void Tag(hstring const& value){tag=value;}
};
struct ListViewItem{
 Button button{nullptr};
 std::uint64_t info{};
 template<class T> T try_as()const{return *this;}
 explicit operator bool()const{return true;}
 std::uint64_t Tag()const{return info;}
 auto FocusState()const -> ::FocusState{return FocusState::Unfocused;}
 struct Value{Button button; template<class T> T try_as()const{return button;}};
 Value Content()const{return {button};}
};
struct View {
 std::vector<ListViewItem> rows;
 auto const& Items()const{return rows;}
 void ScrollIntoView(Button const&){}
};
struct Fixture {
 struct {int activePane=0;} model;
 struct {int groupMode=0;std::vector<std::uint64_t> renderedLogical;
         std::vector<std::wstring> renderedPaths;} state;
 Fixture& ActiveWindowTab(){return *this;}
 bool run(bool sameRenderedFolder,int side,int mode,FocusState oldState,bool sameGroup){
  state.groupMode=mode;
  View view;
  Button old;
  old.Tag(L"0|Text");
  old.Focus(oldState);
  view.rows.push_back({old,0});
CAPTURE
  Button focusRow{nullptr}, focusDisclosure{nullptr};
  const bool revealAfterRefresh=false;
  struct {hstring title;} entry{sameGroup?L"Text":L"Other"};
RENDER
RESTORE
  return disclosure.FocusState()==FocusState::Keyboard;
 }
};
int main(){
 Fixture test;
 assert(test.run(true,0,0,FocusState::Keyboard,true));
 assert(!test.run(false,0,0,FocusState::Keyboard,true));
 assert(!test.run(true,1,0,FocusState::Keyboard,true));
 assert(!test.run(true,0,0,FocusState::Pointer,true));
 assert(!test.run(true,0,0,FocusState::Keyboard,false));
 assert(!test.run(true,0,1,FocusState::Keyboard,true));
}
""".replace("CAPTURE",capture).replace("RENDER",render).replace("RESTORE",restore)
        with tempfile.TemporaryDirectory(prefix="fly-group-focus-") as tmp:
            root=Path(tmp)
            source=root/"probe.cpp"
            source.write_text(test,encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20",str(source),"-o",str(exe)],
                                   text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_collapsing_filtered_groups_does_not_change_the_match_count(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        fixture=Path(__file__).with_name("native_f05_filtered_group_count.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-group-count-") as tmp:
            root=Path(tmp)
            (root/"group-count-bridge.inc").write_text(group_count_bridge(WINDOW_CPP),
                                                        encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),6,result.stdout)

    def test_background_group_failure_preserves_active_pane_notice(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        fill=WINDOW_CPP.split("void MainWindow::FillFiles(int side)",1)[1]
        prefix=fill.split("        state.matchedFilterCount=order.size();",1)[0]
        branch=prefix.rsplit("            if(!grouped){",1)[1]
        branch=branch.rsplit("        }",1)[0]
        fixture=Path(__file__).with_name("native_f05_group_notice.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-group-notice-") as tmp:
            root=Path(tmp)
            (root/"group-notice.inc").write_text("if(!grouped){"+branch,
                                                 encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),8,result.stdout)

    def test_load_more_uses_rendered_index_without_shell_reenumeration(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start=WINDOW_CPP.index("    void MainWindow::OnLoadMoreFiles(")
        end=WINDOW_CPP.index("    double MainWindow::DetailPaneWidth(",start)
        fixture=Path(__file__).with_name("native_f05_load_more.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-group-load-more-") as tmp:
            root=Path(tmp)
            (root/"load-more.inc").write_text(WINDOW_CPP[start:end],encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),13,result.stdout)

    def test_group_control_is_opt_in_and_routes_through_active_pane(self):
        root=ET.fromstring(XAML)
        x="{http://schemas.microsoft.com/winfx/2006/xaml}Name"
        control=next(e for e in root.iter() if e.get(x)=="ViewGroupByTypeItem")
        self.assertEqual(control.tag.rsplit("}",1)[-1],"ToggleMenuFlyoutItem")
        self.assertEqual(control.get("Click"),"OnViewGroupByType")
        for token in ("void SetGroup(", "void SetGroupState(",
                      "OnViewGroupByType(", "std::function<void(int)> group_"):
            self.assertIn(token,TOOL_HEADER)
        for token in ("FileToolbar::OnViewGroupByType(", "if(group_)group_(1);",
                      "FileToolbar::SetGroupState("):
            self.assertIn(token,TOOL_CPP)
        self.assertIn("void ToggleGroupByType();",WINDOW_HEADER)
        self.assertIn("ui->ToggleGroupMode(mode);",WINDOW_CPP)
        self.assertIn("state.groupByType=state.groupTabCache.enabled();",WINDOW_CPP)
        self.assertIn("state.viewMode!=FileViewMode::Details",WINDOW_CPP)

    def test_background_menu_reuses_group_modes_and_route_guard(self):
        background=TRANSFERS.split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[1].split(
            "void MainWindow::OnFileRightTapped(",1)[0]
        for token in ('group.Text(L"분류 방법")',
                      'groupChoice(L"유형",1)', 'groupChoice(L"이름",2)',
                      'groupChoice(L"크기",3)', 'groupChoice(L"수정 월",4)',
                      "item.IsChecked(grouping&&groupMode==choiceIndex-1)",
                      "ui.ToggleGroupMode(choiceIndex)"):
            self.assertIn(token,background)
        self.assertIn("item.Click(guarded(",background)
        self.assertNotIn("groupTabCache.choose(",background)

    def test_same_folder_refresh_preserves_group_intent_before_cache_invalidation(self):
        result=WINDOW_CPP.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        rebuild=result.split("files.groupTabCache.pauseForRefresh()",1)[0].rsplit(
            "if(completed.active){",1)[1]
        for token in ("files.visibleTab==pane.active",
                      "files.visibleRoute==pane.routeIds[pane.active]",
                      "completed.action==Action::Refresh",
                      "folder==files.renderedFolder"):
            self.assertIn(token,rebuild)
        after=result.split("files.groupTabCache.pauseForRefresh()",1)[1]
        self.assertLess(after.index("files.groupTabCache.disable()"),
                        after.index("ClearFileDetails(completed.side);"))

    def test_old_disclosure_cannot_toggle_a_rebuilt_or_replaced_view(self):
        fill=WINDOW_CPP.split("void MainWindow::FillFiles(int side)",1)[1]
        self.assertIn("groupRenderGeneration=++state.groupRenderGeneration;",fill)
        click=fill.split("disclosure.Click(",1)[1].split("heading.Content(disclosure)",1)[0]
        for guard in ("active.identity!=windowIdentity",
                      "side==1&&!active.model.split",
                      "pane.routeIds[tab]!=route",
                      "files.groupRenderGeneration!=groupRenderGeneration"):
            self.assertLess(click.index(guard),click.index("files.groupTabCache.toggle(title)"))

    def test_route_and_complete_model_gate_before_grouping(self):
        for token in ("bool groupByType=false;", "CollapseState groupCollapse{}"):
            self.assertIn(token,STATE)
        for token in ("!snapshot.truncated", "metadataReady",
                      "!state.fullModelLimitReached",
                      "snapshot.baseOffset==0", "snapshot.nextOffset==items.size()",
                      "kMaximumIndexedItems", "projectByType(",
                      "filegroup::present(", "groupIndices.emplace(logical,index)",
                      "fileBar()->SetGroupState(0)"):
            self.assertIn(token,WINDOW_CPP)
        self.assertIn("groupRows.push_back({logical,filesystemAt(index)",WINDOW_CPP)

    def test_group_headings_are_nonfile_rows_and_selection_restored_by_identity(self):
        for token in ("EntryKind::Heading", "ListViewItem heading;",
                      "heading.IsTabStop(false);","heading.CanDrag(false);",
                      "heading.Content(disclosure);", "view.Items().Append(heading);",
                      "state.renderedLogical.push_back(logical);",
                      "state.renderedPaths.push_back(itemParsing);",
                      "if(row&&!row.Tag())nonFiles.push_back(candidate);",
                      "ui->mWorkspace.activeIndex()!=windowIndex",
                      "pane.routeIds[tab]!=route",
                      "files.groupTabCache.toggle(title)",
                      "UpdateSelectionChrome();"):
            self.assertIn(token,WINDOW_CPP)

    def test_no_filesystem_or_os_setting_changes_for_group_handler(self):
        block=WINDOW_CPP.split("void MainWindow::ToggleGroupByType()",1)[1].split(
            "void MainWindow::UpdateViewPresentation",1)[0]
        for bad in ("CreateFile", "DeleteFile", "SetFileAttributes",
                    "SystemParametersInfoW", "mShellNavigation->"):
            self.assertNotIn(bad,block)


if __name__=="__main__":
    unittest.main()
