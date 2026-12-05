#include <array>
#include <cstdint>
#include <functional>
#include <iostream>
#include <utility>
#include <vector>

namespace fxfile::explorerui {enum class Command{ToggleSplit};}
struct Host {
 struct Window{
  struct Model{
   bool split=true;
   struct Pane{std::vector<std::uint64_t> routeIds;};
   std::array<Pane,2> panes{{{{11,12}},{{21,22}}}};
  } model;
  std::uint64_t identity=1;
 } w;
 Window& ActiveWindowTab(){return w;}
 struct Workspace{
  Window& w;bool enabled=true;
  struct Result{bool accepted;};
  Result dispatch(fxfile::explorerui::Command){
   if(enabled)w.model.split=!w.model.split;
   return {enabled};
  }
 } mWorkspace{w};
 struct Queue{std::vector<std::function<void()>> deferred;
  void TryEnqueue(std::function<void()> fn){deferred.push_back(std::move(fn));}
 } queue;
 Queue& DispatcherQueue(){return queue;}
 struct Weak{Host* ptr;Host* get()const{return ptr;}};
 Weak get_weak(){return {this};}
 bool mClosing=false;
 std::uint64_t mPaneSplitGeneration=0;
 std::uint64_t closed=0;
 void CloseFolderTab(int side,std::size_t idx){
  if(side!=1||w.model.split)closed=w.model.panes[side].routeIds[idx];
 }
 void toggle(){
#include "pane-close-toggle.inc"
 }
 void close(int side,std::uint64_t route){
  auto identity=w.identity;
#include "pane-close-queue.inc"
 }
 void drain(){auto jobs=std::move(queue.deferred);for(auto const& q:jobs)q();}
};
int main(){
 auto run=[](int n,std::uint64_t expected,char const* label){
  Host w;
  w.close(n==2?0:1,n==2?12:22);
  if(n==1||n==2||n==3){w.toggle();w.toggle();}
  if(n==3){w.drain();if(w.closed)return false;w.close(1,22);}
  if(n==4){w.mWorkspace.enabled=false;w.toggle();}
  if(n==5)++w.w.identity;
  if(n==6)w.w.model.panes[1].routeIds.erase(w.w.model.panes[1].routeIds.begin());
  if(n==7)w.toggle();
  w.drain();
  const bool pass=w.closed==expected;
  std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';
  return pass;
 };
 int failures=0;
 failures+=!run(0,22,"visible right close applies normally");
 failures+=!run(1,0,"right close before hide and re-show cannot close the restored pane");
 failures+=!run(2,12,"left close survives a right-pane toggle");
 failures+=!run(3,22,"a fresh close after re-show still applies");
 failures+=!run(4,22,"rejected split command cannot cancel legitimate right close");
 failures+=!run(5,0,"different window invalidates previously queued close");
 failures+=!run(6,22,"route lookup survives a prior index shift");
 failures+=!run(7,0,"hidden right close remains ignored");
 return failures?1:0;
}
