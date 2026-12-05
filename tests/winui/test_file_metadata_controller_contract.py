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
    def test_visible_route_switch_invalidates_only_previous_metadata_owner(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        fill=source.split("void MainWindow::FillFiles(int side)",1)[1]
        a=fill.index("        const bool changedRoute=")
        b=fill.index("            state.groupTabCache.switchTo(",a)
        transition=fill[a:b]
        fixture=r"""
#include "file_list_state.h"
using namespace fxfile::previewlist;
struct Pane {std::size_t active=0;};
struct Snapshot {std::wstring parsingName;};
void render(PaneState& state,std::uint64_t nextRoute,Pane pane,
            Snapshot snapshot={L"same"}){
""" + transition + r"""
  state.visibleRoute=nextRoute; state.visibleTab=pane.active;
 }
 state.renderedFolder=snapshot.parsingName;
}
int main(){
 PaneState state;
 state.visibleRoute=11;
 auto old=state.beginMetadata(11,0);
 state.metadata.resize(1);
 render(state,12,{1});
 render(state,11,{0});
 if(state.metadataCurrent(11,0,1)||state.acceptsMetadata(old,11,0))return 1;
 auto fresh=state.beginMetadata(12,1);
 state.metadata.resize(1);
 render(state,12,{1});
 if(!state.metadataCurrent(12,1,1)||!state.acceptsMetadata(fresh,12,1))return 2;
 render(state,12,{1});
 if(!state.acceptsMetadata(fresh,12,1))return 3;
 render(state,12,{0});
 if(state.acceptsMetadata(fresh,12,1))return 4;
 auto latest=state.beginMetadata(12,0);
 state.metadata.resize(1);
 render(state,12,{0},{L"same"});
 if(!state.metadataCurrent(12,0,1)||!state.acceptsMetadata(latest,12,0))return 5;
 render(state,12,{0},{L"moved"});
 if(state.metadataCurrent(12,0,1)||state.acceptsMetadata(latest,12,0))return 6;

}
"""
        with tempfile.TemporaryDirectory(prefix="fly-meta-route-") as temp:
            folder=Path(temp)
            unit,exe=folder/"probe.cpp",folder/"probe"
            unit.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                  "-I",str(ROOT/"app/winui"),str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,f"metadata owner case {run.returncode}")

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
        self.assertLess(failure.index("ui->UpdateFooterSummary();"),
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
        restart=no_change.split("if(!continuation){",1)[1].split("}",1)[0]
        self.assertIn("ScheduleFileMetadata(completed.side);",restart)
        self.assertIn("ScheduleFileDetails(completed.side);",restart)
        self.assertIn("if(completed.active&&!continuation){",failure)
        self.assertIn("ScheduleFileMetadata(completed.side);",failure)
        self.assertIn("ScheduleFileDetails(completed.side);",failure)

    def test_rejected_navigation_restarts_metadata_for_the_retained_folder(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("app/winui/MainWindow.xaml.cpp")
        navigation=main.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        start=navigation.index("if(completed.kind==Kind::Rejected){")
        end=navigation.index("if(completed.kind==Kind::Extended){",start)
        helper_start=navigation.index("auto showNavigationFailure=")
        helper_end=navigation.index("if(completed.kind==Kind::Failed){",helper_start)
        probe=r"""
#include <cassert>
#include <string>
enum class Kind { Rejected };
enum class Action { Open, Refresh };
using hstring=std::wstring;
constexpr int E_INVALIDARG=-1;
struct List{bool streamToComplete=true,indexToComplete=true;};
struct Tab{List fileLists[2];std::wstring fileOperationNotice;};
struct Window{
    Tab tab;
    int meta=-1,chrome=0,restores=0,preview=0,rows=0;
    std::wstring status=L"new status";
    Tab& ActiveWindowTab(){return tab;}
    Window& StatusText(){return *this;}
    void Text(std::wstring const& text){status=text;}
    void abandonIndexedMetadataPaging(int){}
    void FillFiles(int){++rows;}
    void UpdateFooterSummary(){}
    void UpdateNavigationChrome(){++chrome;}
    void ScheduleFileMetadata(int side){meta=side;}
    void ScheduleFileDetails(int){}
    void ResumeTextPreviewAfterNavigation(int){++preview;}
    struct Completion{Kind kind=Kind::Rejected;bool active;int side=1,request=11,hr=E_INVALIDARG;Action action=Action::Open;};
    void reject(bool active,bool continuation,bool pageStatusOwner,bool staleSearchPresentation,Action action=Action::Open){
        Completion completed{Kind::Rejected,active};
        completed.action=action;
        const auto continueRestore=[&]{++restores;};
""" + navigation[helper_start:helper_end] + navigation[start:end] + r"""
    }
};
int main(){
    Window front;front.reject(true,false,true,false);
    assert(front.meta==1 && front.chrome==1 && front.restores==1 && front.preview==1);
    assert(front.status.find(L"기존 폴더")!=std::wstring::npos);
    Window refresh;refresh.tab.fileOperationNotice=L"prior file operation";
    refresh.reject(true,false,true,false,Action::Refresh);
    assert(refresh.meta==1 && refresh.status.find(L"prior file operation")!=std::wstring::npos);
    Window back;back.reject(true,false,false,false);
    assert(back.meta==1 && back.status==L"new status" && back.preview==0);
    assert(back.chrome==1 && back.restores==1);
    Window stale;stale.reject(true,false,true,true);
    assert(stale.meta==1 && stale.status==L"new status");
    Window inactive;inactive.reject(false,false,false,false);
    assert(inactive.meta==-1 && inactive.chrome==0 && inactive.restores==1);
    Window pages;pages.reject(true,true,true,false);
    assert(pages.meta==-1 && pages.chrome==0 && pages.rows==1 && pages.restores==0);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-rejected-folder-metadata-") as directory:
            temp=Path(directory)
            fixture,exe=temp/"probe.cpp",temp/"probe.exe"
            fixture.write_text(probe,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                  str(fixture),"-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=temp,text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_metadata_settlement_repaints_only_the_selected_pane(self):
        ui=read("app/winui/MainWindow.xaml.cpp")
        part=ui.split("void MainWindow::ScheduleFileMetadata(",1)[1].split(
            "void MainWindow::ScheduleFileDetails(",1)[0]
        settle=part.split("auto& state=ui->ActiveWindowTab().fileLists[side];",1)[1]
        self.assertIn("ownsInfoPane=side==ui->ActiveWindowTab().model.activePane;",settle)
        self.assertEqual(settle.count("if(!ownsInfoPane)return;"),2)
        self.assertEqual(settle.count("ui->UpdateFooterSummary();"),2)
        for branch in settle.split("ui->FillFiles(side);")[1:]:
            self.assertLess(branch.index("if(!ownsInfoPane)return;"),
                            branch.index("ui->UpdateFooterSummary();"))
            self.assertLess(branch.index("ui->UpdateFooterSummary();"),
                            branch.index("ui->StatusText().Text("))

    def test_indexed_start_rejection_preserves_status_ownership(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        method=main.split("void MainWindow::ScheduleFileMetadata(",1)[1].split(
            "void MainWindow::ScheduleFileDetails(",1)[0]
        reject=method[method.index("if(!started){"):]
        self.assertIn("if(side!=ActiveWindowTab().model.activePane)return;",reject)
        self.assertLess(reject.index("FillFiles(side);"),
                        reject.index("if(side!=ActiveWindowTab().model.activePane)return;"))
        self.assertLess(reject.index("if(side!=ActiveWindowTab().model.activePane)return;"),
                        reject.index("StatusText().Text("))
        transfer=read("app/winui/m22_transfers.cpp")
        sort=transfer.split("void MainWindow::UpdateSort(",1)[1]
        branch=sort.split("}else if(state.indexedMetadataSort){",1)[1].split("}else{",1)[0]
        self.assertLess(branch.index("ScheduleFileMetadata(side);"),
                        branch.index("if(!state.indexedMetadataSort)return;"))
        self.assertLess(branch.index("if(!state.indexedMetadataSort)return;"),
                        branch.index("StatusText().Text("))

    def test_indexed_start_rejection_and_sort_caller_with_mocked_panes(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("app/winui/MainWindow.xaml.cpp")
        method=main.split("void MainWindow::ScheduleFileMetadata(",1)[1].split(
            "void MainWindow::ScheduleFileDetails(",1)[0]
        reject=method.split("if(!started){",1)[1].rsplit("}",1)[0]
        transfer=read("app/winui/m22_transfers.cpp")
        sort=transfer.split("void MainWindow::UpdateSort(",1)[1]
        caller=sort.split("}else if(state.indexedMetadataSort){",1)[1].split("}else{",1)[0]
        probe=r"""
#include <cassert>
#include <string>
#include <vector>
struct Model { int activePane{}; };
struct Tab { Model model; };
struct Pane { std::vector<int> routeIds{1}; int active{}; };
struct Session { std::vector<int> nameIndex() const { return {}; } };
struct State {
    bool indexedMetadataSort=true, indexedNameProjection=true, ready=false;
    int sortMode=4, invalidations=0;
    void invalidateMetadata() { ++invalidations; }
    bool metadataCurrent(int, int, std::size_t) const { return ready; }
};
struct Host {
    std::wstring status=L"active notice";
    int toolbarSort=4, filled=-1;
    bool startSucceeds=false;
    Tab tab;
    State lists[2];
    const Tab& ActiveWindowTab() const { return tab; }
    Host* fileBar() { return this; }
    Host& StatusText() { return *this; }
    void SetSortIndex(int value) { toolbarSort=value; }
    void FillFiles(int side) { filled=side; }
    void Text(wchar_t const* value) { status=value; }
    void ScheduleFileMetadata(int side, bool indexedMetadata=true) {
        auto& listState=lists[side];
        const bool started=startSucceeds;
        if(!started) {
#include "start-rejection.inc"
    }
    void doIndexedSort(int side) {
        auto& state=lists[side];
        Pane pane;
        Session session;
#include "sort-caller.inc"
    }
};
int main() {
    Host bg;
    bg.ScheduleFileMetadata(1);
    assert(bg.status==L"active notice" && bg.toolbarSort==4 && bg.filled==1);
    assert(bg.lists[1].invalidations==1 && bg.lists[1].sortMode==0);
    assert(!bg.lists[1].indexedMetadataSort && !bg.lists[1].indexedNameProjection);
    Host fg;
    fg.doIndexedSort(0);
    assert(fg.status.find(L"취소했습니다")!=std::wstring::npos && fg.toolbarSort==0);
    Host ordinary;
    ordinary.ScheduleFileMetadata(0,false);
    assert(ordinary.status==L"active notice" && ordinary.filled==-1 &&
           ordinary.lists[0].invalidations==1);
    Host waiting;
    waiting.startSucceeds=true;
    waiting.doIndexedSort(0);
    assert(waiting.status.find(L"준비합니다")!=std::wstring::npos);
    Host ready;
    ready.startSucceeds=true;
    ready.lists[0].ready=true;
    ready.doIndexedSort(0);
    assert(ready.status.find(L"정렬했습니다")!=std::wstring::npos);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-index-sort-rejection-") as directory:
            temp=Path(directory)
            (temp/"start-rejection.inc").write_text(reject,encoding="utf-8")
            (temp/"sort-caller.inc").write_text(caller,encoding="utf-8")
            fixture=temp/"probe.cpp"
            fixture.write_text(probe,encoding="utf-8")
            exe=temp/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20",str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=temp,capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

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
