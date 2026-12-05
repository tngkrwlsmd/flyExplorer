#include <cstdint>
#include <iostream>
#include <string>
using hstring=std::wstring;
struct Ui {
  bool mClosing=false;
  std::uint64_t mWorkspaceOpenNoticeRequest=9;
  struct Session { std::uint64_t epoch=14; std::uint64_t restoreEpoch()const{return epoch;} } mSessionCoordinator;
  struct Tab { int identity=4; } tab;
  std::wstring notice=L"new status";
  Tab& ActiveWindowTab(){return tab;}
  Ui& StatusText(){return *this;}
  void Text(std::wstring const& value){notice=value;}
};
struct Weak { Ui* ptr; Ui* get(){return ptr;} };
void respond(Ui& ui,bool valid,bool created){
  Weak weak{&ui};
  std::wstring reason=L"fixture";
  unsigned failure=5;
  [[maybe_unused]] std::uint64_t noticeRequest=9;
  [[maybe_unused]] std::uint64_t requestEpoch=14;
  [[maybe_unused]] int requestWindow=4;
#include "workspace-open-notice.inc"
}
int main(){
  int failures=0;
  for (int i=0;i<8;++i){
    Ui ui;
    if(i==3)++ui.mWorkspaceOpenNoticeRequest;
    if(i==4||i==5)++ui.mSessionCoordinator.epoch;
    if(i==6)++ui.tab.identity;
    if(i==7)ui.mClosing=true;
    respond(ui,i!=1&&i!=5&&i!=6,i==0||i==3||i==4||i==7);
    const bool ok=(ui.notice==L"new status")== (i>=3);
    failures+=!ok;
    std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';
  }
  return failures!=0;
}
