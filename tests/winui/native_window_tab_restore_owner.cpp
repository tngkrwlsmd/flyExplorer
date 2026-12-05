// Execute the real WindowTab entry points and session epoch update in memory.
#include <algorithm>
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>

enum class FileViewMode {Default};
struct SessionCoordinator {
 struct State {std::atomic_uint64_t epoch{4},revision{17};} state;
 State* state_=&state;
 void invalidatePendingRestore() noexcept;
};
struct MainWindow {
 struct Model {
  unsigned count_=2,active=0;
  bool allows=true;
  unsigned count() const{return count_;}
  bool isActive(std::size_t i) const{return i==active;}
  bool canCreate() const{return count_<10;}
  bool create(){if(!allows)return false;active=count_++;return true;}
  bool activate(std::size_t i){if(!allows)return false;active=i;return true;}
  bool close(std::size_t){if(!allows)return false;--count_;return true;}
  unsigned state(std::size_t index){return static_cast<unsigned>(index);}
 } mWorkspace;
 struct Preferences {int defaultViewMode=0;Preferences current()const{return {};}} mPreferencesCoordinator;
 struct Operations {void invalidateRenameOwnerOnNavigation(){}} mFileOperations;
 struct {void invalidateOpen(){}} mFileFavorites;
 struct Tab {struct Files{FileViewMode viewMode{};};std::array<Files,2> fileLists;} tab;
 struct Path {std::wstring native()const{return L"owned";}};
 SessionCoordinator mSessionCoordinator;
 std::uint64_t epochAtPresentation=0;
 Tab& ActiveWindowTab(){return tab;}
 Path HomePath(){return {};}
 void SuspendActiveWindowTab(){}
 void ApplyActiveWindowTab(wchar_t const*){epochAtPresentation=mSessionCoordinator.state.epoch;}
 void RefreshWindowTabs(){epochAtPresentation=mSessionCoordinator.state.epoch;}
 void ReleaseWindowTabRoutes(unsigned){}
 void QueuePath(int,std::wstring const&){}
 bool CreateWindowTab(std::wstring const&);
 bool ActivateWindowTab(std::size_t);
 bool CloseWindowTab(std::size_t);
};
#include "window-tab-restore.inc"
int main(){
 int failures=0;
 for(int k=0;k<9;++k){
  MainWindow ui;
  bool result=false;
  if(k==4||k==5||k==8)ui.mWorkspace.allows=false;
  if(k==6)ui.mWorkspace.count_=10;
  if(k==7)ui.mWorkspace.count_=1;
  switch(k){
   case 0:result=ui.ActivateWindowTab(1);break;
   case 1:result=ui.CloseWindowTab(0);break;
   case 2:result=ui.CloseWindowTab(1);break;
   case 3:result=ui.ActivateWindowTab(0);break;
   case 4:result=ui.ActivateWindowTab(1);break;
   case 5:result=ui.CloseWindowTab(1);break;
   case 6:result=ui.CreateWindowTab(L"");break;
   case 7:result=ui.CloseWindowTab(0);break;
   case 8:result=ui.CreateWindowTab(L"");break;
  }
  const bool newOwner=k<3;
  const bool ok=result==(k<4)&&
    ui.mSessionCoordinator.state.epoch==(newOwner?5u:4u)&&
    ui.mSessionCoordinator.state.revision==17&&
    ui.epochAtPresentation==(newOwner?5u:0u);
  failures+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 // Creation must guard the visible tab even when its seed navigation is refused.
 MainWindow create;
 const bool ok=create.CreateWindowTab(L"owned")&&create.epochAtPresentation==5&&
   create.mSessionCoordinator.state.epoch==5&&create.mSessionCoordinator.state.revision==17;
 failures+=!ok;
 std::cout<<(ok?"PASS ":"FAIL ")<<9<<'\n';
 return failures?1:0;
}
