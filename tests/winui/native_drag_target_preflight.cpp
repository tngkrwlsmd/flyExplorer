#include <array>
#include <iostream>
#include <string>
#include <vector>

using hstring=std::wstring;
constexpr auto PrivateFormat=L"private";
struct StandardDataFormats {static hstring StorageItems(){return L"storage";}};
enum class DataPackageOperation { None, Copy };
struct ListView {
 int id{};
 bool operator==(ListView const&)const=default;
};
struct IInspectable {
 int id{};
 template<class T>T try_as()const{return T{id};}
};
struct DragEventArgs {
 struct Data {
  bool isPrivate=false, isStorage=true;
  bool Contains(hstring const& format)const{return format==PrivateFormat?isPrivate:isStorage;}
 } data;
 mutable DataPackageOperation accepted=DataPackageOperation::Copy;
 auto DataView()const{return data;}
 void AcceptedOperation(DataPackageOperation operation)const{accepted=operation;}
};
bool traceOwnedDrag(){return false;}
struct MainWindow {
 struct Pane {
  std::size_t active{};
  std::vector<int> pending{0},routeIds{23};
  std::vector<std::wstring> filesystemPaths{L"owned"};
 };
 struct Tab {struct {bool split=true;std::array<Pane,2> panes;}model;} tab;
 struct Operations {
  bool working=false,confirming=false;
  bool busy()const{return working;}
  bool pendingConfirmationToken()const{return confirming;}
 } mFileOperations;
 bool mDropReading=false,mClosing=false;
 int mPrivateDragSide=0;
 Tab const& ActiveWindowTab()const{return tab;}
 ListView LeftFiles(){return {1};}
 ListView RightFiles(){return {2};}
 struct Status {void Text(wchar_t const*){}};
 Status StatusText(){return {};}
 bool CanAcceptFileDrop(int side)const;
 void OnFileDragOver(IInspectable const&,DragEventArgs const&);
};
#include "drag-target-preflight.inc"
int main(){
 int failed=0;
 for(int i=0;i<16;++i){
  MainWindow w;DragEventArgs e;IInspectable sender{2};
  auto& pane=w.tab.model.panes[1];
  if(i==1)w.tab.model.split=false;
  if(i==2)w.mFileOperations.confirming=true;
  if(i==3)w.mClosing=true;
  if(i==4)w.mDropReading=true;
  if(i==5)w.mFileOperations.working=true;
  if(i==6)pane.pending[0]=1;
  if(i==7)pane.filesystemPaths[0].clear();
  if(i==8)sender.id=3;
  if(i==9)e.data.isStorage=false;
  if(i==10||i==11||i==13){e.data.isPrivate=true;e.data.isStorage=true;}
  if(i==10)w.mPrivateDragSide=1;
  if(i==13)w.mPrivateDragSide=-1;
  if(i==12)w.tab.model.split=false,sender.id=1;
  if(i==14)pane.routeIds.clear();
  if(i==15)pane.routeIds[0]=0;
  w.OnFileDragOver(sender,e);
  const bool expected=i==0||i==11||i==12;
  const bool ok=(e.accepted==DataPackageOperation::Copy)==expected;
  std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';failed+=!ok;
 }
 return failed?1:0;
}
