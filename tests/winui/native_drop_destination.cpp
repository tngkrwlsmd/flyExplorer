// Execute the real post-read dispatch boundary without opening or writing any file.
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
struct MainWindow {
 struct Pane {
  std::size_t active=0;
  std::vector<int> pending{0};
  std::vector<std::uint64_t> routeIds{61};
  std::vector<std::wstring> filesystemPaths{L"owned"};
 };
 struct Tab {
  std::uint64_t identity=41;
  struct {bool split=true;int activePane=0;std::array<Pane,2> panes;}model;
 } window;
 bool mClosing=false;
 struct Ops {
  bool occupied=false,confirmation=false;
  bool busy()const{return occupied;}
  bool pendingConfirmationToken()const{return confirmation;}
 }mFileOperations;
 int activate=0,copied=0,mode=0;
 Tab const& ActiveWindowTab()const{return window;}
 void ActivatePane(int side){
  ++activate;
  if(mode!=6)window.model.activePane=side;
  if(mode==7)++window.identity;
  if(mode==8)window.model.panes[side].filesystemPaths[0]=L"changed";
  if(mode==9)window.model.split=false;
  if(mode==10)mFileOperations.confirmation=true;
 }
 void StartTransfer(int){++copied;}
 struct Status {
  int changes=0;
  void Text(wchar_t const*){++changes;}
 }status;
 Status& StatusText(){return status;}
 void replay(){
  const int side=1;
  const std::uint64_t windowIdentity=41,route=61;
  const std::size_t tab=0;
  const std::wstring destination=L"owned";
  int request=0;
#include "drop-destination.inc"
 }
};
int main(){
 int failed=0;
 for(int mode=0;mode<12;++mode){
  MainWindow w;w.mode=mode;
  if(mode==1)++w.window.identity;
  if(mode==2)w.window.model.split=false;
  if(mode==3)w.mFileOperations.confirmation=true;
  if(mode==4)w.mClosing=true;
  if(mode==5)w.window.model.panes[1].pending[0]=71;
  if(mode==11)w.mFileOperations.occupied=true;
  w.replay();
  const bool shouldActivate=mode==0||(mode>=6&&mode<=10);
  const bool ok=w.copied==(mode==0?1:0)&&w.activate==(shouldActivate?1:0)&&
      ((mode==1||mode==4||mode==7)?w.status.changes==0:true);
  std::cout<<(ok?"PASS ":"FAIL ")<<mode<<'\n';failed+=!ok;
 }
 return failed?1:0;
}
