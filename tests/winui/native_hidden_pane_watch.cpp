// Compile the production watch subscription and callback entry on synthetic panes.
#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>

namespace fxfile::shellnav {
 enum class HistoryAction {Refresh};
 enum class NavigationAction {Refresh, Open};
}
struct Location {
 bool available=true;
 bool valid() const{return available;}
 int get() const{return 1;}
};
struct Session {
 struct Snapshot {Location folder;} data;
 Snapshot const& snapshot() const{return data;}
 Location target(fxfile::shellnav::HistoryAction) const{return data.folder;}
};
struct Pane {
 std::size_t active=0;
 std::array<std::uint64_t,1> routeIds{};
 std::array<Session,1> tabs{};
 std::array<std::wstring,1> filesystemPaths{L"C:/owned"};
 std::array<std::uint64_t,1> pending{};
};
namespace fxfile::shellnav { using Location=::Location; }
namespace fxfile::explorerui {
 struct Model {
  bool split=true;std::array<Pane,2> panes;
  void markPending(int side,std::size_t tab,std::uint64_t id,bool){panes[side].pending[tab]=id;}
 };
}
using Model=fxfile::explorerui::Model;
bool validTab(Model const&,int,std::size_t tab){return tab==0;}
struct Watcher {
 int starts=0,stops=0;
 template<class Target> void watch(std::uint64_t,std::uint64_t,Target const&){++starts;}
 void unwatch(std::uint64_t){++stops;}
};
struct ShellNavigationController {
 Watcher dir,shell;
 Watcher *watcher_=&dir,*shellWatcher_=&shell;
 std::array<std::uint64_t,2> watchedRoutes_{},watchTokens_{},refreshRequests_{};
 std::array<std::wstring,2> watchedPaths_{};
 std::array<bool,2> watchedDirectory_{},refreshDirty_{};
 std::uint64_t nextWatchToken_=1;
 unsigned submissions=0;
 enum class ChangeDisposition {Ignored,InvalidTarget,Queued,SubmitFailed};
 void clearWatch(int side) noexcept {
  watchedRoutes_[side]=0;watchTokens_[side]=0;watchedPaths_[side].clear();
  watchedDirectory_[side]=false;refreshRequests_[side]=0;refreshDirty_[side]=false;
 }
 struct Supervisor {
  unsigned& submissions;
  bool accept=true;
  std::uint64_t submit(int,std::uint64_t,Location,fxfile::shellnav::NavigationAction){
   return accept?++submissions:0;
  }
 } supervisor{ submissions };
 Supervisor* supervisor_=&supervisor;
 std::uint64_t submitActive(Model&,int,Location,fxfile::shellnav::NavigationAction);
 struct DeferredWatchChange {int side=-1;std::uint64_t route=0;std::wstring path;};
 DeferredWatchChange takeDeferredWatchChange(Model const&,std::uint64_t,std::uint64_t);
 std::uint64_t replayDeferredWatchChange(Model&,DeferredWatchChange const&);
 void updateWatch(Model const&,int,bool,bool);
 ChangeDisposition handleChange(Model&,std::uint64_t,std::uint64_t);
};
#include "hidden-watch.inc"
int main(){
 using Change=ShellNavigationController::ChangeDisposition;
 int failures=0;
 for(int k=0;k<16;++k){
  Model m;
  m.panes[0].routeIds[0]=10;
  m.panes[1].routeIds[0]=20;
  ShellNavigationController c;
  bool ok=false;
  if(k==0||k==1){
   m.split=false;
   c.updateWatch(m,k==0?0:1,false,false);
   ok=k==0?c.dir.starts==1&&c.shell.starts==0:
            c.dir.starts==0&&c.shell.starts==0&&c.watchedRoutes_[1]==0;
  }else if(k==2||k==3){
   if(k==3)m.panes[1].filesystemPaths[0].clear();
   c.updateWatch(m,1,false,false);
   auto oldToken=c.watchTokens_[1];
   m.split=false;
   if(k==2){
    c.updateWatch(m,1,false,false);
    ok=c.dir.starts==1&&c.shell.starts==0&&c.dir.stops==1&&
       c.shell.stops==1&&c.watchedRoutes_[1]==0&&
       c.handleChange(m,20,oldToken)==Change::Ignored;
   }else{
    ok=c.handleChange(m,20,oldToken)==Change::Ignored&&c.submissions==0;
   }
  }else if(k==4){
   c.updateWatch(m,1,false,false);
   auto oldToken=c.watchTokens_[1];
   m.split=false;c.updateWatch(m,1,true,false);
   m.split=true;c.updateWatch(m,1,false,false);
   ok=c.dir.starts==2&&c.shell.starts==0&&c.watchTokens_[1]!=oldToken&&
      c.handleChange(m,20,oldToken)==Change::Ignored&&
      c.handleChange(m,20,c.watchTokens_[1])==Change::Queued;
  }else if(k==5){
   m.panes[1].filesystemPaths[0].clear();
   c.updateWatch(m,1,false,false);
   ok=c.shell.starts==1&&c.handleChange(m,20,c.watchTokens_[1])==Change::Queued;
  }else if(k==6){
   c.updateWatch(m,0,false,true);
   ok=c.shell.starts==1&&c.dir.starts==0;
  }else if(k==7){
   c.updateWatch(m,1,false,false);
   c.updateWatch(m,1,false,false);
   ok=c.dir.starts==1&&c.dir.stops==0;
  }else{
   using Action=fxfile::shellnav::NavigationAction;
   auto& pane=m.panes[0];
   if(k==15)m.panes[0].filesystemPaths[0].clear();
   c.updateWatch(m,0,false,false);
   const auto token=c.watchTokens_[0];
   auto refresh=[&]{return c.submitActive(m,0,Location{},Action::Refresh);};
   if(k==12)c.supervisor.accept=false;
   if(k==13)pane.filesystemPaths[0]=L"C:/other";
   const auto id=k==11?c.submitActive(m,0,Location{},Action::Open):refresh();
   if(k==12){
    ok=id==0&&pane.pending[0]==0&&c.refreshRequests_[0]==0;
   }else{
    c.handleChange(m,10,token);
    c.handleChange(m,10,token);
    if(k==8){
     auto follow=c.takeDeferredWatchChange(m,10,id);
     auto consumed=c.takeDeferredWatchChange(m,10,id);
     pane.pending[0]=0;
     ok=follow.route==10&&consumed.route==0&&
        c.replayDeferredWatchChange(m,follow)==2&&
        c.replayDeferredWatchChange(m,follow)==0;
    }else if(k==9){
     auto next=refresh();
     ok=c.takeDeferredWatchChange(m,10,id).route==0&&
        c.takeDeferredWatchChange(m,10,next).route==10;
    }else if(k==10){
     c.updateWatch(m,0,true,false);
     ok=c.takeDeferredWatchChange(m,10,id).route==0;
    }else if(k==14){
     c.submitActive(m,0,Location{},Action::Open);
     ok=c.takeDeferredWatchChange(m,10,id).route==0;
    }else{
     ok=c.takeDeferredWatchChange(m,10,id).route==0;
    }
   }
  }
  failures+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failures?1:0;
}
