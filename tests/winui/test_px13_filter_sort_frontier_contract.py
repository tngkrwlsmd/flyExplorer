"""PX13 filtered sort: stable subsequence equivalence, no GUI timing claims."""
from functools import cmp_to_key
from pathlib import Path
import os
import random
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


def compare(a,b,mode):
    # The model deliberately uses ordinary casefold names, not the OS's
    # CompareStringOrdinal collation. This checks stable-filter ordering only.
    if a["folder"]!=b["folder"]:
        return -1 if a["folder"] else 1
    if mode in (4,5):
        x,y=a["type"],b["type"]
        if x!=y:
            return (-1 if x<y else 1)*(1 if mode==4 else -1)
    if mode in (2,6,3,7):
        field="size" if mode in (2,6) else "date"
        x,y=a[field],b[field]
        if (x is None)!=(y is None):
            return 1 if x is None else -1
        if x is not None and x!=y:
            return (-1 if x<y else 1)*(1 if mode in (6,7) else -1)
    if a["name"]!=b["name"]:
        return (-1 if a["name"]<b["name"] else 1)*(-1 if mode==1 else 1)
    return 0


class FilterSortFrontier(unittest.TestCase):
    def test_workspace_restores_each_filter_before_rendering(self):
        main=(ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        apply=main.split("void MainWindow::ApplyActiveWindowTab(",1)[1].split(
            "bool MainWindow::CreateWindowTab(",1)[0]
        self.assertLess(apply.index("LeftNameFilterBox():RightNameFilterBox()"),apply.index("Refresh(status)"))
        self.assertIn("for(int side=0;side<2;++side)",apply)
        self.assertIn("hstring(state.fileLists[side].filenameFilter)",apply)
        self.assertIn("if(box.Text()!=filter)box.Text(filter);",apply)
        changed=main.split("void MainWindow::OnNameFilterChanged(",1)[1].split(
            "void MainWindow::OnLoadMoreFiles(",1)[0]
        self.assertLess(changed.index("if(state.filenameFilter==text)return;"),
                        changed.index("state.filenameFilter=std::move(text);"))

    def test_filter_changes_preserve_projection_and_pane_status(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        start=src.index("void MainWindow::OnNameFilterChanged(")
        end=src.index("void MainWindow::OnLoadMoreFiles(",start)
        fixture=r"""
#include <string>
#include <utility>

namespace Microsoft::UI::Xaml::Controls { struct TextChangedEventArgs {}; }
namespace fxfile {
namespace filterrules { struct Store { static constexpr auto kMaxMasks=260U; }; }
namespace isolation { static constexpr auto kMaxCompleteModelEntries=100U; }
namespace previewmetadata { static constexpr auto kMaxIndexedMetadataEntries=25000U; }
}
struct TextBox {
    bool valid=true;
    std::wstring name=L"LeftNameFilterBox",text=L"*.txt";
    explicit operator bool() const{return valid;}
    auto const& Name() const{return name;}
    auto const& Text() const{return text;}
};
struct IInspectable { TextBox box; template<class T> T try_as() const{return box;} };
struct Snapshot { unsigned nextOffset=120,resident=120,baseOffset=0; bool truncated=false;
    unsigned residentEndOffset()const{return resident;} };
struct Session {
    Snapshot data; unsigned indexed=120;
    auto const& snapshot()const{return data;}
    auto indexedFrontier()const{return indexed;}
};
struct Tab {
    struct Pane { unsigned active=0; Session tabs[1]; };
    struct Model { int activePane=0; Pane panes[2]; } model;
    struct FileList {
        std::wstring filenameFilter;
        unsigned visibleCount=5;
        int sortMode=0;
        bool indexedNameSort=false,indexedMetadataSort=false,indexedNameProjection=false;
        bool indexToComplete=false,streamToComplete=false;
    } fileLists[2];
};
struct MainWindow {
    bool mClosing=false,mColumnControlsReady=true;
    Tab tab;
    int renders=0,toolbar=0,footer=0,pages=0,status=0;
    Tab& ActiveWindowTab(){return tab;}
    void FillFiles(int){++renders;}
    void UpdateSelectionChrome(){++toolbar;}
    void UpdateFooterSummary(){++footer;}
    void QueueNextFolderPage(int,bool){++pages;}
    MainWindow& StatusText(){return *this;}
    void Text(wchar_t const*){++status;}
    void ApplyNameFilter(int,std::wstring);
    void OnNameFilterChanged(IInspectable const&,Microsoft::UI::Xaml::Controls::TextChangedEventArgs const&);
};
"""+src[start:end]+r"""
int main(){
    const IInspectable left{{true,L"LeftNameFilterBox",L"*.txt"}};
    const IInspectable right{{true,L"RightNameFilterBox",L"*.md"}};
    MainWindow background;
    background.OnNameFilterChanged(right,{});
    if(background.status||background.footer||background.renders!=1||
       background.tab.fileLists[1].filenameFilter!=L"*.md")return 1;
    MainWindow foreground;
    foreground.OnNameFilterChanged(left,{});
    if(foreground.status!=1||foreground.footer!=1||foreground.renders!=1)return 2;
    MainWindow disposing;
    disposing.mClosing=true;
    disposing.OnNameFilterChanged(left,{});
    if(disposing.renders||disposing.status||disposing.pages||
       !disposing.tab.fileLists[0].filenameFilter.empty())return 3;
    MainWindow incomplete;
    incomplete.tab.model.panes[1].tabs[0].data.resident=100;
    incomplete.tab.model.panes[1].tabs[0].indexed=100;
    incomplete.OnNameFilterChanged(right,{});
    if(incomplete.status||incomplete.pages!=1)return 4;
    const IInspectable clear{{true,L"LeftNameFilterBox",L""}};
    for(int operation=0;operation<5;++operation){
        MainWindow win;
        auto& state=win.tab.fileLists[0];
        auto& snapshot=win.tab.model.panes[0].tabs[0].data;
        state.filenameFilter=L"*.txt";
        state.indexedNameProjection=true;
        state.sortMode=operation==1?1:4;
        state.indexedNameSort=operation==1;
        state.indexedMetadataSort=operation!=1&&operation!=2;
        if(operation==3){snapshot.resident=100;win.tab.model.panes[0].tabs[0].indexed=100;}
        if(operation==4)snapshot.nextOffset=snapshot.resident=90;
        win.OnNameFilterChanged(clear,{});
        const bool expected=operation!=2&&operation!=4;
        if(state.indexedNameProjection!=expected)return 10+operation;
        if(state.indexToComplete!=(operation==3)||win.pages!=(operation==3))return 20+operation;
        if(win.renders!=1||!state.filenameFilter.empty())return 30+operation;
    }
    int failed=0;
    for(unsigned scenario=0;scenario<6;++scenario){
        MainWindow win;
        auto& session=win.tab.model.panes[0].tabs[0];
        auto& state=win.tab.fileLists[0];
        session.data.resident=100;
        session.data.baseOffset=80;
        if(scenario==1||scenario==4||scenario==5){
            state.filenameFilter=L"*.old";
            state.indexedMetadataSort=true;
            state.sortMode=4;
        }
        if(scenario==2)session.data.truncated=true;
        if(scenario==3)session.indexed=119;
        if(scenario==4||scenario==5){
            session.data.nextOffset=25000+(scenario==5);
            session.indexed=session.data.nextOffset;
        }
        win.OnNameFilterChanged(state.indexedMetadataSort?clear:left,{});
        const bool pageExpected=scenario==2||scenario==3||scenario==5;
        if(!state.indexedNameProjection||state.indexToComplete!=pageExpected||
           win.pages!=(pageExpected?1:0)||win.renders!=1)failed|=1<<scenario;
    }
    if(failed)return 40+failed;
    return 0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-filter-status-") as temp:
            cpp=Path(temp)/"filter.cpp"
            exe=Path(temp)/("filter.exe" if os.name=="nt" else "filter")
            cpp.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++17","-Wall","-Wextra","-Werror",
                                  str(cpp),"-o",str(exe)],capture_output=True,text=True,timeout=30)
            self.assertEqual(build.returncode,0,build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=5)
            self.assertEqual(run.returncode,0,f"filter status case: {run.returncode}")

    def test_source_filters_before_stable_sort_without_changing_paging(self):
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(
            encoding="utf-8-sig")
        fill=src.split("void MainWindow::FillFiles(",1)[1].split(
            "void MainWindow::",1)[0]
        hide=fill.index("if(!state.showHiddenItems){")
        filename=fill.index("if(!state.filenameFilter.empty()){")
        stable=fill.index("std::stable_sort(order.begin(),order.end()")
        group=fill.index("if(state.groupTabCache.pending())")
        self.assertLess(hide,filename)
        self.assertLess(filename,stable)
        self.assertLess(stable,group)
        self.assertIn("order.erase(std::remove_if(",fill)
        self.assertIn("snapshot.logicalIndex(index)",fill)
        self.assertIn("indexedProjection?static_cast<std::uint64_t>(index)",fill)

    def test_native_sort_keeps_tied_display_names_stable_across_enumeration_order(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        name=source.split("        auto lessName=",1)[1].split(
            "        // Removing hidden",1)[0]
        sort=source.split("        if(mode<=1||metadataReady)\n",1)[1].split(
            "        // F05",1)[0]
        fixture=r"""
#include <algorithm>
#include <cwctype>
#include <numeric>
#include <string>
#include <vector>
constexpr bool TRUE=true,FALSE=false;
constexpr int CSTR_LESS_THAN=1,CSTR_EQUAL=2,CSTR_GREATER_THAN=3;
int CompareStringOrdinal(const wchar_t* a,int,const wchar_t* b,int,bool fold) {
    // ASCII test labels only; Windows collation is unchanged.
    for(;*a&&*b;++a,++b) {
        auto l=fold?std::towlower(*a):*a;
        auto r=fold?std::towlower(*b):*b;
        if(l!=r)return l<r?CSTR_LESS_THAN:CSTR_GREATER_THAN;
    }
    return *a==*b?CSTR_EQUAL:*a?CSTR_GREATER_THAN:CSTR_LESS_THAN;
}
struct Row {std::wstring label,path; bool folder;};
std::vector<std::wstring> sorted(std::vector<Row> const& rows,int mode) {
    struct {struct Metadata {
        std::wstring typeKey=L".txt";
        bool sizeKnown=true,dateKnown=true;
        int bytes=1,modified=1;
    };std::vector<Metadata> metadata;} state;
    state.metadata.resize(rows.size());
    bool metadataReady=true;
    std::vector<std::size_t> order(rows.size());
    std::iota(order.begin(),order.end(),std::size_t{0});
    auto labelAt=[&](std::size_t i)->auto const& {return rows[i].label;};
    [[maybe_unused]] auto parsingAt=[&](std::size_t i)->auto const& {return rows[i].path;};
    auto folderAt=[&](std::size_t i){return rows[i].folder;};
    auto lessName="""+name+"""
    if(mode<=1||metadataReady)
"""+sort+r"""
    std::vector<std::wstring> result;
    for(auto row:order)result.push_back(rows[row].path);
    return result;
}
int main(){
    std::vector<Row> rows{{L"same",L"owned/B",false},
                          {L"SAME",L"owned/b",false},
                          {L"same",L"owned/A",false},
                          {L"same",L"owned/C",true}};
    auto reverse=rows;
    std::reverse(reverse.begin(),reverse.end());
    for(int mode=0;mode<8;++mode){
        auto ordered=sorted(rows,mode);
        if(ordered!=sorted(reverse,mode)||ordered.front()!=L"owned/C")return mode+1;
        if(ordered[1]!=(mode==1?L"owned/b":L"owned/A"))return 9+mode;
    }
    return 0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-owned-sort-") as temp:
            cpp=Path(temp)/"sort.cpp"
            exe=Path(temp)/("sort.exe" if os.name=="nt" else "sort")
            cpp.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++17","-Wall","-Wextra","-Werror",
                                  str(cpp),"-o",str(exe)],capture_output=True,text=True,timeout=30)
            self.assertEqual(build.returncode,0,build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=5)
            self.assertEqual(run.returncode,0,f"sort mode/expectation failure: {run.returncode}")

    def test_filtering_is_stable_subsequence_of_name_type_size_date_sort(self):
        rand=random.Random(29310)
        rows=[]
        for i in range(8000):
            rows.append({
                "id":i,
                "folder":i%17==0,
                "hidden":i%13==0,
                "name":("keep" if i%31==0 else "other")+str(rand.randrange(1300)).zfill(4),
                "type":(".txt",".md",".csv","")[i%4],
                "size":None if i%11==0 else rand.randrange(500),
                "date":None if i%19==0 else rand.randrange(400),
            })
        for mode in range(8):
            with self.subTest(mode=mode):
                survivor=lambda row: not row["hidden"] and row["name"].startswith("keep")
                key=cmp_to_key(lambda a,b:compare(a,b,mode))
                old=[r["id"] for r in sorted(rows,key=key) if survivor(r)]
                new=[r["id"] for r in sorted(filter(survivor,rows),key=key)]
                self.assertEqual(old,new)
                self.assertGreater(len(new),0)
                self.assertLess(len(new),len(rows)//5)


if __name__=="__main__":
    unittest.main()
