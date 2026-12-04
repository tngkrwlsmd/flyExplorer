"""File visual/detail worker lifecycle ownership after metadata separation."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

def read(path):
    return (ROOT/path).read_text(encoding="utf-8")

class FileDetailControllerContract(unittest.TestCase):
    def test_controller_owns_detail_worker_lifecycle_without_xaml(self):
        header=read("app/winui/file_detail_controller.h")
        main_h=read("app/winui/MainWindow.xaml.h")
        main_cpp=read("app/winui/MainWindow.xaml.cpp")
        self.assertIn("class FileDetailController final",header)
        self.assertIn("void cancel(int side) noexcept",header)
        self.assertIn("void prepareForClose() noexcept",header)
        self.assertNotIn("Microsoft::UI::Xaml",header)
        self.assertNotIn("DispatcherQueue",header)
        self.assertIn("FileDetailController mFileDetails",main_h)
        self.assertNotIn("mDetailCancel",main_h)
        self.assertNotIn("mDetailCancel",main_cpp)
        self.assertIn("mFileDetails.prepareForClose()",main_cpp)
        self.assertIn("mFileDetails.cancel(side)",main_cpp)

    def test_worker_preserves_bounded_shell_visual_and_cancel_guards(self):
        impl=read("app/winui/file_detail_controller.cpp")
        for token in (
            "extensions.size()<24",
            "recover.size()>=2",
            "thumbnailBudget<4",
            "request.paths.size()>1200",
            "fxfile::filetype::queryVisuals(",
            "fxfile::thumbnail::query(",
            "if(cancelToken->load())return; // prevent stale visual child launch",
            "if(cancelToken->load())return;",
        ):
            self.assertIn(token,impl)
        for removed in ("entry.bytes=","entry.bytesLabel=",
                        "entry.modified=","entry.dateLabel=",
                        "entry.sizeKnown=","entry.dateKnown="):
            self.assertNotIn(removed,impl)

    def test_bounded_txt_icon_recovery_preserves_valid_partial_visuals(self):
        worker=read("app/winui/file_detail_controller.cpp")
        recovery=worker.split("std::vector<std::wstring> recover;", 1)[1].split(
            "if(!requestedKnownFolderKeys.empty())", 1)[0]
        # A label-only response must not suppress the sole .txt recovery.
        self.assertIn("found->second.label.empty()||", recovery)
        self.assertIn("found->second.bgra.empty()", recovery)
        # Keep the existing finite recovery count and isolated helper limits.
        self.assertIn("recover.size()>=2", recovery)
        self.assertIn("visualHelper,{ext},1350,request.visualPixels", recovery)
        # A failed or partial retry must not erase the original label/icon.
        self.assertIn("if(found==one.end())continue;", recovery)
        self.assertIn("auto& saved=windowsTypes[ext];", recovery)
        self.assertIn("if(!found->second.label.empty())", recovery)
        self.assertIn("saved.label=std::move(found->second.label);", recovery)
        self.assertIn("if(!found->second.bgra.empty())", recovery)
        self.assertIn("saved.bgra=std::move(found->second.bgra);", recovery)
        self.assertIn("saved.width=found->second.width;", recovery)
        self.assertIn("saved.height=found->second.height;", recovery)
        self.assertNotIn("windowsTypes[ext]=std::move(found->second);", recovery)
        # No new Shell API calls, cancellation, or user data access.
        self.assertIn("if(cancelToken->load())return;", worker)

    def test_extensionless_dotfiles_match_sortable_metadata_type_fallback(self):
        worker=read("app/winui/file_detail_controller.cpp")
        metadata=read("app/winui/file_metadata_controller.cpp")
        self.assertIn("std::filesystem::path(path).extension().native()", metadata)
        # Visual description and the bounded Windows type lookup must use
        # the same filename-only extension rule as sortable metadata.
        self.assertIn(
            "auto ext=std::filesystem::path(path).extension().native();",
            worker.split('std::vector<std::wstring> extensions{L".flyfolder"};', 1)[1]
                  .split("std::unordered_map<std::wstring", 1)[0])
        self.assertIn(
            "auto ext=std::filesystem::path(path).extension().native();",
            worker.split("auto& entry=details[i];", 1)[1])
        self.assertIn("if(!fxfile::filetype::safeExtension(ext))continue;", worker)
        self.assertIn('entry.typeLabel=ext.size()>1&&ext.size()<=17?', worker)
        self.assertIn('ext.substr(1)+L" 파일":L"파일"', worker)
        self.assertIn("if(!ext.empty()){", worker)

    def test_cpp_filename_extensions_and_shell_query_policy(self):
        compiler=shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        shell=read("src/base/shell_assoc_type_core.cpp")
        start=shell.index("bool safeExtension(")
        end=shell.index("bool safeKnownFolderKey(",start)
        probe=r"""
#include <algorithm>
#include <filesystem>
#include <iostream>
#include <string>

#include "safe-extension.inc"

int main() {
    struct Case { const wchar_t* path; const wchar_t* extension; bool query; };
    const Case cases[] = {
        {L"owned/.gitignore", L"", false},
        {L"owned/.env", L"", false},
        {L"owned/.env.local", L".local", true},
        {L"owned/report.txt", L".txt", true},
        {L"owned/archive.tar.gz", L".gz", true},
        {L"owned/trailing.", L".", false},
        {L"parent.with.dot/readme", L"", false},
        {L"parent.with.dot/readme.TXT", L".TXT", true},
        {L"owned/name.some-ext", L".some-ext", false}
    };
    for (const auto& item : cases) {
        // These are lexical paths, so the test needs no real file or Shell.
        const auto extension=std::filesystem::path(item.path).extension().wstring();
        if (extension!=item.extension || safeExtension(extension)!=item.query) {
            std::wcerr << L"Unexpected extension or Shell policy for " << item.path << L"\n";
            return 1;
        }
    }
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-file-extension-") as folder:
            temp=Path(folder)
            (temp/"safe-extension.inc").write_text(shell[start:end],encoding="utf-8")
            source=temp/"probe.cpp"
            source.write_text(probe,encoding="utf-8")
            exe=temp/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20",str(source),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_network_and_removable_details_use_snapshot_hints_and_isolated_thumbnail_path(self):
        header=read("app/winui/file_detail_controller.h")
        worker=read("app/winui/file_detail_controller.cpp")
        main=read("app/winui/MainWindow.xaml.cpp")
        for token in (
            "bool isolatedPathAccess=false",
            "std::vector<std::uint8_t> folderHints{}",
        ):
            self.assertIn(token,header)
        for token in (
            "request.isolatedPathAccess",
            "request.folderHints.size()!=request.paths.size()",
            "folder=request.folderHints[i]!=0",
            "thumbnailSizeEligible=request.isolatedPathAccess||",
        ):
            self.assertIn(token,worker)
        self.assertIn(
            "if(!::GetFileAttributesExW(",worker)
        self.assertIn(
            "if(!path.empty()&&!request.isolatedPathAccess){",worker)
        for token in (
            "shelltransfer::transferDriveRoot(folder,root)",
            "driveType==DRIVE_REMOVABLE||driveType==DRIVE_REMOTE||",
            "mOwnedNetworkDetailForce||mOwnedRemovableDetailForce",
            "request.isolatedPathAccess=isolatedPathAccess",
            "request.folderHints=std::move(folderHints)",
            "item.isFolder()?1u:0u",
        ):
            self.assertIn(token,main)

    def test_virtual_shell_provider_visuals_use_isolated_parsing_name_path(self):
        header=read("app/winui/file_detail_controller.h")
        worker=read("app/winui/file_detail_controller.cpp")
        main=read("app/winui/MainWindow.xaml.cpp")
        assoc=read("src/base/shell_assoc_type_core.cpp")
        helper=read("app/winui/helper/FlyShellIsolationHelper.cpp")
        wire=read("src/base/shell_visual_wire.h")
        for token in (
            "bool shellProviderRoot=false",
            "std::vector<std::wstring> shellParsingNames{}",
        ):
            self.assertIn(token,header)
        for token in (
            "queryShellItemVisuals(",
            "request.shellParsingNames",
            "shellThumbnailHints",
            "wantsShellThumbnail?request.thumbnailPixels:0u",
            "shellVisual.thumbnailBgra",
            "!folder&&!path.empty()&&!request.shellProviderRoot",
        ):
            self.assertIn(token,worker)
        for token in (
            "folder.empty()&&snapshot.folder.valid()",
            "shellParsingNames.push_back(shellProviderRoot?",
            "request.shellProviderRoot=shellProviderRoot",
            "request.shellParsingNames=std::move(shellParsingNames)",
        ):
            self.assertIn(token,main)
        for token in (
            "PROC_THREAD_ATTRIBUTE_HANDLE_LIST",
            "JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE",
            "JOB_OBJECT_LIMIT_ACTIVE_PROCESS",
            'L"FlyShellIsolationHelper.exe"',
            '" --shell-item-visuals"',
            "TerminateJobObject",
        ):
            self.assertIn(token,assoc)
        for token in (
            'L"--shell-item-visuals"',
            "SHParseDisplayName(",
            "SHGFI_PIDL|SHGFI_TYPENAME|SHGFI_ICON",
        ):
            self.assertIn(token,helper)
        for token in (
            "kMaxItems=1200",
            "kMaxNameUnits=4096",
            "kMaxBodyBytes=8u*1024u*1024u",
            "kMaxLabelUnits=80",
            "kMaxThumbnailItems=4",
            "kWantThumbnail=1u",
        ):
            self.assertIn(token,wire)
        self.assertNotIn("IShellItemImageFactory",assoc)

    def test_mainwindow_keeps_live_state_acceptance_and_project_compiles_owner(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        project=read("app/winui/flyExplorer.project-template.xml")
        self.assertIn("mFileDetails.start(",main)
        self.assertIn("ActiveWindowTab().fileLists[side].accepts(",main)
        self.assertIn("pane.routeIds[tab]!=route",main)
        self.assertIn("pane.tabs[tab].snapshot().children.size()!=count",main)
        self.assertIn('<ClInclude Include="file_detail_controller.h" />',project)
        self.assertIn('<ClCompile Include="file_detail_controller.cpp">',project)

    def test_file_list_cache_has_one_current_owner_per_window_tab(self):
        state=read("app/winui/file_list_state.h")
        owner=read("app/winui/window_tab_state.h")
        main=read("app/winui/MainWindow.xaml.cpp")
        for token in ("sortMode","metadata","details","renderedLogical","renderedPaths",
                      "indexedNameProjection","epoch","invalidate()","isCurrent(","accepts("):
            self.assertIn(token,state)
        self.assertIn("std::array<fxfile::previewlist::PaneState,2> fileLists",owner)
        self.assertIn("listState.begin(route,tab)",main)
        self.assertIn("listState.isCurrent(",main)

if __name__=="__main__":
    unittest.main()
