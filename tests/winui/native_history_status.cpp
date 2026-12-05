#include <string>
#include <cstdint>
#include <algorithm>
#include <iostream>
constexpr std::int32_t E_INVALIDARG=-2147024809;
enum class Kind { Failed, Rejected };
enum class Action { Open, Back, Forward, Up, Continue };
struct Completion {
 Kind kind; Action action; int side; bool active;
 bool timedOut=false,networkRequest=false;
 std::uint64_t request=7;
 std::int32_t hr=0;
};
struct Tab {
 struct Model {
  int activePane=1;
  struct Pane {
   unsigned active=0;
   struct Folder { struct Snapshot { std::string children; }; Snapshot snapshot() const { return {}; } };
   Folder tabs[1];
  };
  Pane panes[2];
 } model;
 struct List { bool streamToComplete=false,indexToComplete=false; std::size_t visibleCount=1; };
 List fileLists[2];
};
struct Window {
 Tab tab;
 int writes=0;
 int restores=0,previewResumes=0;
 std::wstring status=L"현재 창";
 Tab& ActiveWindowTab(){return tab;}
 Window& StatusText(){return *this;}
 void Text(wchar_t const* text){status=text;++writes;}
 void FillFiles(int){}
 void UpdateFooterSummary(){}
 void UpdateNavigationChrome(){}
 void ScheduleFileMetadata(int){}
 void ResumeTextPreviewAfterNavigation(std::uint64_t request){if(request==7)++previewResumes;}
 void complete(Completion completed, bool staleSearchPresentation){
  const bool continuation=completed.action==Action::Continue;
  auto continueRestore=[&]{++restores;};
  auto abandonIndexedMetadataPaging=[](int){};
#include "history-status.inc"
 }
};
int main(){
 int failed=0;
 auto check=[&](Completion result,bool stale,int writes,char const* name,wchar_t const* message=nullptr){
  Window w;
  w.complete(result,stale);
  const bool ok=w.writes==writes&&w.restores==1&&w.previewResumes==(result.active&&result.side==1?1:0)&&
   (writes!=0||w.status==L"현재 창")&&(!message||w.status==message);
  std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';
  failed+=!ok;
 };
 check({Kind::Failed, Action::Back, 0, true},false,0,"background pane back failure");
 check({Kind::Rejected, Action::Forward, 0, true},false,0,"background pane forward rejection");
 check({Kind::Rejected, Action::Back, 1, false},false,0,"inactive tab rejection");
 check({Kind::Failed, Action::Forward, 1, true},false,1,"active forward failure");
 check({Kind::Rejected, Action::Back, 1, true},false,1,"active back rejection");
 check({Kind::Failed, Action::Open, 0, true},false,0,"background open failure");
 check({Kind::Rejected, Action::Back, 1, true},true,0,"stale search guard unchanged");
 check({Kind::Failed, Action::Up, 0, true},false,0,"background pane up failure");
 check({Kind::Rejected, Action::Up, 1, false},false,0,"inactive folder tab up rejection");
 check({Kind::Failed, Action::Up, 1, true},false,1,"active up failure");
 check({Kind::Rejected, Action::Up, 1, true},false,1,"active up rejection");
 check({Kind::Rejected, Action::Up, 1, true},true,0,"stale search up rejection");
 check({Kind::Rejected, Action::Open, 1, true,false,false,7,E_INVALIDARG},false,1,
       "invalid current folder retains prior list",
       L"폴더 목록을 확인할 수 없어 기존 폴더를 유지합니다. 다시 시도하세요.");
 check({Kind::Rejected, Action::Open, 1, true},false,1,"old result keeps distinct notice",
       L"이전 탐색 결과를 무시했습니다.");
 check({Kind::Rejected, Action::Open, 0, true,false,false,7,E_INVALIDARG},false,0,
       "invalid background folder cannot replace notice");
 check({Kind::Rejected, Action::Open, 1, true,false,false,7,E_INVALIDARG},true,0,
       "invalid stale search cannot replace notice");
 return failed?1:0;
}
