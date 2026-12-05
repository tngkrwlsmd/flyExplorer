"""Model-level streaming contracts for large Shell folders."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
def read(path):
    return (ROOT/path).read_text(encoding="utf-8-sig")

class LargeFolderStreamingContracts(unittest.TestCase):
    def test_footer_does_not_mistake_indexed_prefix_for_complete_folder(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("app/winui/MainWindow.xaml.cpp")
        start=main.index("    void MainWindow::UpdateFooterSummary()")
        end=main.index("    void MainWindow::QueueSelectionPresentationUpdate()",start)
        fixture=Path(__file__).with_name("native_footer_folder_count.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-footer-count-") as tmp:
            root=Path(tmp)
            (root/"footer-count.inc").write_text(main[start:end],encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),22)

    def test_shell_empty_folder_accepts_nonzero_offset_without_an_enumerator(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=read("src/base/shell_navigation_core.cpp")
        start=source.index("HRESULT enumeratePage(")
        end=source.index("HRESULT enumerate(",start)
        fixture=Path(__file__).with_name("native_shell_empty_page.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-empty-shell-page-") as tmp:
            root=Path(tmp)
            (root/"enumerate-page.inc").write_text(source[start:end],encoding="utf-8")
            exe=root/"probe"
            result=subprocess.run([compiler,"-std=c++17","-fsanitize=undefined",
                                   "-fno-sanitize-recover=undefined","-I",str(root),
                                   str(fixture),"-o",str(exe)],capture_output=True,
                                  text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),6)

    def test_background_page_still_settles_without_overwriting_the_active_status(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("app/winui/MainWindow.xaml.cpp")
        queue=main[main.index("    bool MainWindow::QueueNextFolderPage("):
                   main.index("    void MainWindow::UpdateWatch(")]
        start=main.index("        const bool pageStatusOwner=")
        terminal=main[start:main.index(
            "        if(completed.kind==Kind::Applied&&completed.active&&",start)]
        fixture=Path(__file__).with_name("native_folder_page_status.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-page-status-") as tmp:
            root=Path(tmp)
            (root/"folder-page-queue.inc").write_text(queue,encoding="utf-8")
            (root/"folder-page-terminal.inc").write_text(terminal,encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),29)

    def test_global_stream_queues_before_rebuilding_rows_but_settles_failures(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        extended=main[main.index("if(completed.kind==Kind::Extended){"):
                      main.index("if(completed.kind==Kind::Applied&&completed.active&&")]
        chain=extended.index("if(state.streamToComplete&&incomplete){")
        render=extended.index("FillFiles(completed.side);")
        self.assertLess(extended.index("ClearFileDetails(completed.side);"),chain)
        self.assertLess(chain,render)
        early=extended[chain:render]
        self.assertIn("if(QueueNextFolderPage(completed.side,true))return;",early)
        self.assertIn("if(state.fullModelLimitReached)return;",early)
        self.assertIn("state.streamToComplete=false;",early)
        self.assertIn("state.indexToComplete=false;",early)
        self.assertIn("if(!incomplete){",early)
        self.assertIn("UpdateSelectionChrome();",extended[render:])
        self.assertIn("UpdateFooterSummary();",extended[render:])

    def test_supervisor_returns_one_page_not_aggregated_snapshot(self):
        h=read("src/base/shell_isolated_supervisor.h")
        cpp=read("src/base/shell_isolated_supervisor.cpp")
        self.assertIn("submitPage(",h)
        self.assertIn("std::uint32_t pageOffset=0",h)
        self.assertIn("item.pageOffset,item.pageLimit",cpp)
        self.assertNotIn("Snapshot aggregate",cpp)
        self.assertNotIn("aggregate.children",cpp)

    def test_session_supports_bounded_bidirectional_resident_window(self):
        h=read("src/base/shell_navigation_core.h")
        cpp=read("src/base/shell_navigation_core.cpp")
        self.assertIn("kResidentWindowEntries=2048",h)
        self.assertIn("residentEndOffset() const noexcept",h)
        self.assertIn("prependPage(Snapshot&& page,std::size_t expectedEnd)",h)
        self.assertIn("trimResidentFront(std::size_t maximum)",h)
        self.assertIn("trimResidentBack(std::size_t maximum)",h)
        self.assertIn("current_.residentEndOffset()!=expectedOffset",cpp)
        self.assertIn("expectedOffset>current_.nextOffset",cpp)
        self.assertIn("const bool advancesFrontier=expectedOffset==current_.nextOffset",cpp)
        self.assertIn("page.nextOffset!=expectedEnd",cpp)
        self.assertIn("current_.baseOffset=page.baseOffset",cpp)

    def test_controller_pages_forward_rehydrates_and_pages_backward(self):
        h=read("app/winui/shell_navigation_controller.h")
        cpp=read("app/winui/shell_navigation_controller.cpp")
        self.assertIn("PageDirection",h)
        self.assertIn("submitNextPage(",h+cpp)
        self.assertIn("submitPreviousPage(",h+cpp)
        self.assertIn("snapshot.residentEndOffset()",cpp)
        self.assertIn("snapshot.nextOffset-residentEnd",cpp)
        self.assertIn("snapshot.baseOffset-offset",cpp)
        self.assertIn("supervisor_->submitPage(",cpp)
        self.assertIn("result.pageLimit",cpp)
        self.assertIn("session.prependPage(",cpp)
        self.assertIn("PageDirection::Backward",cpp)
        self.assertIn("model.markPending(side,pane.active,id,true)",cpp)
        self.assertIn("kMaxBrowseEntries",cpp)
        self.assertIn("ceiling-residentEnd",cpp)

    def test_ui_row_identity_is_logical_not_resident_vector_index(self):
        core=read("src/base/shell_navigation_core.h")
        state=read("app/winui/file_list_state.h")
        main=read("app/winui/MainWindow.xaml.cpp")
        consumers=[
            main,
            read("app/winui/m21_commands.cpp"),
            read("app/winui/m22_transfers.cpp"),
            read("app/winui/m23_drag.cpp"),
        ]
        self.assertIn("logicalIndex(std::size_t resident)",core)
        self.assertIn("residentIndex(std::uint64_t logical",core)
        self.assertIn("std::size_t renderedBaseOffset=0",state)
        self.assertIn("std::vector<std::uint64_t> renderedLogical",state)
        self.assertIn("snapshot.logicalIndex(index)",main)
        self.assertIn("renderedState.renderedLogical",main)
        for source in consumers:
            self.assertNotIn("unbox_value<uint32_t>(row.Tag())",source)
            self.assertNotIn("unbox_value<uint32_t>(entry.Tag())",source)
        self.assertGreaterEqual(
            sum("indexedItem(" in source for source in consumers),
            4,
        )

    def test_session_retains_lightweight_name_index_beyond_resident_window(self):
        core=read("src/base/shell_navigation_core.h")
        cpp=read("src/base/shell_navigation_core.cpp")
        main=read("app/winui/MainWindow.xaml.cpp")
        state=read("app/winui/file_list_state.h")
        self.assertIn("struct IndexedItem final",core)
        self.assertIn("std::vector<IndexedItem> nameIndex_",core)
        self.assertIn("indexedFrontier() const noexcept",core)
        self.assertIn("mergeIndexPage(Snapshot const& page)",core+cpp)
        self.assertIn("page.baseOffset>nameIndex_.size()",cpp)
        self.assertIn("state.indexedNameProjection",main)
        self.assertIn("state.indexToComplete",main)
        self.assertIn("session.nameIndex()",main)
        self.assertIn("state.indexedNameProjection&&!state.indexToComplete&&",main)
        self.assertIn("(mode<=1||indexedMetadataReady)",main)
        self.assertIn("session.indexedFrontier()==snapshot.nextOffset",main)
        self.assertIn("state.indexedNameSort=state.sortMode<=1",main)
        self.assertIn("const bool indexedComplete=",main)
        self.assertIn("bool indexedNameSort=false",state)
        self.assertIn("bool indexedMetadataSort=false",state)
        self.assertIn("kMaxIndexedMetadataEntries",main)
        self.assertIn("const bool metadataLookahead=",main)
        self.assertIn("state.indexToComplete&&state.indexedMetadataSort",main)
        self.assertIn("kMaxIndexedMetadataEntries+1",main)
        self.assertIn("snapshot.nextOffset>limit",main)
        self.assertIn("snapshot.nextOffset==limit&&snapshot.truncated&&",main)
        self.assertIn("const bool indexedMetadataReady=",main)
        self.assertIn("requireCompleteIndex=indexedMetadata",main)

    def test_refetched_index_page_checks_all_existing_paths_before_writes(self):
        source=read("src/base/shell_navigation_core.cpp")
        merge=source.split("HRESULT Session::mergeIndexPage(",1)[1].split(
            "void Session::replaceCurrent(",1)[0]
        check=merge.index("if(indexed!=returned)")
        self.assertLess(merge.index("page.baseOffset>nameIndex_.size()"),
                        merge.index("nameIndex_.size()-page.baseOffset"))
        self.assertLess(check,merge.index("nameIndex_.resize("))
        self.assertLess(check,merge.index("nameIndex_[page.baseOffset+i]=IndexedItem"))
        self.assertIn("return HRESULT_FROM_WIN32(ERROR_INVALID_STATE);",merge[check:])

    def test_index_rejects_duplicate_filesystem_paths(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=read("src/base/shell_navigation_core.cpp")
        start=source.index("std::vector<IndexedItem> Session::buildIndex(")
        end=source.index("void Session::replaceCurrent(",start)
        fixture=r"""
#include <algorithm>
#include <cassert>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_set>
#include <vector>
using HRESULT=int;
constexpr auto S_OK=0,E_OUTOFMEMORY=-1,E_FAIL=-2,ERROR_INVALID_DATA=-3,ERROR_INVALID_STATE=-4;
constexpr HRESULT HRESULT_FROM_WIN32(int value){return value;}
struct IndexedItem{
    std::wstring label,parsingName;
    bool attributes=true;
    bool isFileSystem()const{return attributes;}
};
struct Snapshot{
    std::size_t baseOffset,nextOffset;
    std::vector<IndexedItem> children;
};
struct Session{
    std::vector<IndexedItem> nameIndex_;
    static std::vector<IndexedItem> buildIndex(Snapshot const&);
    HRESULT mergeIndexPage(Snapshot const&) noexcept;
};
""" + source[start:end] + r"""
int main(){
    const auto initial=Session::buildIndex({0,4,{
        {L"lower",L"C:/owned/a"},{L"upper",L"C:/owned/A"},
        {L"virtual",L"shell:virtual",false},{L"virtual",L"shell:virtual",false}}});
    assert(initial.size()==4);
    bool rejected=false;
    try{
        (void)Session::buildIndex({0,2,{{L"old",L"C:/owned/a"},{L"dup",L"C:/owned/a"}}});
    }catch(std::invalid_argument const&){rejected=true;}
    assert(rejected && "a duplicate in the initial snapshot cannot seed the index");
    Session model;
    constexpr std::size_t limit=20500;
    for(std::size_t base=0;base<limit;){
        Snapshot page{base,(std::min)(base+1024,limit),{}};
        for(auto i=base;i<page.nextOffset;++i){
            const auto path=L"C:/owned/item"+std::to_wstring(i);
            page.children.push_back({path,path});
        }
        assert(model.mergeIndexPage(page)==S_OK);
        base=page.nextOffset;
    }
    const auto exact=model.nameIndex_[1023].parsingName;
    assert(model.mergeIndexPage({limit,limit+1,{{L"old",exact}}})==ERROR_INVALID_STATE);
    assert(model.nameIndex_.size()==limit&&model.nameIndex_[1023].label==exact);
    assert(model.mergeIndexPage({limit,limit+2,{{L"n",L"C:/owned/new"},{L"n",L"C:/owned/new"}}})==ERROR_INVALID_STATE);
    assert(model.nameIndex_.size()==limit);
    assert(model.mergeIndexPage({limit,limit+2,{{L"n",L"C:/owned/new"},{L"N",L"C:/owned/New"}}})==S_OK);
    assert(model.mergeIndexPage({1023,1024,{{L"new label",exact}}})==S_OK);
    assert(model.nameIndex_[1023].label==L"new label");
    assert(model.mergeIndexPage({1023,1024,{{L"conflict",L"C:/owned/other"}}})==ERROR_INVALID_STATE);
    assert(model.nameIndex_[1023].label==L"new label");
    assert(model.mergeIndexPage({limit+2,limit+4,{{L"v",L"shell:virtual",false},
                                                {L"v",L"shell:virtual",false}}})==S_OK);
    assert(model.nameIndex_.size()==limit+4);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-page-identity-") as directory:
            temp=Path(directory)
            unit,exe=temp/"probe.cpp",temp/"probe.exe"
            unit.write_text(fixture,encoding="utf-8")
            # The isolated Shell helper builds this production file as C++17.
            build=subprocess.run([compiler,"-std=c++17","-Wall","-Wextra","-Werror",
                                  str(unit),"-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=temp,text=True,capture_output=True,timeout=12)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_ui_browses_window_and_rebuilds_complete_model_for_sort_filter(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        ui=read("app/winui/MainWindow.xaml")
        state=read("app/winui/file_list_state.h")
        transfers=read("app/winui/m22_transfers.cpp")
        self.assertIn("bool streamToComplete=false",state)
        self.assertIn("LeftLoadPreviousButton",ui)
        self.assertIn("RightLoadPreviousButton",ui)
        self.assertIn("OnLoadPreviousFiles",ui+main)
        self.assertIn("trimResidentFront(",main)
        self.assertIn("trimResidentBack(",main)
        self.assertIn("submitPreviousPage(",main)
        self.assertIn("snapshot.residentEndOffset()<snapshot.nextOffset",main)
        self.assertIn("snapshot.baseOffset",transfers)
        self.assertIn("QueueNextFolderPage(side,true)",transfers)
        self.assertIn("state.filenameFilter.empty()&&mode==0",main)
        # F05 grouped lists count actual file rows, not disclosure headings.
        # Ungrouped sequential browsing still includes the resident base offset.
        self.assertIn("const auto shown=grouped?groupPage.visibleFileRows:",main)
        self.assertIn("sequential?snapshot.baseOffset+",main)
        self.assertIn("(std::min)(order.size(),state.visibleCount)",main)
        self.assertIn("const auto total=grouped?groupPage.totalFileRows:",main)
        self.assertIn("kMaxCompleteModelEntries",main)
        self.assertIn("kMaxBrowseEntries",main)
        self.assertIn("fullModelLimitReached",main)

    def test_owned_gui_covers_browse_over_complete_model_ceiling(self):
        gui=read("tests/winui/test_large_owned_folder_gui.py")
        for marker in (
            "20500",
            "--browse-over-complete-model",
            "OWNED_LARGE_BROWSE_OVER_20000",
            "OWNED_LARGE_OVER_20K_NAME_SORT_INDEXED",
            "OWNED_LARGE_OVER_20K_NAME_FILTER_INDEXED",
            "OWNED_LARGE_OVER_20K_SIZE_SORT_INDEXED",
            "OWNED_LARGE_OVER_20K_DATE_SORT_INDEXED",
            "OWNED_LARGE_OVER_20K_TYPE_SORT_INDEXED",
            "large-name-index-over-20k-after.png",
            "OWNED_LARGE_25000_EXACT_LIMIT_SORT_PASS",
            "OWNED_LARGE_25001_METADATA_SORT_REFUSED",
            "OWNED_LARGE_25001_NO_PARTIAL_SORT",
            "OWNED_LARGE_BOUNDARY_SAMPLED_RSS_MIB",
            "--indexed-metadata-fault",
            "OWNED_METADATA_REPARSE_FAULT_CANCELLED_SORT",
            "OWNED_METADATA_REPARSE_NO_PARTIAL_RESULT",
            "OWNED_METADATA_SORT_IMMEDIATE_CLOSE_EXIT_ZERO",
            "OWNED_METADATA_CLOSE_NO_FILE_MUTATION",
        ):
            self.assertIn(marker,gui)

    def test_real_owned_gui_proves_initial_1024_then_global_8000(self):
        gui=read("tests/winui/test_large_owned_folder_gui.py")
        for marker in (
            "160/1024+",
            "OWNED_LARGE_MODEL_STREAMING_INITIAL_1024",
            "OWNED_LARGE_MODEL_STREAMING_SORT_COMPLETES_8000",
            "bench-{args.items-1:04d}.txt",
        ):
            self.assertIn(marker,gui)

    def test_owned_large_folder_fixture_is_bounded_and_never_mutates_global_clipboard(self):
        gui=read("tests/winui/test_large_owned_folder_gui.py")
        for token in ("choices=(1100,2300,5000,8000,20500,25000,25001)",
                      "range(args.items)","LEGACY_PRESENT_SETTINGS_UNCHANGED",
                      'auto_id="SortPicker"'):
            self.assertIn(token,gui)
        self.assertNotIn("EmptyClipboard(",gui)

    def test_metadata_lookahead_checks_overflow_before_final_eof(self):
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        extended=source.split("if(completed.kind==Kind::Extended){",1)[1]
        segment=extended.split("auto const& snapshot=session.snapshot();",1)[1].split(
            "                FillFiles(completed.side);",1)[0]
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        text=r"""
#include <cstddef>
namespace fxfile::previewmetadata {
constexpr std::size_t kMaxIndexedMetadataEntries=25000;
}
struct Snapshot {
    std::size_t nextOffset=0,baseOffset=0;
    bool truncated=false;
    std::size_t residentEndOffset() const {return nextOffset;}
};
struct State {
    bool streamToComplete=true,indexToComplete=true;
    bool fullModelLimitReached=false,indexedMetadataSort=true;
};
struct Outcome {int queueCalls=0,metadataCalls=0;};
void settled(Snapshot const& snapshot,State& state,Outcome& marker) {
    struct { int side=0; } completed;
    auto ClearFileDetails=[](int){};
    auto QueueNextFolderPage=[&](int,bool) {
        ++marker.queueCalls;
        if(snapshot.nextOffset>25000) {
            state.fullModelLimitReached=true;
            state.streamToComplete=false;
            state.indexToComplete=false;
            return false;
        }
        return true;
    };
    auto ScheduleFileMetadata=[&](int){++marker.metadataCalls;};
    auto ScheduleFileDetails=[](int){};
"""+segment+r"""
}
int main(){
    State full;Outcome a;
    settled({25001,0,false},full,a);
    if(a.queueCalls!=1||a.metadataCalls||!full.fullModelLimitReached)return 1;
    State exact;Outcome b;
    settled({25000,0,false},exact,b);
    if(b.queueCalls||b.metadataCalls!=1||exact.fullModelLimitReached)return 2;
    State wantsMore;Outcome c;
    settled({25000,0,true},wantsMore,c);
    if(c.queueCalls!=1||c.metadataCalls||wantsMore.fullModelLimitReached)return 3;
    State ordinary;ordinary.indexedMetadataSort=false;Outcome d;
    settled({25001,0,false},ordinary,d);
    if(d.queueCalls||d.metadataCalls!=1||ordinary.fullModelLimitReached)return 4;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-sort-lookahead-") as directory:
            cpp=Path(directory)/"lookahead.cpp"
            exe=Path(directory)/("lookahead.exe" if os.name=="nt" else "lookahead")
            cpp.write_text(text,encoding="utf-8")
            compiled=subprocess.run([compiler,"-std=c++17","-Wall","-Wextra","-Werror",
                                     str(cpp),"-o",str(exe)],capture_output=True,text=True,timeout=30)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=5)
            self.assertEqual(run.returncode,0,f"unexpected completion class: {run.returncode}")


    def test_interrupted_indexed_metadata_pages_restore_resident_rows(self):
        window=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        result=window.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        fallback=result.split("auto abandonIndexedMetadataPaging=",1)[1].split(
            "if(completed.kind==Kind::NoChange)",1)[0]
        for part in ("!state.indexToComplete||!state.indexedMetadataSort",
                     "state.indexedMetadataSort=false;",
                     "state.indexedNameProjection=false;",
                     "state.invalidateMetadata();",
                     "state.sortMode=0;"):
            self.assertIn(part,fallback)
        self.assertNotIn("filenameFilter.clear()",fallback)
        for key in ("if(completed.kind==Kind::Failed)",
                    "if(completed.kind==Kind::Rejected)"):
            branch=result.split(key,1)[1].split("state.indexToComplete=false;",1)[0]
            self.assertIn("abandonIndexedMetadataPaging(completed.side);",branch)

    def test_interrupted_indexed_sort_updates_only_affected_header_and_picker(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        window=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        body=window.split("auto abandonIndexedMetadataPaging=",1)[1].split(
            "if(completed.kind==Kind::NoChange)",1)[0]
        fixture=r"""
#include <array>
#include <cassert>
struct List {
    bool indexToComplete=true,indexedMetadataSort=true,indexedNameProjection=true,
        indexedNameSort=false,invalidated=false;
    int sortMode=6;
    void invalidateMetadata(){invalidated=true;}
};
struct Tab { std::array<List,2> fileLists; struct { int activePane=0; } model; };
struct Window {
    Tab tab;
    std::array<int,2> headers{6,6};
    int picker=6;
    Window* fileBar(){return this;}
    Tab& ActiveWindowTab(){return tab;}
    void SetSortIndex(int index){picker=index;}
    void UpdateSortPresentation(int side){headers[side]=tab.fileLists[side].sortMode;}
    void abandon(int side);
};
void Window::abandon(int side){
    auto abandonIndexedMetadataPaging=BODY
    abandonIndexedMetadataPaging(side);
}
int main(){
    Window active;
    active.abandon(0);
    assert(active.tab.fileLists[0].invalidated);
    assert(active.headers[0]==0 && active.picker==0 && active.headers[1]==6);
    Window background;
    background.abandon(1);
    assert(background.headers[1]==0 && background.picker==6 && background.headers[0]==6);
    Window unaffected;
    unaffected.tab.fileLists[0].indexToComplete=false;
    unaffected.abandon(0);
    assert(!unaffected.tab.fileLists[0].invalidated && unaffected.headers[0]==6 &&
           unaffected.picker==6);
}
""".replace("BODY",body)
        with tempfile.TemporaryDirectory(prefix="fly-sort-paging-header-") as directory:
            cpp=Path(directory)/"probe.cpp"
            exe=Path(directory)/"probe.exe"
            cpp.write_text(fixture,encoding="utf-8")
            compiled=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                    capture_output=True,text=True,timeout=30)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=5)
            self.assertEqual(run.returncode,0,run.stderr)


if __name__=="__main__":
    unittest.main()
