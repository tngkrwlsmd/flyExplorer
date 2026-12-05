// Compile production paging and terminal UI branches; no Shell or XAML calls.
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
namespace fxfile {
 namespace isolation {
 constexpr int kMaxCompleteModelEntries=20000,kMaxBrowseEntries=100000;
 }
 namespace previewmetadata {constexpr int kMaxIndexedMetadataEntries=25000;}
 namespace shellnav {constexpr int kResidentWindowEntries=2048;}
 namespace previewnav {struct ShellNavigationController {
  enum class PageDirection {Forward,Backward};
 };}
}
enum class Kind {Failed,Rejected,Extended};
constexpr int E_INVALIDARG=-1;
enum class Action {Back,Forward,Up,Continue,Open,Refresh};
using hstring=std::wstring;
using Direction=fxfile::previewnav::ShellNavigationController::PageDirection;
struct Completed {
 Kind kind;Action action=Action::Continue;int side=0;
 bool active=true,timedOut=false,networkRequest=false;
 Direction pageDirection=Direction::Forward;
 std::uint64_t request=77;
 int hr=0;
};
struct Snapshot {
 std::size_t baseOffset{},nextOffset=3;
 bool truncated=true;
 std::vector<int> children{1,2,3};
 std::size_t residentEndOffset() const {return baseOffset+children.size();}
};
struct Session {
 Snapshot contents;
 Snapshot const& snapshot() const {return contents;}
 std::size_t trimResidentFront(std::size_t){return 0;}
 void trimResidentBack(std::size_t){}
};
struct Pane {unsigned active{};std::vector<Session> tabs{Session{}};std::vector<int> pending{0};};
struct State {
 bool streamToComplete{},fullModelLimitReached{},indexToComplete{},indexedNameProjection{},
      indexedNameSort{},indexedMetadataSort{};
 bool metadataInvalidated{};
 void invalidateMetadata(){metadataInvalidated=true;}
 int sortMode{};std::size_t visibleCount=160;std::wstring filenameFilter;
};
struct Window {struct Model {int activePane{};std::array<Pane,2> panes;} model;std::array<State,2> fileLists;std::wstring fileOperationNotice;};
struct Server {
 int result=1,calls{};
 int submitPreviousPage(Window::Model&,int){++calls;return result;}
 int submitNextPage(Window::Model&,int,std::size_t){++calls;return result;}
};
struct MainWindow {
 Window w;
 Server server;
 Server* mShellNavigation=&server;
 int fills{},metadata{},details{},picker=6,previewResumes{};
 std::array<int,2> headers{6,6};
 std::wstring status=L"current";
 Window& ActiveWindowTab(){return w;}
 struct TextBox {
  std::wstring* value{};
  std::wstring Text() const{return *value;}
  void Text(std::wstring const& s) const{if(value)*value=s;}
 };
 TextBox StatusText(){return {&status};}
 TextBox LeftNameFilterBox(){return {&w.fileLists[0].filenameFilter};}
 TextBox RightNameFilterBox(){return {&w.fileLists[1].filenameFilter};}
 MainWindow* fileBar(){return this;}
 void SetSortIndex(int selection){picker=selection;}
 void UpdateSortPresentation(int side){headers[side]=w.fileLists[side].sortMode;}
 void FillFiles(int){++fills;}
 void UpdateSelectionChrome(){}
 void UpdateFooterSummary(){}
 void UpdateNavigationChrome(){}
 void ClearFileDetails(int){}
 void ScheduleFileMetadata(int){++metadata;}
 void ScheduleFileDetails(int){++details;}
 void ResumeTextPreviewAfterNavigation(std::uint64_t request){if(request==77)++previewResumes;}
 bool QueueNextFolderPage(int,bool);
 void Apply(Completed completed){
  const bool continuation=completed.action==Action::Continue;
  const bool staleSearchPresentation=false;
  auto continueRestore=[]{};
  auto abandonIndexedMetadataPaging=[](int){};
#include "folder-page-terminal.inc"
 }
};
#include "folder-page-queue.inc"
int main(){
 int failed=0;
 for(int k=0;k<29;++k){
  MainWindow w;
  const bool visible=k%2==0;
  w.w.model.activePane=(visible||k>=14)?0:1;
  bool ok=false;
  if(k<8){
   const bool back=k>=4;
   const bool accepted=k%4<2;
   w.w.model.panes[0].tabs[0].contents.baseOffset=back?2:0;
   w.server.result=accepted;
   ok=w.QueueNextFolderPage(0,back)==accepted&&w.server.calls==1&&
      (w.status!=L"current")==visible;
  }else if(k<14){
   const auto kind=k<10?Kind::Extended:k<12?Kind::Failed:Kind::Rejected;
   w.Apply({kind});
   ok=w.fills==1&&(w.status!=L"current")==visible;
  }else if(k==14){
   // A rejected result for an inactive folder tab must not announce a
   // generic navigation failure, even in the currently selected pane.
   w.Apply({Kind::Rejected,Action::Continue,0,false});
   ok=w.fills==0&&w.status==L"current";
  }else if(k==15){
   w.Apply({Kind::Rejected,Action::Open,1,true});
   ok=w.fills==0&&w.status==L"current";
  }else if(k==16){
   w.Apply({Kind::Rejected,Action::Open,0,false});
   ok=w.fills==0&&w.status==L"current";
  }else if(k==17){
   w.Apply({Kind::Rejected,Action::Open,0,true});
   ok=w.fills==0&&w.status!=L"current";
  }else if(k==18){
   w.Apply({Kind::Failed,Action::Open,1,true});
   ok=w.fills==0&&w.metadata==1&&w.status==L"current";
  }else if(k==19){
   w.Apply({Kind::Failed,Action::Open,0,false});
   ok=w.fills==0&&w.metadata==0&&w.status==L"current";
  }else if(k<23){
   const bool timedOut=k==21,network=k==22;
   w.Apply({Kind::Failed,Action::Open,0,true,timedOut,network});
   const auto expected=timedOut?L"4.5":network?L"권한":L"Shell";
   ok=w.fills==0&&w.metadata==1&&w.status.find(expected)!=std::wstring::npos;
  }else if(k<25){
   const int side=k==23?1:0;
   w.Apply({Kind::Failed,Action::Back,side,true});
   ok=w.fills==0&&w.metadata==1&&(w.status!=L"current")== (side==0);
  }
  if(k>=25){
   const bool background=k==26,accepted=k==27,pending=k==28;
   w.w.model.activePane=background?1:0;
   auto& state=w.w.fileLists[0];
   state.sortMode=6;
   state.filenameFilter=L"keep";
   state.indexedMetadataSort=state.indexedNameProjection=state.indexToComplete=true;
   auto& pane=w.w.model.panes[0];
   pane.tabs[0].contents.nextOffset=21000;
   pane.pending[0]=pending?1:0;
   w.server.result=accepted?1:0;
   const bool started=w.QueueNextFolderPage(0,true);
   if(accepted||pending){
    ok=started==accepted&&w.server.calls==int(accepted)&&
       w.fills==0&&state.indexToComplete&&state.sortMode==6&&
       w.headers[0]==6&&w.picker==6&&!state.metadataInvalidated;
   }else{
    ok=!started&&w.server.calls==1&&w.fills==1&&state.sortMode==0&&
       !state.streamToComplete&&!state.indexToComplete&&!state.indexedNameProjection&&
       !state.indexedMetadataSort&&state.metadataInvalidated&&w.headers[0]==0&&
       w.headers[1]==6&&w.picker==(background?6:0)&&
       (w.status==L"current")==background;
   }
   ok=ok&&state.filenameFilter==L"keep";
  }
  const bool expectedPreviewResume=k==17||k==20||k==21||k==22||k==24;
  ok=ok&&w.previewResumes==int(expectedPreviewResume);
  if(k==15||k==17||k==18||k==20||k==21||k==22||k==23||k==24)
   ok=ok&&w.details==1;
  else if(k!=8&&k!=9&&k<25)
   ok=ok&&w.details==0;
  failed+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failed?1:0;
}
