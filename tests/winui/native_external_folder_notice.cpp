// Builds both production UI completion bodies without starting either app.
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
constexpr int E_INVALIDARG=-200,ERROR_FILE_NOT_FOUND=2,ERROR_NOT_SUPPORTED=50,ERROR_PATH_NOT_FOUND=3;
constexpr bool SUCCEEDED(int code){return code>=0;}
constexpr int HRESULT_FROM_WIN32(int code){return -code;}
constexpr int HRESULT_CODE(int code){return -code;}
struct Pane {
 std::size_t active=0;
 std::vector<int> routeIds{8};
 std::vector<std::wstring> filesystemPaths{L"C:\\folder"};
};
struct Workspace {
 int identity=5;
 struct Model{int activePane=0;std::array<Pane,2> panes;} model;
};
struct MainWindow {
 bool mClosing=false;
 std::uint64_t mExternalFolderOpenNoticeRequest=12;
 Workspace workspace;
 std::wstring notice=L"unchanged";
 MainWindow& StatusText(){return *this;}
 void Text(std::wstring const& s){notice=s;}
 Workspace& ActiveWindowTab(){return workspace;}
};
struct Weak{MainWindow* ptr;MainWindow* get(){return ptr;}};
void notify(MainWindow& window,bool terminal,int result,[[maybe_unused]] std::uint64_t noticeRequest){
 Weak weak{&window};
 const int identity=5,side=0,route=8;
 const std::size_t tab=0;
 const std::wstring folder=L"C:\\folder";
 if(terminal){
#include "terminal-notice.inc"
 }else{
#include "explorer-notice.inc"
 }
}
int main(){
 int failed=0;
 for(int i=0;i<8;++i){
  MainWindow w;
  if(i==4)w.mClosing=true;
  if(i==5)w.workspace.model.panes[0].routeIds[0]=9;
  if(i==6)w.workspace.identity=6;
  if(i==7)w.workspace.model.activePane=1;
  notify(w,i==1||i==3,i<2?0:-3,i==2||i==3?11:12);
  const bool ok=(w.notice==L"unchanged")== (i>=2);
  failed+=!ok;std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';
 }
 return failed!=0;
}
