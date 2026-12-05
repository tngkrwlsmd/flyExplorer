"""External Shell menu: own process, path checks, explicit user-only verbs."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
R=Path(__file__).resolve().parents[2]
def src(path):return (R/path).read_text(encoding="utf-8")
class ContextContract(unittest.TestCase):
 def test_right_tap_cannot_change_selection_or_pane_for_a_stale_row(self):
  compiler=shutil.which("g++")
  if not compiler:
   self.skipTest("host C++ compiler unavailable")
  app=src("app/winui/m22_transfers.cpp")
  start=app.index("void MainWindow::OnFileRightTapped(")
  end=app.index("void MainWindow::UpdateSort(",start)
  fixture=Path(__file__).with_name("native_context_row_owner.cpp")
  with tempfile.TemporaryDirectory(prefix="fly-context-owner-") as tmp:
   root=Path(tmp)
   (root/"context-row-owner.inc").write_text(app[start:end],encoding="utf-8")
   executable=root/"probe.exe"
   build=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                         "-o",str(executable)],capture_output=True,text=True,timeout=45)
   self.assertEqual(build.returncode,0,build.stderr)
   result=subprocess.run([str(executable)],capture_output=True,text=True,timeout=10)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr)
   self.assertEqual(result.stdout.count("PASS "),18)

 def test_third_party_menu_is_a_disposable_process_only(self):
  helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
  app=src("app/winui/m22_transfers.cpp")
  client=src("src/base/shell_context_core.cpp")
  for term in ("--context-inspect","--context-menu","--context-properties",
               "GetUIObjectOf",
               "QueryContextMenu","TrackPopupMenuEx","InvokeCommand",
               "SIIGBF_THUMBNAILONLY","GetAttributesW"):
   if term=="GetAttributesW":continue
   self.assertIn(term,helper)
  for term in ("GetFileAttributesW(part.c_str())",
               "FILE_ATTRIBUTE_REPARSE_POINT","verb==\"delete\"",
               "FAILED(canonical)||!name[0]",
               "verb==\"rename\"","HandleMenuMsg2"):
   self.assertIn(term,helper)
  for term in ("filename()!=L\"FlyShellIsolationHelper.exe\"",
               "ERROR_TIMEOUT","WaitForSingleObject","--context-menu"):
   self.assertIn(term,client)
  for term in ("ShowExternalWindowsContextMenu(\n int side,bool propertiesOnly,bool currentFolder)",
               "OnFileRightTapped","args.Handled(true)",
               "VisualTreeHelper::GetParent","mFileOperations.busy()",
               "session.indexedItem(","indexed->isFileSystem()","root[1]!=L':'",
               "shellcontext::show("):
   self.assertIn(term,app)
  self.assertNotIn("QueryContextMenu",app)
  self.assertIn("VirtualKey::F10",app)
  self.assertIn("!ctrl&&shift&&!alt",app)
  self.assertIn("VirtualKey::Application",app)
  self.assertIn("!ctrl&&!shift&&!alt",app)
  self.assertIn("const bool contextMenuKey=",app)
  self.assertIn("if(contextMenuKey){",app)
  self.assertIn("ShowExternalWindowsContextMenu(side)",app)
  self.assertIn("ShowExternalWindowsContextMenu(side,true)",app)
  self.assertIn("!ctrl&&!shift&&alt&&vk==Windows::System::VirtualKey::Enter",app)
  window=src("app/winui/MainWindow.xaml.cpp")
  # A live row routes plain Enter to open and Alt+Enter to properties.
  # Ctrl or Shift combinations must still fall through to the list shortcut.
  row_key=window.split("row.KeyDown([weak,side]",1)[1].split("row.CanDrag(true)",1)[0]
  for token in ("GetKeyState(VK_CONTROL)","GetKeyState(VK_SHIFT)",
                "GetKeyState(VK_MENU)","OpenSelectedFolder(side)",
                "ShowExternalWindowsContextMenu(side,true)"):
   self.assertIn(token,row_key)
  self.assertLess(row_key.index("ShowExternalWindowsContextMenu(side,true)"),
                  row_key.index("OpenSelectedFolder(side)"))
  modifier_guard=row_key.index("if(control||shift)return;")
  consume=row_key.index("args.Handled(true);")
  live_row=row_key.index("if(!view.Items().IndexOf(sender,currentIndex))return;")
  properties=row_key.index("ui->ShowExternalWindowsContextMenu(side,true);")
  opens=row_key.index("ui->OpenSelectedFolder(side);")
  self.assertLess(row_key.index("if(!view.SelectedItems().IndexOf(sender,selectedIndex))return;"),
                  properties)
  self.assertLess(row_key.index("if(view.SelectedItem()!=sender)return;"),opens)
  self.assertLess(modifier_guard,consume)
  self.assertLess(consume,live_row)
  self.assertLess(live_row,properties)
  self.assertLess(properties,opens)
  left_key=window.split("void MainWindow::OnLeftFileKeyDown(",1)[1].split(
      "void MainWindow::OnRightFileKeyDown(",1)[0]
  right_key=window.split("void MainWindow::OnRightFileKeyDown(",1)[1]
  for body in (left_key,right_key):
   self.assertIn("a.Key()==Windows::System::VirtualKey::Enter&&!modified",body)
   self.assertLess(body.index("&&!modified"),body.index("HandleFileShortcut("))
  self.assertIn("45000,propertiesOnly",app)
  self.assertIn("bool propertiesOnly=false",src("src/base/shell_context_core.h"))
  self.assertIn('propertiesOnly?L"\\\" --context-properties"',client)
  self.assertIn("inspectOrShowContext(false,true)",helper)
  self.assertIn('verb=="properties"){chosen=offset+1;break;}',helper)
  self.assertIn("HRESULT_CODE(added)",helper)
  self.assertLess(app.index("ShowExternalWindowsContextMenu(side,true)"),
                  app.index("VirtualKey::F10"))
  self.assertIn("ShowAppFileContextMenu(side,clicked,args.GetPosition(clicked))",app)
  self.assertIn("ShowAppBackgroundContextMenu(side,list,args.GetPosition(list))",app)
  self.assertIn("MenuFlyoutSubItem sendTo;",app)
  self.assertIn("MenuFlyoutSubItem create;",app)
  itemMenu=app.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
      "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
  for token in (
      "pane.active>=pane.filesystemPaths.size()",
      "const bool localSource=!pane.filesystemPaths[tab].empty();",
      "bool boundedSources=true;",
      "fxfile::shelltransfer::kMaxSourcePathUnits-sourceUnits",
      "const bool localSelection=ready&&boundedSources&&",
      "const bool canProviderSource=ready&&boundedSources&&!localSource&&",
      "const bool canRename=localSelection&&count==1;",
      "other.active<other.pending.size()",
      "!other.pending[other.active]",
      "const bool canOppositeCopy=(localSelection||canProviderSource)&&",
      "const bool canOppositeMove=localSelection&&destinationFilesystem;",
      "sendTo.IsEnabled(canOppositeCopy||canOppositeMove);",
      "const bool canExternal=localSelection&&",
  ):
   self.assertIn(token,itemMenu)
  self.assertIn('make(L"추가 옵션 표시"',app)
  self.assertIn("kMaxContextSelection=32",src("src/base/shell_context_core.h"))
  self.assertIn("kMaxContextPathUnits=16*1024",src("src/base/shell_context_core.h"))
  self.assertIn("paths.size()>kMaxContextSelection",client)
  self.assertIn("paths.size()>1&&verb!=\"properties\"",helper)
  self.assertIn("CMIC_MASK_NOASYNC",helper)
  self.assertIn("awaitOwnedPropertySheet(owner)",helper)
  self.assertIn("MsgWaitForMultipleObjectsEx(",helper)
  self.assertIn("EnumWindows(&scanPropertySheet",helper)
  self.assertIn("rc=69;",helper)
  self.assertIn("children.size()==paths.size()",helper)
  self.assertIn("static_cast<UINT>(children.size())",helper)
  self.assertIn("paths.push_back",app)
  self.assertIn("list.SelectedItems().Size()",app)
  self.assertIn("commonParent",app)
  self.assertIn("16*1024-totalUnits",helper)
  self.assertIn("std::vector<std::wstring> const& paths",client)
  self.assertIn("가상 Shell 항목의 외부 메뉴는 아직 지원하지 않습니다.",app)
  self.assertIn("로컬 고정 디스크만 지원합니다.",app)
  xml=src("app/winui/MainWindow.xaml")
  self.assertNotIn("<ListView.ContextFlyout>",xml)
  # Both lists now use handledEventsToo=true: child ListViewItems can
  # consume RightTapped, but the pane's menu must still run once.
  self.assertEqual(xml.count('RightTapped="OnFileRightTapped"'),0)
  constructor=src("app/winui/MainWindow.xaml.cpp").split(
      "MainWindow::MainWindow()",1)[1].split(
      "RootShell().AddHandler(",1)[0]
  self.assertIn("for(auto const& files:{LeftFiles(),RightFiles()})",constructor)
  self.assertIn("UIElement::RightTappedEvent()",constructor)
  self.assertIn("this,&MainWindow::OnFileRightTapped",constructor)
  self.assertEqual(constructor.count("UIElement::RightTappedEvent()"),1)
  self.assertIn("true);",constructor)
  header=src("app/winui/MainWindow.xaml.h")
  self.assertIn("ShowExternalWindowsContextMenu(int side,bool propertiesOnly=false,",header)
  self.assertIn("bool currentFolder=false",header)
  self.assertIn("OnExternalWindowsContextMenu",header)
 def test_properties_menus_keep_folder_and_selection_targets_distinct(self):
  app=src("app/winui/m22_transfers.cpp")
  selected=app.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
      "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
  background=app.split("void MainWindow::ShowAppBackgroundContextMenu(",1)[1].split(
      "void MainWindow::OnFileRightTapped(",1)[0]
  self.assertIn('make(L"속성",L"\\uE946",canExternal,',selected)
  self.assertIn("ui.ShowExternalWindowsContextMenu(side,true)",selected)
  self.assertIn('make(L"속성",L"\\uE946",',background)
  self.assertIn("localFolder&&sourceFilesystemFolder.size()>3",background)
  self.assertIn("ui.ShowCurrentFolderProperties(side)",background)
  self.assertIn("ShowExternalWindowsContextMenu(side,true,true)",app)
  body=app.split("void MainWindow::ShowExternalWindowsContextMenu(\n",1)[1].split(
      "void MainWindow::OnExternalWindowsContextMenu(",1)[0]
  for token in ("propertiesOnly=propertiesOnly||currentFolder",
                "const auto count=currentFolder?1u:list.SelectedItems().Size()",
                "std::wstring path=folder;", "path=indexed->parsingName;",
                "(currentFolder&&!(flags&FILE_ATTRIBUTE_DIRECTORY))",
                "if(!currentFolder)originalSelection.push_back(path)",
                "mFileOperations.pendingConfirmationToken()"):
   self.assertIn(token,body)
  callback=body.split("dispatch.TryEnqueue(",1)[1]
  self.assertIn("expectedSelection,propertiesOnly,currentFolder",callback)
  self.assertLess(callback.index("pane.filesystemPaths[tab]!=folder"),
                  callback.index("if(!currentFolder){"))
  self.assertLess(callback.index("if(!currentFolder){"),
                  callback.index("selection.SelectedItems().Size()!=expectedSelection->size()"))
  self.assertLess(callback.index("if(actualSelection!=*expectedSelection)return;"),
                  callback.index("if(code==0)"))

 def test_superseded_background_menu_cannot_execute_current_folder_action(self):
  compiler=shutil.which("g++")
  if not compiler:
   self.skipTest("host C++ compiler unavailable")
  app=src("app/winui/m22_transfers.cpp")
  menu=app.split("void MainWindow::ShowAppBackgroundContextMenu(",1)[1].split(
      "void MainWindow::OnFileRightTapped(",1)[0]
  guard=menu[menu.index(" auto guarded="):menu.index(" auto make=")]
  self.assertLess(menu.index("menuGeneration=++mBackgroundContextMenuGeneration"),
                  menu.index("auto guarded="))
  close=menu.split("menu.Closed(",1)[1]
  self.assertLess(close.index("mBackgroundContextMenuGeneration!=menuGeneration"),
                  close.index("box.Focus("))
  fixture=r'''
#include <array>
#include <cstdint>
#include <functional>
#include <iostream>
#include <string>
#include <utility>
struct IInspectable {};
struct RoutedEventArgs {};
struct Session {
    std::wstring parsingName=L"owned-a";
    auto const& snapshot() const { return *this; }
};
struct MainWindow {
    bool mClosing{};
    std::uint64_t mBackgroundContextMenuGeneration{};
    int applied{}, warnings{};
    struct Operations {
        bool busy() const { return false; }
        int pendingConfirmationToken() const { return 0; }
    } mFileOperations;
    struct Pane {
        std::size_t active{};
        std::array<Session,1> tabs{};
        std::array<int,1> routeIds{3};
        std::array<bool,1> pending{};
        std::array<std::wstring,1> filesystemPaths{L"owned-a"};
    };
    struct Window {
        int identity=4;
        struct Model { int activePane{}; std::array<Pane,2> panes{}; } model;
    } window;
    auto const& ActiveWindowTab() const { return window; }
    struct Notice { int& warnings; void Text(wchar_t const*) { ++warnings; } };
    Notice StatusText() { return {warnings}; }
    auto make() {
        struct Weak { MainWindow* ptr; auto get() const { return ptr; } };
        Weak weak{this};
        const int side=0,identity=4,route=3;
        const std::size_t tab=0;
        const std::wstring sourceShellFolder=L"owned-a",sourceFilesystemFolder=L"owned-a";
        [[maybe_unused]] const auto menuGeneration=++mBackgroundContextMenuGeneration;
        GUARD
        return guarded([](MainWindow& ui){ ++ui.applied; });
    }
};
int main() {
    MainWindow ui;
    auto old=ui.make();
    auto live=ui.make();
    old({},{});
    bool stale=ui.applied==0 && ui.warnings==0;
    ui.applied=0;
    live({},{});
    bool current=ui.applied==1;
    ui.window.model.panes[0].tabs[0].parsingName=L"owned-b";
    live({},{});
    bool folder=ui.applied==1 && ui.warnings==1;
    std::cout << (stale?"PASS ":"FAIL ") << "superseded_menu_is_inert\n"
              << (current?"PASS ":"FAIL ") << "current_menu_still_executes\n"
              << (folder?"PASS ":"FAIL ") << "changed_folder_still_rejected\n";
    return !(stale && current && folder);
}
'''.replace("GUARD",guard)
  with tempfile.TemporaryDirectory(prefix="fly-background-menu-") as tmp:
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

 def test_folder_background_menu_reuses_all_toolbar_modes(self):
  app=src("app/winui/m22_transfers.cpp")
  header=src("app/winui/MainWindow.xaml.h")
  body=app.split("void MainWindow::ShowAppBackgroundContextMenu(",1)[1].split(
      "void MainWindow::OnFileRightTapped(",1)[0]
  self.assertIn("ToggleMenuFlyoutItem item;",body)
  self.assertIn("item.IsChecked(checked);",body)
  self.assertEqual(body.count("view.Items().Append(choice("),8)
  self.assertEqual(body.count("sort.Items().Append(choice("),8)
  for label,index in (
      ("이름 오름차순",0),("이름 내림차순",1),
      ("유형 오름차순",4),("유형 내림차순",5),
      ("크기 오름차순",6),("크기 내림차순",2),
      ("수정 날짜 오름차순",7),("수정 날짜 내림차순",3),
  ):
   self.assertIn('choice(L"'+label+'",sortMode=='+str(index),body)
  self.assertIn("pane.active>=pane.filesystemPaths.size()",body)
  self.assertIn("state.identity!=identity",body)
  self.assertIn("pane.routeIds[tab]!=route",body)
  self.assertIn("ShowAppBackgroundContextMenu(side,view,Windows::Foundation::Point{0,0})",app)
  self.assertIn("ShowAppBackgroundContextMenu(int side,",header)

 def test_external_menu_reports_safe_command_boundaries(self):
  app=src("app/winui/m22_transfers.cpp")
  helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
  self.assertIn('if(paths.size()>1&&verb!="properties")rc=65;',helper)
  self.assertIn("const auto count=list.SelectedItems().Size();",app)
  self.assertIn("StatusText().Text(propertiesOnly?",app)
  self.assertIn("여러 항목의 외부 Windows 메뉴는 속성 확인만 지원합니다.",app)
  self.assertIn("else if(code==65)",app)
  self.assertIn("이 Windows 메뉴 명령은 실행하지 않았습니다.",app)
  self.assertIn("else if(code==69)",app)
  self.assertIn("helper,paths,cursor,45000,propertiesOnly",app)

 def test_external_menu_result_cannot_overwrite_other_workspace_status(self):
  app=src("app/winui/m22_transfers.cpp")
  body=app.split("void MainWindow::ShowExternalWindowsContextMenu(\n int side,bool propertiesOnly,bool currentFolder){",1)[1].split(
      "void MainWindow::OnExternalWindowsContextMenu(",1)[0]
  for token in (
      "ActiveWindowTab().model.activePane!=side",
      "pane.active>=pane.tabs.size()",
      "pane.active>=pane.pending.size()",
      "pane.active>=pane.routeIds.size()",
      "pane.active>=pane.filesystemPaths.size()",
      "const auto identity=workspace.identity;",
      "const auto tab=pane.active;",
      "const auto route=pane.routeIds[tab];",
      "const auto folder=pane.filesystemPaths[tab];",
      "live.identity!=identity",
      "live.model.activePane!=side",
      "pane.active!=tab",
      "pane.routeIds[tab]!=route",
      "pane.filesystemPaths[tab]!=folder",
      "live.fileLists[side].visibleRoute!=route",
      "if(ui->mClosing)return;",
      "ui->mFileOperations.busy()",
  ):
   self.assertIn(token,body)
  callback=body.split("dispatch.TryEnqueue([weak,code,identity,side,tab,route,folder,",1)[1]
  self.assertLess(callback.index("live.identity!=identity"),
                  callback.index("if(code==0)ui->StatusText().Text("))
  self.assertLess(callback.index("pane.filesystemPaths[tab]!=folder"),
                  callback.index("else if(code==65)ui->StatusText().Text("))
  self.assertIn("helper,paths,cursor,45000,propertiesOnly",body)

 def test_late_shell_menu_result_keeps_new_selection_status(self):
  """The external menu can remain open while selection changes in one tab."""
  app=src("app/winui/m22_transfers.cpp")
  body=app.split("void MainWindow::ShowExternalWindowsContextMenu(\n int side,bool propertiesOnly,bool currentFolder){",1)[1].split(
      "void MainWindow::OnExternalWindowsContextMenu(",1)[0]
  self.assertIn("originalSelection.push_back(path);",body)
  self.assertIn("std::sort(originalSelection.begin(),originalSelection.end());",body)
  self.assertIn("std::make_shared<const std::vector<std::wstring>>(",body)
  self.assertIn("expectedSelection,propertiesOnly,currentFolder]{",body)
  callback=body.split("dispatch.TryEnqueue([weak,code,identity,side,tab,route,folder,",1)[1]
  self.assertIn("if(tab>=pane.tabs.size()||tab>=pane.pending.size()||",callback)
  self.assertIn("pane.pending[tab])return;",callback)
  self.assertIn("selection.SelectedItems().Size()!=expectedSelection->size()",callback)
  self.assertIn("pane.tabs[tab].indexedItem(",callback)
  self.assertIn("indexed->isFileSystem()",callback)
  self.assertIn("std::sort(actualSelection.begin(),actualSelection.end());",callback)
  self.assertIn("if(actualSelection!=*expectedSelection)return;",callback)
  self.assertLess(callback.index("if(actualSelection!=*expectedSelection)return;"),
                  callback.index("if(code==0)ui->StatusText().Text("))
  # A selection changed by the user must not launch a second Shell verb,
  # refresh unrelated files, or rewrite an unrelated status.
  self.assertNotIn("shellcontext::show(",callback)

 def test_no_automatic_external_command_execution(self):
  a=src("tests/winui/test_shell_gui.py")
  b=src("tests/winui/test_owned_thumbnail_gui.py")
  self.assertNotIn("InvokeCommand",a+b)
  self.assertNotIn("TrackPopupMenuEx",a+b)
class OwnedContextInvocationRegression(unittest.TestCase):
 def test_late_selection_gui_oracle_is_owned_and_observable(self):
  probe=src("tests/winui/test_owned_context_properties_gui.py")
  for token in (
      'third = source / "properties-test-third-owned.txt"',
      'original = {path: path.read_bytes() for path in (a, b, third)}',
      'def select_different_pair():',
      'assert pid_of(app_hwnd) == app.pid',
      'first.iface_selection_item.Select()',
      'replacement.iface_selection_item.AddToSelection()',
      'not old.is_selected()',
      'before_close_status = status_view.window_text()',
      'assert status_view.window_text() == before_close_status',
      'OWNED_PROPERTIES_STALE_SELECTION_STATUS_SUPPRESSED',
      'OWNED_PROPERTIES_EXPLICIT_EXTENSION_CHOICE',
      'item.window_text() == "추가 옵션 표시"',
      'item.element_info.process_id == app.pid',
      'extension.click_input()',
      'all(p.read_bytes() == data for p, data in original.items())',
  ):
   self.assertIn(token,probe)
  # The established owned context test identifies this WinUI menu item
  # without a provider-dependent UIA visibility/enabled heuristic.
  self.assertNotIn('and item.is_visible() and item.is_enabled()',probe)
  self.assertLess(probe.index('keyboard.send_keys("+{F10}")'),
                  probe.index('extension.click_input()'))
  self.assertLess(probe.index('extension.click_input()'),
                  probe.index('def spawned():'))
  self.assertLess(probe.index('def select_different_pair():'),
                  probe.index('assert user.PostMessageW(dialog_hwnd, 0x10, 0, 0)'))
  self.assertLess(probe.index('assert user.PostMessageW(dialog_hwnd, 0x10, 0, 0)'),
                  probe.index('assert status_view.window_text() == before_close_status'))
  self.assertNotIn('os.system(',probe)
  self.assertNotIn('shellcontext::show(',probe)
  # This functional oracle must not report PASS after forced WinUI teardown
  # or keep a screenshot potentially containing unrelated desktop windows.
  self.assertNotIn('ImageGrab',probe)
  self.assertNotIn('owned-multi-properties-dialog.png',probe)
  self.assertIn('normal_exit = app.poll() == 0',probe)
  self.assertIn('OWNED_MULTI_PROPERTIES_APP_EXIT_ZERO',probe)
  self.assertIn('if completed and unchanged and files_unchanged and normal_exit:',probe)
  self.assertIn('return 0 if completed and unchanged and files_unchanged and normal_exit else 1',probe)

 def test_right_click_uses_only_intersection_of_owned_row_and_list(self):
  probe=src("tests/winui/test_owned_context_menu_gui.py")
  self.assertIn("left=max(item.left,area.left)",probe)
  self.assertIn("right=min(item.right,area.right)",probe)
  self.assertIn("top=max(item.top,area.top)",probe)
  self.assertIn("bottom=min(item.bottom,area.bottom)",probe)
  self.assertIn('OWNED_CONTEXT_RIGHT_CLICK_EXPLICIT_HELPER',probe)
  self.assertIn('choose_extension_menu()',probe)
  self.assertIn('mouse.click(button="right",coords=click)',probe)
  self.assertIn('keyboard.send_keys("+{F10}")',probe)
  self.assertIn('user.keybd_event(0x5d,0,0,0)',probe)
  self.assertIn('user.keybd_event(0x5d,0,2,0)',probe)
  self.assertIn('OWNED_CONTEXT_APPLICATION_KEY_MENU_CANCEL',probe)
  self.assertIn('OWNED_CONTEXT_MULTI_SHIFT_F10_MENU_CANCEL',probe)
  self.assertIn('OWNED_CONTEXT_MULTI_FILE_UNCHANGED',probe)
  self.assertIn('"--context-menu" in q.cmdline()',probe)
  self.assertIn('pid.value==child.pid',probe)
  self.assertNotIn('Windows Shell isolated context menu',probe)
  self.assertIn('item.window_text()=="추가 옵션 표시"',probe)

if __name__=="__main__":unittest.main()
