"""Sortable metadata is independent from Shell visual/detail work."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

def read(path):
    return (ROOT/path).read_text(encoding="utf-8")

class FileMetadataControllerContract(unittest.TestCase):
    def test_metadata_controller_owns_bounded_worker_lifecycle(self):
        header=read("app/winui/file_metadata_controller.h")
        impl=read("app/winui/file_metadata_controller.cpp")
        main_h=read("app/winui/MainWindow.xaml.h")
        for token in (
            "class FileMetadataController final",
            "void cancel(int side) noexcept",
            "void prepareForClose() noexcept",
            "std::vector<fxfile::previewlist::FileMetadata> metadata",
        ):
            self.assertIn(token,header)
        self.assertNotIn("Microsoft::UI::Xaml",header)
        self.assertNotIn("DispatcherQueue",header)
        self.assertIn("kMaxCompleteModelEntries",impl)
        self.assertIn("GetFileAttributesExW",impl)
        self.assertIn("entry.typeKey=typeKey",impl)
        self.assertIn("entry.sizeKnown=true",impl)
        self.assertIn("entry.modified=modified",impl)
        self.assertIn("entry.dateKnown=modified!=0",impl)
        self.assertNotIn('GetDateFormatEx(L"ko-KR"',impl)
        self.assertNotIn('GetTimeFormatEx(L"ko-KR"',impl)
        self.assertNotIn("queryVisuals(",impl)
        self.assertNotIn("thumbnail::query(",impl)
        self.assertIn("FileMetadataController mFileMetadata",main_h)

    def test_file_info_keeps_unknown_date_when_conversion_returns_empty(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("app/winui/MainWindow.xaml.cpp")
        card=main.split("void MainWindow::UpdateFileInfoPane()",1)[1].split(
            "void MainWindow::UpdateFooterSummary()",1)[0]
        defaults=card[card.index('        FileInfoSize().Text(folder?L'):card.index(
            '        // Cache-only presentation:')]
        start=card.index("        if(metadataReady){")
        end=card.index("        if(residentReady&&",start)
        fixture=r'''
#include <cstddef>
#include <iostream>
#include <string>
using hstring=std::wstring;
struct Field { std::wstring value; void Text(std::wstring text){value=text;} };
struct Metadata { bool sizeKnown=true,dateKnown=true; std::wstring bytesLabel=L"42 B",dateLabel; };
struct Card {
    Field size,modified;
    Field& FileInfoSize(){return size;}
    Field& FileInfoModified(){return modified;}
    void update(bool folder,bool metadataReady,Metadata entry){
        const struct {Metadata metadata[1];} state{{entry}};
        const std::size_t metadataIndex=0;
        PRESENTATION
    }
};
int main(){
    Card card;
    Metadata entry;
    card.update(false,true,entry);
    const bool invalid=card.modified.value==L"정보 없음" && card.size.value==L"42 B";
    entry.dateLabel=L"2026-12-04 14:00";
    card.update(false,true,entry);
    const bool valid=card.modified.value==entry.dateLabel;
    card.update(true,true,entry);
    const bool folder=card.modified.value==entry.dateLabel && card.size.value==L"폴더";
    card.update(false,false,entry);
    const bool pending=card.modified.value==L"정보 없음" && card.size.value==L"정보 없음";
    std::cout<<(invalid?"PASS ":"FAIL ")<<"invalid_format_keeps_explicit_placeholder\n"
             <<(valid?"PASS ":"FAIL ")<<"valid_timestamp_still_shown\n"
             <<(folder?"PASS ":"FAIL ")<<"folder_date_and_size_preserved\n"
             <<(pending?"PASS ":"FAIL ")<<"pending_card_clears_previous_fields\n";
    return !(invalid&&valid&&folder&&pending);
}
'''.replace("PRESENTATION",defaults+card[start:end])
        with tempfile.TemporaryDirectory(prefix="fly-info-date-") as tmp:
            root=Path(tmp)
            cpp=root/"probe.cpp"
            cpp.write_text(fixture,encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                  text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),4,result.stdout)

    def test_failed_metadata_sort_does_not_publish_over_a_new_name_sort(self):
        ui=(ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        callback=ui.split("void MainWindow::ScheduleFileMetadata",1)[1].split(
            "void MainWindow::ScheduleFileDetails",1)[0]
        self.assertIn("const bool requestedForMetadataSort=listState.sortMode>1;",callback)
        self.assertIn("[weak,requestedForMetadataSort]",callback)
        failure=callback.split("if(completed.error!=ERROR_SUCCESS)",1)[1].split(
            "state.metadata=std::move(completed.metadata);",1)[0]
        self.assertLess(failure.index("state.invalidateMetadata();"),failure.index("ui->FillFiles(side);"))
        self.assertLess(failure.index("ui->UpdateFileInfoPane();"),
                        failure.index("if(requestedForMetadataSort&&!indexedComplete&&state.sortMode<=1)return;"))
        self.assertLess(failure.index("if(requestedForMetadataSort&&!indexedComplete&&state.sortMode<=1)return;"),
                        failure.index("ui->StatusText().Text(indexedComplete?"))

    def test_indexed_local_metadata_budget_fails_closed(self):
        header=read("app/winui/file_metadata_controller.h")
        cpp=read("app/winui/file_metadata_controller.cpp")
        for token in (
            "kMaxIndexedMetadataEntries=25000",
            "kMaxIndexedMetadataPathUnits=12*1024*1024",
            "requireCompleteIndex=false",
        ):
            self.assertIn(token,header)
        self.assertIn("request.isolatedNetwork&&request.requireCompleteIndex",cpp)
        self.assertIn("path.size()>kMaxIndexedMetadataPathUnits-units",cpp)
        self.assertIn("if(requireCompleteIndex)return ERROR_INVALID_DATA;",cpp)
        self.assertIn("if(requireCompleteIndex&&!metadata[i].dateKnown)",cpp)

    def test_metadata_and_visual_cache_identity_are_separate(self):
        state=read("app/winui/file_list_state.h")
        for token in (
            "struct FileMetadata final",
            "std::wstring typeKey",
            "std::vector<FileMetadata> metadata",
            "beginMetadata(",
            "metadataCurrent(",
            "acceptsMetadata(",
            "invalidateMetadata()",
            "invalidateDetails()",
        ):
            self.assertIn(token,state)
        detail=state[state.index("struct FileDetail final"):
                     state.index("struct PaneState final")]
        self.assertNotIn("bytesLabel",detail)
        self.assertNotIn("dateLabel",detail)
        self.assertNotIn("sizeKnown",detail)
        self.assertNotIn("dateKnown",detail)

    def test_metadata_completion_releases_only_owned_rejected_ticket(self):
        source=read("app/winui/MainWindow.xaml.cpp")
        delivery=source.split("void MainWindow::ScheduleFileMetadata(",1)[1].split(
            "void MainWindow::ScheduleFileDetails(",1)[0]
        self.assertLess(delivery.index("if(!current.acceptsMetadata(ticket,route,tab))return;"),
                        delivery.index("if(pane.pending[tab]){"))
        for reject in ("if(pane.pending[tab]){",
                       "if(!indexedComplete&&!residentComplete){"):
            branch=delivery.split(reject,1)[1].split("}",1)[0]
            self.assertIn("current.invalidateMetadata();",branch)
            self.assertIn("return;",branch)

    def test_retained_folder_can_restart_metadata_after_navigation_settles(self):
        source=read("app/winui/MainWindow.xaml.cpp")
        navigation=source.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        no_change=navigation.split("if(completed.kind==Kind::NoChange){",1)[1].split(
            "if(completed.kind==Kind::Failed){",1)[0]
        failure=navigation.split("if(completed.kind==Kind::Failed){",1)[1].split(
            "if(completed.kind==Kind::Rejected){",1)[0]
        self.assertIn("if(!continuation)ScheduleFileMetadata(completed.side);",no_change)
        self.assertIn("if(completed.active&&!continuation){",failure)
        self.assertIn("ScheduleFileMetadata(completed.side);",failure)

    def test_metadata_settlement_repaints_only_the_selected_pane(self):
        ui=read("app/winui/MainWindow.xaml.cpp")
        part=ui.split("void MainWindow::ScheduleFileMetadata(",1)[1].split(
            "void MainWindow::ScheduleFileDetails(",1)[0]
        settle=part.split("auto& state=ui->ActiveWindowTab().fileLists[side];",1)[1]
        self.assertIn("ownsInfoPane=side==ui->ActiveWindowTab().model.activePane;",settle)
        self.assertEqual(settle.count("if(!ownsInfoPane)return;"),2)
        self.assertEqual(settle.count("ui->UpdateFileInfoPane();"),2)
        for branch in settle.split("ui->FillFiles(side);")[1:]:
            self.assertLess(branch.index("if(!ownsInfoPane)return;"),
                            branch.index("ui->UpdateFileInfoPane();"))
            self.assertLess(branch.index("ui->UpdateFileInfoPane();"),
                            branch.index("ui->StatusText().Text("))

    def test_metadata_sort_never_silently_falls_back_to_name_order(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        transfers=read("app/winui/m22_transfers.cpp")
        for token in (
            "ScheduleFileMetadata(int side,bool force)",
            "mFileMetadata.start(",
            "residentMetadataReady=state.metadataCurrent(",
            "indexedMetadataReady=",
            "if(mode<=1||metadataReady)",
            "state.metadata[lhs].typeKey",
            "state.metadata[lhs]",
            "state.metadata[rhs]",
            "ScheduleFileMetadata(completed.side)",
            "snapshot.residentEndOffset()!=snapshot.nextOffset",
        ):
            self.assertIn(token,main)
        self.assertIn("if(state.indexedMetadataSort){",transfers)
        self.assertIn("pane.routeIds[pane.active],pane.active,session.nameIndex().size()",transfers)
        self.assertIn("전체 메타데이터 인덱스로 정렬했습니다.",transfers)
        self.assertIn("if(selection>1)",transfers)
        self.assertIn("ScheduleFileMetadata(side)",transfers)
        self.assertIn("정렬을 위해 파일 메타데이터를 준비하는 중입니다.",transfers)
        self.assertIn("정렬을 위해 전체 폴더 항목을 불러오는 중입니다.",transfers)
        self.assertIn("beyondComplete&&selection>1",transfers)

    def test_sortable_metadata_and_visual_detail_have_separate_network_isolation(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        helper_start=main.index("bool SupportsSortableMetadataDrive")
        helper_end=main.index("std::filesystem::path StartFolder",helper_start)
        helper=main[helper_start:helper_end]
        metadata_start=main.index("void MainWindow::ScheduleFileMetadata")
        detail_start=main.index("void MainWindow::ScheduleFileDetails",metadata_start)
        metadata=main[metadata_start:detail_start]
        detail_end=main.index("void MainWindow::",detail_start+10)
        details=main[detail_start:detail_end]
        self.assertIn("driveType==DRIVE_FIXED||driveType==DRIVE_REMOVABLE||",helper)
        self.assertIn("driveType==DRIVE_REMOTE",helper)
        self.assertIn("shelltransfer::transferDriveRoot(folder,root)",metadata)
        self.assertIn("request.isolatedNetwork=isolatedNetwork",metadata)
        self.assertIn("driveType==DRIVE_REMOTE||mOwnedMetadataForceIsolated",metadata)
        # Visual type/icon/thumbnail work has its own 1,200-item lifecycle
        # and isolated removable/network path; it does not reuse metadata results.
        self.assertIn(
            "driveType==DRIVE_REMOVABLE||driveType==DRIVE_REMOTE||",details)
        self.assertIn(
            "mOwnedNetworkDetailForce||mOwnedRemovableDetailForce",details)
        self.assertIn("request.isolatedPathAccess=isolatedPathAccess",details)
        self.assertIn("request.folderHints=std::move(folderHints)",details)

    def test_network_metadata_uses_exact_owned_bounded_helper(self):
        header=read("app/winui/file_metadata_controller.h")
        impl=read("app/winui/file_metadata_controller.cpp")
        helper=read("app/winui/helper/FlyShellIsolationHelper.cpp")
        wire=read("src/base/file_metadata_wire.h")
        for token in (
            "bool isolatedNetwork=false",
            "collectNetworkMetadata(",
            "FlyShellIsolationHelper.exe",
            "--file-metadata",
            "PROC_THREAD_ATTRIBUTE_HANDLE_LIST",
            "JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE",
            "JOB_OBJECT_LIMIT_ACTIVE_PROCESS",
            "kNetworkMetadataInactivityMs=5000",
            "kNetworkMetadataCancelGraceMs=1200",
            "CreateEventW",
            "TerminateJobObject",
            "metadatawire::Record",
            "kMaxPathUnits=1024*1024",
        ):
            self.assertIn(token,header+impl+helper+wire)
        self.assertIn("GetFileAttributesExW",helper)
        self.assertIn("FILE_ATTRIBUTE_REPARSE_POINT",helper)
        self.assertIn(
            "request.count>fxfile::metadatawire::kMaxItems",helper)
        self.assertIn(
            "request.bodyBytes>fxfile::metadatawire::kMaxBodyBytes",helper)
        self.assertIn(
            "fxfile::metadatawire::checksum(body.data(),body.size())",helper)

    def test_owned_vm_sort_hook_is_double_gated_and_bounded(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        header=read("app/winui/MainWindow.xaml.h")
        for token in (
            "FLY_METADATA_SORT_OWNED_TEST",
            "FLY_METADATA_SORT_FORCE_ISOLATED_TEST",
            "mOwnedMetadataForceIsolated",
            "--metadata-sort-owned-mode",
            "mode==2||mode==3||mode==4",
            "RunOwnedMetadataSortTestIfReady()",
            "UpdateSort(mOwnedMetadataSortMode)",
            "mOwnedMetadataSortConsumed=true",
        ):
            self.assertIn(token,main)
        self.assertIn("int mOwnedMetadataSortMode=-1",header)
        self.assertIn("bool mOwnedMetadataSortConsumed=false",header)
        self.assertIn("bool mOwnedMetadataForceIsolated=false",header)

    def test_project_compiles_metadata_owner(self):
        project=read("app/winui/flyExplorer.project-template.xml")
        self.assertIn('<ClInclude Include="file_metadata_controller.h" />',project)
        self.assertIn('<ClCompile Include="file_metadata_controller.cpp">',project)
        self.assertIn('file_metadata_wire.h',project)

if __name__=="__main__":
    unittest.main()
