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
struct Pane {
 struct Tab {struct Snapshot {std::wstring parsingName=L"C:/initial";} current;
  Snapshot const& snapshot()const{return current;}};
 unsigned active=0;std::vector<int> routeIds{10},pending{0};std::vector<Tab> tabs{1};
};
struct Window {int identity=10;struct Model {int activePane{};bool split=true;std::array<Pane,2> panes;} model;};
struct MainWindow {
 Window win;
 bool mClosing{},shown=true;
 int button=1,opened{},refreshed{};
 bool queueAccepts=true;
 using hstring=std::wstring;
 hstring status=L"현재 안내";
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
 struct {void invalidateOpen(){}} mFileFavorites;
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
 struct Status {
  hstring const& value;
  hstring Text() const{return value;}
  void Text(wchar_t const*){}
 };
 Status StatusText(){return {status};}
 unsigned QueuePath(int,std::wstring path){
  ++opened;requested=std::move(path);
  status=queueAccepts?L"폴더를 불러오는 중입니다.":L"이 위치로 이동할 수 없습니다.";
  return queueAccepts?10:0;
 }
 void Refresh(hstring const& newStatus){++refreshed;status=newStatus;}
#ifdef BREADCRUMB_OWNER_PARAMETER
 void OpenFolderInNewPaneTab(int,std::wstring,Button const& ={});
#else
 void OpenFolderInNewPaneTab(int,std::wstring);
#endif
};
#include "breadcrumb-deferred.inc"

int main(){
 int failed=0;
 for(int k=0;k<14;++k){
  MainWindow ui;
#ifdef BREADCRUMB_OWNER_PARAMETER
  if(k!=8&&k!=10&&k<11)ui.OpenFolderInNewPaneTab(0,L"C:/fixture",Button{1});
  else
#endif
   ui.OpenFolderInNewPaneTab(0,L"C:/fixture");
  if(k==1)ui.button=2; // Replacement under the same folder tab and route.
  if(k==2)ui.shown=false; // Address editor hides the breadcrumb.
  if(k==3)ui.win.model.activePane=1;
  if(k==4)ui.win.model.panes[0].routeIds[0]=20;
  if(k==5){ui.mWorkspace.index=1;ui.win.identity=20;}
  if(k==6)ui.mClosing=true;
  if(k==8){ui.button=2;ui.shown=false;} // Non-breadcrumb callers are unchanged.
  if(k==9||k==10)ui.queueAccepts=false;
  if(k==11)ui.win.model.panes[0].tabs[0].current.parsingName=L"C:/other";
  if(k==12)ui.win.identity=25; // Same index, different window.
  if(k==13)ui.win.model.panes[0].pending[0]=44;
  if(ui.work)ui.work();
  const bool live=k==0||(k>=7&&k<=10);
  const auto expected=live?
   (k>=9?L"이 위치로 이동할 수 없습니다.":L"새 탭의 폴더를 불러오는 중입니다."):
   L"현재 안내";
  const bool pass=ui.status==expected&&ui.refreshed==(live?1:0)&&
   (live?ui.opened==1&&ui.requested==L"C:/fixture":ui.opened==0);
  failed+=!pass;
  std::cout<<(pass?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failed?1:0;
}
