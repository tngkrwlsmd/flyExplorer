#include <string>
#include <cstdint>
#include <algorithm>
#include <iostream>
using hstring=std::wstring;
constexpr std::int32_t E_INVALIDARG=-2147024809;
enum class Kind { Failed, Rejected };
enum class Action { Open, Back, Forward, Up, Continue, Refresh };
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
 std::wstring fileOperationNotice;
};
struct Window {
 Tab tab;
 int writes=0;
 int restores=0,previewResumes=0;
 std::wstring status=L"현재 창";
 Tab& ActiveWindowTab(){return tab;}
 Window& StatusText(){return *this;}
 void Text(std::wstring const& text){status=text;++writes;}
 void FillFiles(int){}
 void UpdateFooterSummary(){}
 void UpdateNavigationChrome(){}
 void ScheduleFileMetadata(int){}
 void ScheduleFileDetails(int){}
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
 auto refresh=[&](const char* name,Kind kind,int side,bool stale,bool hasNotice,
                  bool timedOut=false,Action action=Action::Refresh){
  Window w;
  if(hasNotice)w.tab.fileOperationNotice=L"파일 작업이 일부 실패했습니다.";
  w.complete({kind,action,side,true,timedOut,false,7,E_INVALIDARG},stale);
  const auto& prior=w.tab.fileOperationNotice;
  const bool silent=side!=1||stale;
  const auto failure=kind==Kind::Rejected?L"폴더 목록을 확인할 수 없어":
     timedOut?L"Shell 폴더가 4.5초씩":L"Shell 폴더를 열지 못했습니다.";
  const bool both=prior.empty()||
    (w.status.starts_with(prior+L" · ")&&w.status.find(failure)!=std::wstring::npos);
  const bool ok=silent?(w.writes==0&&w.status==L"현재 창"):
    (w.writes==1&&w.status.find(failure)!=std::wstring::npos&&both);
  std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';
  failed+=!ok;
 };
 refresh("current refresh failure shows operation and refresh warnings",Kind::Failed,1,false,true);
 refresh("current refresh rejection shows both warnings",Kind::Rejected,1,false,true);
 refresh("timeout keeps operation warning plus timeout",Kind::Failed,1,false,true,true);
 refresh("no stored warning retains normal failure",Kind::Failed,1,false,false);
 refresh("background warning never leaks",Kind::Failed,0,false,true);
 refresh("stale search rejection keeps live status",Kind::Rejected,1,true,true);
 refresh("failed new folder keeps existing warning",Kind::Failed,1,false,true,false,Action::Open);
 refresh("failed back navigation keeps existing warning",Kind::Failed,1,false,true,false,Action::Back);
 refresh("rejected forward navigation keeps existing warning",Kind::Rejected,1,false,true,false,Action::Forward);
 return failed?1:0;
}
