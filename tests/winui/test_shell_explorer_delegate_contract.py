"""Windows Explorer delegation source contracts; NOT EXECUTED."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
def source(path):
    return (ROOT/path).read_text(encoding="utf-8-sig")

class WindowsExplorerDelegationContracts(unittest.TestCase):
    def test_latest_external_folder_request_owns_the_status(self):
        from pathlib import Path
        import shutil
        import subprocess
        import tempfile
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        root=Path(__file__).resolve().parents[2]
        code=(root/"app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        fixture=Path(__file__).with_name("native_external_folder_notice.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-external-folder-notice-") as tmp:
            folder=Path(tmp)
            for app in ("Explorer", "Terminal"):
                command=code.split(f"void MainWindow::OpenCurrentFolderInWindows{app}(",1)[1]
                callback=command.split("dispatch.TryEnqueue(",1)[1].split("]{",1)[1]
                callback=callback.split("\n   });",1)[0]
                (folder/f"{app.lower()}-notice.inc").write_text(callback,encoding="utf-8")
            exe=folder/"probe"
            build=subprocess.run([compiler,"-std=c++17","-I",str(folder),str(fixture),"-o",str(exe)],
                                 text=True,capture_output=True,timeout=35)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),8)

    def test_os_owns_archive_and_extension_commands(self):
        h=source("src/base/shell_explorer_delegate.h")
        for token in (
            "kMaxSelected=128",
            "kMaxPathUnits=16u*1024u",
            "lexically_normal().native()!=path",
            "CompareStringOrdinal(",
            "CoInitializeEx(",
            "COINIT_APARTMENTTHREADED",
            "SHParseDisplayName(",
            "ILFindLastID(absolute)",
            "SHOpenFolderAndSelectItems(",
            "CoTaskMemFree(",
            "CoUninitialize()",
        ):
            self.assertIn(token,h)
        for forbidden in ("ShellExecuteW(", "CreateFileW(",
                          "MoveFileExW(", "DeleteFileW(",
                          "CreateDirectoryW(", "CopyFileW(",
                          "system(", "WinExec("):
            self.assertNotIn(forbidden,h)

    def test_native_command_is_explicit_and_origin_scoped(self):
        ui=source("app/winui/m22_transfers.cpp")
        header=source("app/winui/MainWindow.xaml.h")
        for token in (
            '#include "../../src/base/shell_explorer_delegate.h"',
            "void MainWindow::RevealSelectedInWindowsExplorer(int side)",
            "shellexplorer::kMaxSelected",
            "sourceUnits<=fxfile::shellexplorer::kMaxPathUnits",
            "visible.visibleRoute!=route",
            "item->isFileSystem()",
            "shellexplorer::reveal(paths)",
            "workspace.identity!=identity",
            "pane.routeIds[tab]!=route",
            "pane.filesystemPaths[tab]!=folder",
            'make(L"Windows 탐색기에서 선택 열기 (압축 등)"',
            "ui.RevealSelectedInWindowsExplorer(side)",
            "ui.ShowExternalWindowsContextMenu(side)",
        ):
            self.assertIn(token,ui)
        self.assertIn("void RevealSelectedInWindowsExplorer(int side);",header)
        self.assertIn("void OpenCurrentFolderInWindowsExplorer(int side);",header)
        for token in (
            'void MainWindow::OpenCurrentFolderInWindowsExplorer(int side)',
            "shellexplorer::openFolder(folder)",
            "pane.routeIds[tab]!=route",
            "pane.filesystemPaths[tab]!=folder",
            'make(L"Windows 탐색기에서 현재 폴더 열기 (새 ZIP 등)"',
            "ui.OpenCurrentFolderInWindowsExplorer(side)",
        ):
            self.assertIn(token,ui)

    def test_r08_archive_entry_reuses_native_explorer_delegation(self):
        # Labels aid discovery; the user decides what to archive in Explorer.
        ui=source("app/winui/m22_transfers.cpp")
        file_menu=ui.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
        background=ui.split("void MainWindow::ShowAppBackgroundContextMenu(",1)[1].split(
            "void MainWindow::OnFileRightTapped(",1)[0]
        self.assertIn('make(L"Windows 탐색기에서 선택 열기 (압축 등)"',file_menu)
        self.assertIn("ui.RevealSelectedInWindowsExplorer(side)",file_menu)
        self.assertIn('make(L"Windows 탐색기에서 현재 폴더 열기 (새 ZIP 등)"',background)
        self.assertIn("ui.OpenCurrentFolderInWindowsExplorer(side)",background)
        self.assertIn("공유·압축 등의 작업은 탐색기 메뉴에서 직접 선택하세요.",ui)
        self.assertIn("새 ZIP 등 가능한 작업은 탐색기 메뉴에서 직접 선택하세요.",ui)
        for forbidden in ("CreateSelectedZip(", "ExtractSelectedZip("):
            self.assertNotIn(forbidden,file_menu)
            self.assertNotIn(forbidden,background)

    def test_right_tapped_on_handled_list_item_reaches_owned_menu(self):
        xaml=source("app/winui/MainWindow.xaml")
        cpp=source("app/winui/MainWindow.xaml.cpp")
        for token in ('KeyDown="OnLeftFileKeyDown"', 'KeyDown="OnRightFileKeyDown"'):
            self.assertIn(token,xaml)
        self.assertNotIn('RightTapped="OnFileRightTapped"',xaml)
        body=cpp.split("MainWindow::MainWindow()",1)[1].split(
            "RootShell().AddHandler(",1)[0]
        for token in (
            "UIElement::RightTappedEvent()",
            "RightTappedEventHandler{",
            "this,&MainWindow::OnFileRightTapped",
            "for(auto const& files:{LeftFiles(),RightFiles()})",
            "true);",
        ):
            self.assertIn(token,body)
        self.assertIn("void MainWindow::OnFileRightTapped(",source("app/winui/m22_transfers.cpp"))

    def test_deferred_context_menus_reject_closed_tabs_and_retargeted_folders(self):
        ui=source("app/winui/m22_transfers.cpp")
        file_menu=ui.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
        background=ui.split("void MainWindow::ShowAppBackgroundContextMenu(",1)[1].split(
            "void MainWindow::OnFileRightTapped(",1)[0]
        for body in (file_menu,background):
            for token in (
                "const auto sourceShellFolder=",
                "const auto sourceFilesystemFolder=",
                "pane.active!=tab",
                "tab>=pane.tabs.size()",
                "tab>=pane.pending.size()",
                "tab>=pane.routeIds.size()",
                "tab>=pane.filesystemPaths.size()",
                "pane.tabs[tab].snapshot().parsingName!=sourceShellFolder",
                "pane.filesystemPaths[tab]!=sourceFilesystemFolder",
            ):
                self.assertIn(token,body)
            # A saved PaneTab route alone is insufficient after navigation.
            self.assertLess(
                body.index("pane.tabs[tab].snapshot().parsingName!=sourceShellFolder"),
                body.index("action(*ui);"))
        self.assertIn("actual!=*expected",file_menu)
        self.assertIn("ui->mFileOperations.busy()",file_menu)

    def test_deferred_file_menu_rebinds_selected_paths_after_list_refresh(self):
        # Reused row indices alone do not prove the same file is selected.
        # No stale right-click may execute Copy/Cut/Rename/Move or Shell verbs.
        ui=source("app/winui/m22_transfers.cpp")
        menu=ui.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
        for token in (
            "std::vector<std::pair<std::uint64_t,std::wstring>> selectedPaths;",
            "selectedPaths.reserve(count);",
            "selectedPaths.emplace_back(logical,indexed->parsingName);",
            "std::sort(selectedPaths.begin(),selectedPaths.end());",
            "auto expectedPaths=std::make_shared<",
            "const std::vector<std::pair<std::uint64_t,std::wstring>>>",
            "sourceShellFolder,sourceFilesystemFolder,",
            "for(auto const& [logical,path]:*expectedPaths){",
            "pane.tabs[tab].indexedItem(",
            "if(!indexed||indexed->parsingName!=path){",
            "선택한 파일 항목이 갱신됐습니다. 우클릭 메뉴를 다시 여세요.",
            "파일 목록이 갱신됐습니다. 우클릭 메뉴를 다시 여세요.",
        ):
            self.assertIn(token,menu)
        self.assertIn("item.Click([weak,side,identity,tab,route,expected,expectedPaths,",
                      menu)
        self.assertIn("const bool ready=!mFileOperations.busy()&&",menu)
        self.assertIn("!mFileOperations.pendingConfirmationToken();",menu)
        self.assertIn("ui->mFileOperations.pendingConfirmationToken()",menu)
        self.assertLess(menu.index("ui->mFileOperations.pendingConfirmationToken()"),
                        menu.index("action(*ui);"))
        self.assertLess(menu.index("selectedPaths.emplace_back("),
                        menu.index("std::sort(selectedPaths.begin(),selectedPaths.end());"))
        self.assertLess(menu.index("if(actual!=*expected){"),
                        menu.index("for(auto const& [logical,path]:*expectedPaths){"))
        self.assertLess(menu.index("if(!indexed||indexed->parsingName!=path){"),
                        menu.index("action(*ui);"))
        callback=menu.split("item.Click([weak,side,identity,tab,route,expected,expectedPaths,",1)[1]
        self.assertNotIn("GetFileAttributesW(",callback)
        self.assertNotIn("std::filesystem::exists(",callback)

    def test_native_folder_handoff_is_explicit_and_read_only(self):
        h=source("src/base/shell_explorer_delegate.h")
        for token in (
            "HRESULT openFolder(std::wstring const& folder) noexcept",
            "folder.find(L'\\0')",
            "lexically_normal().native()!=folder",
            "GetFileAttributesW(folder.c_str())",
            "FILE_ATTRIBUTE_DIRECTORY",
            "COINIT_APARTMENTTHREADED",
            "SHELLEXECUTEINFOW request{}",
            "SEE_MASK_FLAG_NO_UI|SEE_MASK_NOASYNC",
            'request.lpVerb=L"explore"',
            "ShellExecuteExW(&request)",
        ):
            self.assertIn(token,h)
        self.assertNotIn("ShellExecuteExW(&request)",h.split(
            "inline HRESULT openFolder(",1)[0])

    def test_owned_gui_exercises_both_native_windows_explorer_commands(self):
        test=source("tests/winui/test_ep05_explorer_handoff_gui.py")
        harness=source("tests/winui/test_shell_gui.py")
        runner=source("tools/winui/run_checks.py")
        for command in (
            "Windows 탐색기에서 선택 열기 (압축 등)",
            "Windows 탐색기에서 현재 폴더 열기 (새 ZIP 등)",
            "EP05_NATIVE_EXPLORER_SELECTED_OWNED_FILE=PASS",
            "EP05_NATIVE_EXPLORER_OPENED_OWNED_FOLDER=PASS",
            "EP05_NATIVE_EXPLORER_HANDOFF_READ_ONLY=PASS",
            "if handle not in baseline and handle in explorer_windows()",
            'cls.value != "CabinetWClass"',
            'exe == "explorer.exe"',
            "owner.value == owned_pid",
            'if peer.element_info.control_type not in ("MenuItem", "Button", "Text")',
            "EP05_OWNED_MENU_UIA",
            'view = element("RightFiles").wrapper_object()',
            "No verified blank point in test-owned RightFiles",
            "all(not (rect.left<=x<rect.right and",
            "left_edge=max(item.left,area.left)",
            "right_edge=min(item.right,area.right)",
            "top_edge=max(item.top,area.top)",
            "bottom_edge=min(item.bottom,area.bottom)",
            'mouse.click(button="right",coords=click)',
            "eventually(selected_and_visible,",
            "target.iface_scroll_item.ScrollIntoView()",
            "mouse.scroll(coords=origin,wheel_dist=wheel)",
        ):
            self.assertIn(command,test)
        self.assertIn('if os.environ.get("FLY_EP05_EXPLORER_HANDOFF")=="YES":',harness)
        self.assertIn("ep05_run(win=win,element=element",harness)
        self.assertIn('gui_env["FLY_EP05_EXPLORER_HANDOFF"] = "YES"',runner)

    def test_archive_code_is_not_compiled_into_product(self):
        project=source("app/winui/flyExplorer.project-template.xml")
        # Retired F08 implementation must not silently become a product input.
        self.assertNotIn("zip_",project)
        self.assertNotIn("miniz_",project)
        self.assertIn('ClCompile Include="m22_transfers.cpp"',project)

    def test_no_duplicate_archive_commands_are_exposed(self):
        ui=source("app/winui/m22_transfers.cpp")
        menu=ui.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
        for text in (
            "ZIP 내부 항목 검사",
            "ZIP으로 묶기",
            "선택한 파일 ZIP으로 묶기",
            "폴더 ZIP으로 묶기",
            "ZIP 해제",
            "ZIP 여러 파일 해제",
        ):
            self.assertNotIn('make(L"'+text,menu)
        # No dormant archive worker, command handler, busy bit or cancel
        # path should remain attached to WinUI after retiring the F08 menu.
        header=source("app/winui/MainWindow.xaml.h")
        for retired in (
            "CreateSelectedFolderZip", "CreateSelectedBatchZip",
            "CreateSelectedDeflateZip", "CreateSelectedZip",
            "ExtractSelectedBatchZip", "ExtractSelectedZip",
            "mZipBatchCancel", "mZipCreationBusy",
            "mZipDeflateCreationBusy", "mZipExtractionBusy",
            "mZipBatchCreationBusy", "mZipBatchExtractionBusy",
        ):
            self.assertNotIn(retired,ui)
            self.assertNotIn(retired,header)
        self.assertIn("mFileOperations.cancel();",ui)
        self.assertIn("fileBar()->CancelButton().IsEnabled(busy&&cancellable);",ui)
    def test_retired_f08_code_and_source_contracts_stay_absent(self):
        self.assertEqual([],list((ROOT/"src/base").glob("zip_*")))
        self.assertFalse((ROOT/"src/base/third_party/miniz_3_1_2").exists())
        self.assertEqual([],list((ROOT/"tests/winui").glob("test_zip_*_contract.py")))
        # No F08 archive engine remains; private-use installation does not
        # require the retired public source-delivery/release identity pipeline.
        self.assertFalse((ROOT/"packaging/public_source_delivery.py").exists())

if __name__=="__main__":
    unittest.main()
