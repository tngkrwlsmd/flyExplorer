// Replay the real post-transfer refresh dispatch without Windows or file I/O.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

namespace fxfile::shellnav {
struct Location{explicit Location(int){}};
enum class NavigationAction{Refresh};
}
namespace fxfile::shelltransfer {
enum class DestinationMode{Filesystem,ShellProvider};
}
struct Snapshot{std::wstring parsingName=L"shell";int folder=1;};
struct Session{
    Snapshot state;
    Snapshot const& snapshot()const{return state;}
};
struct Pane {
    std::size_t active=0;
    std::vector<std::uint64_t> pending{0};
    std::vector<std::wstring> filesystemPaths{L"current"};
    std::vector<Session> tabs{Session{}};
};
struct MainWindow {
    struct WindowTab {
        std::uint64_t identity=1;
        struct Model{bool split=true;std::array<Pane,2> panes;} model;
    } tab;
    struct Completion {
        struct Context{std::uint64_t windowTabIdentity=1;int side=0;bool requirePeerForConfirmation=false;} context;
        struct Request {
            fxfile::shelltransfer::DestinationMode destinationMode=
                fxfile::shelltransfer::DestinationMode::Filesystem;
        } request;
        std::vector<std::wstring> touchedFolders;
    };
    bool mClosing=false;
    int contextReads=0;
    int continued=0;
    struct FileOperationController {
        enum class TransferDisposition {Ignored,Accepted};
        TransferDisposition next=TransferDisposition::Accepted;
        int accepted=0;
        TransferDisposition acceptTransfer(Completion const&,int){++accepted;return next;}
    } mFileOperations;
    int FileOperationContext(int,bool){return ++contextReads;}
    void Entry(Completion const& completion){
#include "transfer-completion-entry.inc"
        ++continued;
    }
    std::vector<int> refreshed;
    WindowTab const& ActiveWindowTab()const{return tab;}
    void QueuePidl(int side,fxfile::shellnav::Location,fxfile::shellnav::NavigationAction){
        refreshed.push_back(side);
        // Navigation uses a one-request slot; a Refresh would replace it.
        tab.model.panes[side].pending[0]=999;
    }
    void Replay(Completion const& completion){
#include "post-transfer-refresh.inc"
    }
};

int main(){
    int failed=0;
    for(int i=0;i<8;++i){
        MainWindow w;
        MainWindow::Completion completion;
        auto& left=w.tab.model.panes[0];
        auto& right=w.tab.model.panes[1];
        right.filesystemPaths[0]=L"other";
        completion.touchedFolders={L"current",L"other"};
        std::vector<int> expected;
        if(i==0)expected={0,1};
        if(i==1){left.pending[0]=42;expected={1};}
        if(i==2){right.pending[0]=42;expected={0};}
        if(i==3){left.pending[0]=42;right.pending[0]=43;}
        if(i==4)completion.context.windowTabIdentity=2;
        if(i==5){w.tab.model.split=false;expected={0};}
        if(i==6)completion.touchedFolders={L"unknown"};
        if(i==7){
            completion.request.destinationMode=fxfile::shelltransfer::DestinationMode::ShellProvider;
            right.tabs[0].state.parsingName=L"provider";
            completion.touchedFolders={L"provider"};expected={1};
        }
        const auto original=std::array{left.pending[0],right.pending[0]};
        w.Replay(completion);
        const bool ok=w.refreshed==expected&&
            (!original[0]||left.pending[0]==original[0])&&
            (!original[1]||right.pending[0]==original[1]);
        std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';failed+=!ok;
    }
    for(int i=8;i<11;++i){
        MainWindow w;
        w.mClosing=i==8;
        if(i==9)w.mFileOperations.next=MainWindow::FileOperationController::TransferDisposition::Ignored;
        w.Entry(MainWindow::Completion{});
        const bool ok=w.contextReads==(i==8?0:1)&&
            w.mFileOperations.accepted==(i==8?0:1)&&w.continued==(i==10?1:0);
        std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';failed+=!ok;
    }
    return failed?1:0;
}
