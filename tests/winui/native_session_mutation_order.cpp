// Run the actual coordinator workers in a controlled order with a session file in memory.
#include "ui_session.h"
#include <algorithm>
#include <atomic>
#include <deque>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <utility>

using HRESULT=int;
constexpr int COINIT_APARTMENTTHREADED=2,RPC_E_CHANGED_MODE=-1;
constexpr bool SUCCEEDED(HRESULT result){return result>=0;}
constexpr bool FAILED(HRESULT result){return result<0;}
HRESULT CoInitializeEx(void*,int){return 0;}
void CoUninitialize(){}

namespace fxfile::shellnav {
struct HistoryLocations {};
struct HistoryPaths { std::vector<std::wstring> back,forward; };
bool historyPathsFromLocations(HistoryLocations const&,HistoryPaths&){return true;}
}
namespace fxfile::explorerui { enum class Command { ActivatePane }; }
namespace fxfile::previewlist { enum class FileViewMode : unsigned {}; }
namespace fxfile::previewtabs {
struct FolderSession {
    HRESULT open(std::wstring const& path){return path==L"missing"?-2:0;}
    bool restoreHistoryPaths(fxfile::shellnav::HistoryPaths const&){return true;}
};
struct Pane {
    std::vector<FolderSession> tabs;
    std::vector<std::wstring> filesystemPaths;
};
struct PaneModel {
    std::array<Pane,2> panes;
    bool reset(bool,std::array<std::size_t,2> counts,std::array<std::size_t,2>){
        for(int side=0;side<2;++side){
            panes[side].tabs.resize(counts[side]);
            panes[side].filesystemPaths.resize(counts[side]);
        }
        return true;
    }
    struct Change { bool accepted; };
    Change dispatch(fxfile::explorerui::Command,int){return {true};}
};
struct FileList {
    int sortMode=0;
    fxfile::previewlist::FileViewMode viewMode{};
    double nameColumnWidth=0;
    bool showSelectionCheckboxes=false,compactRows=false,showFileExtensions=true,showHiddenItems=false;
};
struct WindowTabState {
    explicit WindowTabState(std::uint64_t value):identity(value){}
    std::uint64_t identity;
    std::uint32_t splitPermille=0;
    PaneModel model;
    std::array<FileList,2> fileLists;
    std::array<std::vector<int>,2> tabSortModes;
    std::array<std::vector<fxfile::previewlist::FileViewMode>,2> tabViewModes;
};
struct WindowWorkspaceController {
    static constexpr std::uint64_t kMaxWindowTabIdentity=1000;
    static constexpr std::size_t kMaxWindowTabs=10;
};
}

namespace {
std::deque<std::function<void()>> jobs;
bool failLaunch=false;
std::optional<fxfile::uisession::Session> disk;
int reads=0;

struct TestThread {
    template<class Task>
    explicit TestThread(Task task){
        if(std::exchange(failLaunch,false))throw std::runtime_error("worker could not start");
        auto job=std::make_shared<Task>(std::move(task));
        jobs.emplace_back([job]{(*job)();});
    }
    void detach(){}
};

void runFirst(){
    auto work=std::move(jobs.front());
    jobs.pop_front();
    work();
}
void runLast(){
    auto work=std::move(jobs.back());
    jobs.pop_back();
    work();
}
fxfile::uisession::Session session(std::wstring const& path){
    fxfile::uisession::Session data;
    data.windowTabs.emplace_back();
    for(auto& pane:data.windowTabs[0].panes){
        pane.tabs.emplace_back();
        pane.tabs[0].path=path;
    }
    return data;
}
}

bool fxfile::uisession::save(Session const& data) noexcept{
    disk=data;
    return true;
}
bool fxfile::uisession::load(Session& data) noexcept{
    ++reads;
    if(!disk)return false;
    data=*disk;
    return true;
}
bool fxfile::uisession::clear() noexcept{
    disk.reset();
    return true;
}

#include "session-mutation-class.inc"
namespace fxfile::sessioncoord {
#include "session-mutation-workers.inc"
}

struct Test {
    using Coordinator=fxfile::sessioncoord::SessionCoordinator;
    Coordinator controller;
    std::wstring shown=L"open folder";
    int restores=0;
    bool restoreFailed=false;

    Test(){
        disk=session(L"old saved folder");
        reads=0;
    }
    static void post(Coordinator::UiTask task){task();}
    bool restore(){
        return controller.load(1,post,[this](auto payload){
            ++restores;
            if(payload)shown=payload->states.front().model.panes[0].filesystemPaths.front();
            else restoreFailed=true;
        });
    }
    bool save(Coordinator::Completion completed=[](bool){}){
        Coordinator::Capture capture;
        capture.session=session(L"new saved folder");
        capture.histories.resize(1);
        for(auto& side:capture.histories.front())side.resize(1);
        return controller.save(std::move(capture),post,std::move(completed));
    }
    bool clear(){
        return controller.clear(post,[](bool){});
    }
};

int main(){
    int failed=0;
    auto check=[&](bool correct,const char* name){
        failed+=!correct;
        std::cout<<(correct?"PASS ":"FAIL ")<<name<<'\n';
    };
    {
        Test t;
        if(!t.clear())return 2;
        if(t.restore())runLast();
        check(reads==0&&t.restores==0&&t.shown==L"open folder",
              "clear pending: previous saved folder cannot be restored");
        runFirst();
        if(!t.restore())return 2;
        runFirst();
        check(reads==1&&t.restoreFailed&&!disk,"clear complete: restore reports missing data");
    }
    {
        Test t;
        if(!t.save())return 2;
        if(t.restore())runLast();
        check(reads==0&&t.restores==0&&t.shown==L"open folder",
              "save pending: previous saved folder cannot be restored");
        runFirst();
        if(!t.restore())return 2;
        runFirst();
        check(t.shown==L"new saved folder","save complete: restore reads the new data");
    }
    {
        Test t;
        if(!t.restore()||!t.clear())return 2;
        runFirst();
        runFirst();
        check(reads==0&&t.restores==0,"new clear still cancels an older queued restore");
    }
    {
        Test t;
        if(!t.clear()||!t.save())return 2;
        runFirst();
        if(t.restore())runLast();
        check(reads==0&&t.restores==0,"releasing a superseded clear does not release the new save");
        runFirst();
        if(!t.restore())return 2;
        runFirst();
        check(t.shown==L"new saved folder","all pending mutations released");
    }
    {
        Test t;
        bool accepted=false;
        if(!t.save([&](bool ok){accepted=ok&&t.restore();}))return 2;
        runFirst();
        check(accepted,"save completion can start the next restore");
        if(accepted)runFirst();
    }
    {
        Test t;
        failLaunch=true;
        const bool failedToStart=!t.clear();
        const bool restored=t.restore();
        if(restored)runFirst();
        check(failedToStart&&restored&&t.shown==L"old saved folder",
              "failed mutation launch releases its reservation");
    }
    {
        Test t;
        disk->windowTabs[0].panes[1].tabs[0].path=L"missing";
        if(!t.restore())return 2;
        runFirst();
        check(t.restoreFailed&&t.shown==L"open folder"&&disk.has_value(),
              "one missing saved folder leaves the current workspace and saved data intact");
    }
    {
        Test t;
        auto& panes=disk->windowTabs[0].panes;
        panes[0].tabs.push_back(panes[0].tabs.front());
        panes[0].tabs[0].view=2;
        panes[0].tabs[1].view=5;
        panes[0].selected=1;
        panes[0].view=5;
        panes[1].tabs[0].view=4;
        panes[1].view=4;
        bool matched=false;
        if(!t.controller.load(1,Test::post,[&](auto payload){
            if(!payload||payload->states.size()!=1)return;
            auto const& state=payload->states[0];
            matched=state.tabViewModes[0].size()==2&&
                    state.tabViewModes[1].size()==1&&
                    static_cast<unsigned>(state.tabViewModes[0][0])==2&&
                    static_cast<unsigned>(state.tabViewModes[0][1])==5&&
                    static_cast<unsigned>(state.fileLists[0].viewMode)==5&&
                    static_cast<unsigned>(state.fileLists[1].viewMode)==4;
        }))return 2;
        runFirst();
        check(matched,"per-tab restoration projects the selected view into each pane");
    }
    return failed!=0;
}
