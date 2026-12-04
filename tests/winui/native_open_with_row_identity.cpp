// Compile the real picker preflight using inert rows and a synthetic file model.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
struct TagValue { std::uint64_t value{}; explicit operator bool() const {return value!=0;} };
namespace winrt {template<class T> T unbox_value(TagValue tag){return static_cast<T>(tag.value);}}
struct ListViewItem {
 bool present=true;
 TagValue Tag()const{return {7};}
 explicit operator bool()const{return present;}
};
struct Picked {
 explicit operator bool()const{return true;}
 bool operator==(Picked const&)const=default;
 template<class T> T try_as() const{return T{};}
};
struct Rows {
 bool attached=true;
 unsigned count=1;
 bool IndexOf(Picked,std::uint32_t& i)const{i=0;return attached;}
 unsigned Size()const{return count;}
};
struct View {
 TagValue tag{11};
 Rows rows;
 TagValue Tag()const{return tag;}
 Rows Items()const{return rows;}
 Rows SelectedItems()const{return rows;}
 Picked SelectedItem()const{return {};}
};
struct MainWindow {
 bool mClosing{},mPopulatingFileLists{};
 struct Operations {bool busy()const{return false;}} mFileOperations;
 struct Entry {
  std::wstring parsingName=L"C:\\Current\\Shown.txt";
  bool isFileSystem()const{return true;}
  bool isFolder()const{return false;}
 };
 struct Session {
  Entry entry;
  Entry const* indexedItem(std::size_t i)const{return i==7?&entry:nullptr;}
  struct Snapshot {std::wstring parsingName=L"C:\\Current";} state;
  Snapshot const& snapshot()const{return state;}
 };
 struct Pane {
  std::size_t active=0;
  std::array<Session,1> tabs;
  std::array<int,1> pending{};
  std::array<std::uint64_t,1> routeIds{23};
  std::array<std::wstring,1> filesystemPaths{L"C:\\Current"};
 };
 struct Display {
  std::size_t visibleTab=0;
  std::uint64_t visibleRoute=23;
  std::wstring renderedFolder=L"C:\\Current";
  std::vector<std::uint64_t> renderedLogical{7};
  std::vector<std::wstring> renderedPaths{L"C:\\Current\\Shown.txt"};
 };
 struct Workspace {
  std::uint64_t identity=11;
  struct Model {int activePane=0;bool split=true;std::array<Pane,2> panes;} model;
  std::array<Display,2> fileLists;
 } w;
 View view;
 struct Status {void Text(wchar_t const*){}} status;
 std::wstring requestedPath;
 Workspace& ActiveWindowTab(){return w;}
 View LeftFiles(){return view;}
 View RightFiles(){return view;}
 Status& StatusText(){return status;}
 int activationChange{};
 Session& Current(){return w.model.panes[w.model.activePane].tabs[0];}
 void ActivatePane(int side){
  w.model.activePane=side;
  if(activationChange==1)
   w.fileLists[side].visibleRoute=++w.model.panes[side].routeIds[0];
  if(activationChange==2)++w.identity;
  if(activationChange==3)w.model.split=false;
 }
 void OpenSelectedFolder(int);
 void OpenSelectedWith(int);
};
#ifdef FLY_TEST_DEFAULT_OPEN
#include "default-open-preflight.inc"
#else
#include "open-with-preflight.inc"
#endif

int main(){
 int failed=0;
#ifdef FLY_TEST_DEFAULT_OPEN
 constexpr int total=17;
#else
 constexpr int total=12;
#endif
 for(int test=0;test<total;++test){
  MainWindow ui;
  int side=0;
  auto& d=ui.w.fileLists[0];
  auto& pane=ui.w.model.panes[0];
  if(test==1)d.renderedFolder=L"C:\\Old";
  if(test==2)pane.tabs[0].entry.parsingName=L"C:\\Current\\Replacement.txt";
  if(test==3)ui.view.tag={99};
  if(test==4)ui.view.rows.attached=false;
  if(test==5)d.renderedLogical={6};
  if(test==6)d.renderedPaths.clear();
  if(test==7)ui.mPopulatingFileLists=true;
  if(test==8)pane.pending[0]=9;
  if(test==9)ui.view.rows.count=2;
  if(test==10)d.visibleRoute=98;
  if(test==11){side=1;ui.w.model.activePane=1;ui.w.model.split=false;}
#ifdef FLY_TEST_DEFAULT_OPEN
  if(test==9){ // The preflight resolves the row; the existing file branch handles multi-select.
   ui.view.rows.count=1;
   pane.filesystemPaths[0].clear(); // A Shell folder needs no filesystem path.
  }
  if(test==12)ui.activationChange=1;
  if(test==13)ui.activationChange=2;
  if(test==14||test==15){
   side=1;ui.w.model.activePane=0;
   if(test==14)ui.activationChange=3;
  }
  if(test==16){
   pane.tabs[0].entry.parsingName=L"::{virtual-folder}";
   d.renderedPaths={L"::{virtual-folder}"};
   pane.filesystemPaths[0].clear();
  }
  ui.OpenSelectedFolder(side);
  const bool ok=test==16?ui.requestedPath==L"::{virtual-folder}":
      test==0||test==9||test==15?ui.requestedPath==LR"(C:\Current\Shown.txt)":ui.requestedPath.empty();
#else
  ui.OpenSelectedWith(side);
  const bool ok=test==0?ui.requestedPath==LR"(C:\Current\Shown.txt)":ui.requestedPath.empty();
#endif
  std::cout<<(ok?"PASS ":"FAIL ")<<test<<'\n';failed+=!ok;
 }
 return failed?1:0;
}
