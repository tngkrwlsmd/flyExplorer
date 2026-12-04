// Compile the exact deferred tab command with a deterministic dispatcher.
#include <array>
#include <cstddef>
#include <functional>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
namespace fxfile::explorerui {
 enum class Command {AddTab};
 constexpr unsigned kMaxTabsPerPane=32;
}
struct Button {
 int id{};
 explicit operator bool() const {return id!=0;}
};
struct Pane {unsigned active=0;std::vector<int> routeIds{10};std::vector<int> tabs{1};};
struct Window {struct Model {int activePane{};bool split=true;std::array<Pane,2> panes;} model;};
struct MainWindow {
 Window win;
 bool mClosing{},shown=true;
 int button=1,opened{};
 std::wstring requested;
 std::function<void()> work;
 struct Workspace {
  int index{};
  int activeIndex() const {return index;}
  struct Result {bool accepted=true;};
  Result dispatch(fxfile::explorerui::Command,int){return {};}
 } mWorkspace;
 struct {
  void invalidateRenameOwnerOnNavigation(){}
 } mFileOperations;
 struct {
  void reset(int){}
 } mWorkspaceRestore;
 struct Dispatch {
  std::function<void()>& slot;
  void TryEnqueue(std::function<void()> cb){slot=std::move(cb);}
 };
 struct Weak {MainWindow* ptr; MainWindow* get(){return ptr;}};
 Weak get_weak(){return {this};}
 Dispatch DispatcherQueue(){return {work};}
 Window& ActiveWindowTab(){return win;}
 bool IsLiveBreadcrumbButton(Button const& b){return !mClosing&&shown&&button==b.id;}
 struct Status {void Text(wchar_t const*){}};
 Status StatusText(){return {};}
 void QueuePath(int,std::wstring path){++opened;requested=std::move(path);}
 void Refresh(wchar_t const*){}
#ifdef BREADCRUMB_OWNER_PARAMETER
 void OpenFolderInNewPaneTab(int,std::wstring,Button const& ={});
#else
 void OpenFolderInNewPaneTab(int,std::wstring);
#endif
};
#include "breadcrumb-deferred.inc"

int main(){
 for(int k=0;k<9;++k){
  MainWindow ui;
#ifdef BREADCRUMB_OWNER_PARAMETER
  if(k!=8)ui.OpenFolderInNewPaneTab(0,L"C:/fixture",Button{1});
  else
#endif
   ui.OpenFolderInNewPaneTab(0,L"C:/fixture");
  if(k==1)ui.button=2; // Replacement under the same folder tab and route.
  if(k==2)ui.shown=false; // Address editor hides the breadcrumb.
  if(k==3)ui.win.model.activePane=1;
  if(k==4)ui.win.model.panes[0].routeIds[0]=20;
  if(k==5)ui.mWorkspace.index=1;
  if(k==6)ui.mClosing=true;
  if(k==8){ui.button=2;ui.shown=false;} // Non-breadcrumb callers are unchanged.
  if(ui.work)ui.work();
  const bool live=k==0||k==7||k==8;
  const bool pass=live ? ui.opened==1&&ui.requested==L"C:/fixture" : ui.opened==0;
  std::cout<<(pass?"PASS ":"FAIL ")<<k<<'\n';
 }
}
