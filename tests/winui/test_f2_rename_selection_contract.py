"""Source-level contract for F2 rename selection without changing filesystem operations."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app" / "winui"


class RenameSelectionContract(unittest.TestCase):
    def test_menu_name_focus_waits_for_close_and_preserves_new_input(self):
        root=ET.parse(APP/"FileToolbar.xaml").getroot()
        more=next(n for n in root.iter()
                  if n.get("{http://schemas.microsoft.com/winfx/2006/xaml}Name")=="MoreButton")
        self.assertTrue(any(n.get("Closed")=="OnMoreFlyoutClosed" for n in more.iter()))
        source=(APP/"FileToolbar.xaml.cpp").read_text(encoding="utf-8-sig")
        self.assertIn("nameFocusAfterMoreClosed_=MoreButton().Flyout().IsOpen();",source)
        close=source.split("void FileToolbar::OnMoreFlyoutClosed(",1)[1].split("void FileToolbar::EndNameEdit()",1)[0]
        for token in ("nameFocusAfterMoreClosed_=false;", "pendingNameAction_<0",
                      "!IsLoaded()", "box.Opacity()<0.5||!box.IsTabStop()",
                      "Input::FocusManager::GetFocusedElement(XamlRoot())!=MoreButton()"):
            self.assertIn(token,close)
        self.assertLess(close.index("nameFocusAfterMoreClosed_=false;"),close.index("box.Focus("))
        self.assertLess(close.index("UpdateLayout();"),close.index("box.Focus("))
        self.assertIn("EndNameEdit(){nameFocusAfterMoreClosed_=false;",source)
        for token in ("TryEnqueue", "std::thread", "action_(", "CreateFile", "BeginNameEdit("):
            self.assertNotIn(token,close)

    def test_file_stem_is_selected_without_last_extension(self):
        body = (APP / "FileToolbar.xaml.cpp").read_text(encoding="utf-8-sig")
        for token in (
            "BeginNameEdit(int action,hstring const& initial,bool isFolder)",
            "name.find_last_of(L'.')",
            "(action==1||action==2||action==3)&&!isFolder",
            "dot>0&&dot+1<name.size()",
            "box.Select(0,static_cast<int>(dot))",
            "else box.SelectAll()",
        ):
            self.assertIn(token, body)

    def test_folder_type_comes_from_indexed_item_not_filename_guess(self):
        commands = (APP / "m21_commands.cpp").read_text(encoding="utf-8-sig")
        header = (APP / "FileToolbar.xaml.h").read_text(encoding="utf-8-sig")
        self.assertIn("renameFolder=indexed->isFolder();", commands)
        self.assertIn("hstring(initial),renameFolder", commands)
        self.assertIn("hstring const& initial,bool isFolder", header)
        self.assertNotIn("std::filesystem::path(initial).extension()", commands)

    def test_file_name_edit_rejects_a_reused_logical_id(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        header=ROOT/"src/base/name_edit_guard.h"
        has_guard="bool sameRenderedSource(" in header.read_text(encoding="utf-8")
        fixture=Path(__file__).with_name("native_name_edit_rendered_path.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-name-edit-rendered-") as tmp:
            root=Path(tmp)
            (root/"name-edit-rendered.inc").write_text(
                f"#define FLY_HAS_RENDERED_NAME_GUARD {int(has_guard)}\n"
                f'#include "{header.as_posix()}"\n',encoding="utf-8")
            exe=root/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                  "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),8)

    def test_rejected_replacement_clears_only_the_superseded_name_editor(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(APP/"m21_commands.cpp").read_text(encoding="utf-8-sig")
        start=source.index("void MainWindow::BeginFileNameCommand(")
        end=source.index("void MainWindow::ExecuteFileCommand(",start)
        with tempfile.TemporaryDirectory(prefix="fly-name-edit-replace-") as tmp:
            folder=Path(tmp)
            (folder/"name-edit-replace.inc").write_text(source[start:end],encoding="utf-8")
            fixture=Path(__file__).with_name("native_name_edit_replace.cpp")
            exe=folder/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",tmp,
                                  str(fixture),"-o",str(exe)],text=True,
                                 capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),7)
            self.assertIn("PASS CSV edit anchors without selection",run.stdout)

    def test_name_command_resolves_selected_index_only_in_the_live_list(self):
        commands=(APP / "m21_commands.cpp").read_text(encoding="utf-8-sig")
        guard, remainder=commands.split("bool MainWindow::IsCurrentFileListSelection(",1)[1].split(
            "void MainWindow::BeginFileNameCommand(",1)
        for check in ("mPopulatingFileLists", "window.model.activePane!=side",
                      "visible.visibleRoute!=pane.routeIds[pane.active]",
                      "visible.visibleTab!=pane.active",
                      "winrt::unbox_value<std::uint64_t>(owner)==window.identity",
                      "view.Items().IndexOf(picked,index)"):
            self.assertIn(check,guard)
        start,submit=remainder.split("void MainWindow::ExecuteFileCommand(",1)
        submit=submit.split("void MainWindow::OnFileCommandCompleted(",1)[0]
        for body in (start,submit):
            check=body.index("if(!IsCurrentFileListSelection(side,view,picked))")
            self.assertLess(check,body.index("pane.tabs[tab].indexedItem("))
            self.assertLess(body.index("pane.tabs[tab].indexedItem("),
                            body.index("fxfile::nameedit::sameRenderedSource("))
        self.assertLess(start.index("fxfile::nameedit::sameRenderedSource("),
                        start.index("renameSource=indexed->parsingName;"))
        self.assertLess(submit.index("fxfile::nameedit::sameRenderedSource("),
                        submit.index("request.source=mPendingNameEdit->source;"))
        rejected=submit.split("if(!IsCurrentFileListSelection(side,view,picked)){",1)[1].split(
            "const auto row=",1)[0]
        self.assertLess(rejected.index("fileBar()->EndNameEdit();"),rejected.index("return;"))

    def test_rename_edit_captures_selected_source_and_workspace(self):
        header=(APP / "MainWindow.xaml.h").read_text(encoding="utf-8-sig")
        commands=(APP / "m21_commands.cpp").read_text(encoding="utf-8-sig")
        begin=commands.split("void MainWindow::BeginFileNameCommand(",1)[1].split(
            "void MainWindow::ExecuteFileCommand(",1)[0]
        for field in (
            "struct PendingNameEdit final",
            "fxfile::filecommand::Kind kind;",
            "fxfile::previewops::FileOperationController::Context context{};",
            "std::wstring source{};",
            "std::optional<PendingNameEdit> mPendingNameEdit{};",
        ):
            self.assertIn(field,header)
        self.assertLess(header.index("struct PendingNameEdit final"),
                        header.index("using FileOperationController=fxfile::previewops::FileOperationController;"))
        pending_struct=header.split("struct PendingNameEdit final",1)[1].split(
            "\n        };",1)[0]
        self.assertIn("std::wstring source{};",pending_struct)
        self.assertNotRegex(pending_struct,
            r"(?m)^\s+FileOperationController::Context context\{\};$")
        self.assertIn("mPendingNameEdit.reset();",begin)
        self.assertIn("const auto editContext=FileOperationContext(editSide);",begin)
        self.assertIn("renameSource=indexed->parsingName;",begin)
        self.assertIn("mPendingNameEdit=PendingNameEdit{kind,editContext,std::move(renameSource)};",begin)
        self.assertLess(begin.index("editPane.active>=editPane.tabs.size()"),
                        begin.index("FileOperationContext(editSide);"))
        self.assertLess(begin.index("mPendingNameEdit=PendingNameEdit"),
                        begin.index("fileBar()->BeginNameEdit("))

    def test_rename_commit_requires_same_pane_tab_route_and_selection(self):
        commands=(APP / "m21_commands.cpp").read_text(encoding="utf-8-sig")
        execute=commands.split("void MainWindow::ExecuteFileCommand(",1)[1].split(
            "void MainWindow::OnFileCommandCompleted(",1)[0]
        self.assertIn("mPendingNameEdit->kind!=kind",execute)
        self.assertIn("FileNameBox().Opacity()<0.5",execute)
        self.assertIn("fxfile::nameedit::sameScope(editContext,liveContext)",execute)
        self.assertIn("fxfile::nameedit::sameRenameSource(",execute)
        self.assertIn("mPendingNameEdit->source,indexed->parsingName",execute)
        native=(ROOT / "src" / "base" / "name_edit_guard.h").read_text(
            encoding="utf-8-sig")
        for item in (
            "windowTabIdentity","side","tab","route",
            "visibleFolder","visibleShellFolder"
        ):
            self.assertIn(f"opened.{item}==live.{item}",native)
        self.assertIn("!opened.empty()&&!selected.empty()&&opened==selected",native)
        self.assertIn("request.source=mPendingNameEdit->source;",execute)
        self.assertNotIn("request.source=indexed->parsingName;",execute)
        self.assertLess(execute.index("fxfile::nameedit::sameRenameSource("),
                        execute.index("mFileOperations.startFileCommand("))
        self.assertLess(execute.index("fxfile::nameedit::sameScope(editContext,liveContext)"),
                        execute.index("mFileOperations.startFileCommand("))
        self.assertIn("mPendingNameEdit.reset();",execute)
        self.assertIn("fileBar()->EndNameEdit();",execute)

    def test_cancelled_editor_cannot_commit_or_retarget_hidden_name_action(self):
        bar=(APP / "FileToolbar.xaml.cpp").read_text(encoding="utf-8-sig")
        commands=(APP / "m21_commands.cpp").read_text(encoding="utf-8-sig")
        self.assertIn("if(args.Key()==VirtualKey::Escape){EndNameEdit();",bar)
        self.assertIn("box.Opacity(0.0);",bar)
        execute=commands.split("void MainWindow::ExecuteFileCommand(",1)[1].split(
            "void MainWindow::OnFileCommandCompleted(",1)[0]
        self.assertIn("FileNameBox().Opacity()<0.5",execute)
        self.assertLess(execute.index("FileNameBox().Opacity()<0.5"),
                        execute.index("mFileOperations.startFileCommand("))

    def test_native_name_edit_gate_has_runtime_fixture(self):
        fixture=(ROOT / "tests" / "winui" /
                 "name_edit_guard_native.cpp").read_text(encoding="utf-8-sig")
        commands=(APP / "m21_commands.cpp").read_text(encoding="utf-8-sig")
        self.assertIn('#include "../../src/base/name_edit_guard.h"',commands)
        self.assertIn("fxfile::nameedit::sameScope(",commands)
        self.assertIn("fxfile::nameedit::sameRenameSource(",commands)
        for test_case in (
            "same_context","other_workspace","other_pane",
            "other_pane_tab","other_route","other_filesystem_folder",
            "other_shell_folder","same_rename_source","changed_selection",
            "empty_captured_source","empty_current_source",
            "exact_spelling_required",
        ):
            self.assertIn(f'"{test_case}"',fixture)
        self.assertIn("passed==12&&failed==0",fixture)

    def test_rename_and_create_operations_unchanged(self):
        bar = (APP / "FileToolbar.xaml.cpp").read_text(encoding="utf-8-sig")
        self.assertIn("pendingNameAction_=action", bar)
        self.assertIn("box.Focus(FocusState::Programmatic)", bar)
        self.assertIn("void FileToolbar::EndNameEdit()", bar)
        self.assertIn("pendingNameAction_==0?9:pendingNameAction_==1?10:", bar)
        self.assertIn("pendingNameAction_==2?16:-1", bar)


if __name__ == "__main__":
    unittest.main()
