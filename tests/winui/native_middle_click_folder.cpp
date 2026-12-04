// Compile the production middle-button branch with a replaced row/model fixture.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

template<typename T> T unbox_value(std::uint64_t tag){return static_cast<T>(tag);}
struct Row {std::uint64_t Tag() const{return 0;}};
struct View {
 bool present=true;
 View const& Items() const{return *this;}
 bool IndexOf(Row const&,std::uint32_t& index) const{index=0;return present;}
};
struct Entry {
 std::wstring parsingName=L"C:/owned";
 bool folder=true,filesystem=true;
 bool isFolder() const{return folder;}
 bool isFileSystem() const{return filesystem;}
};
struct Session {
 Entry entry;
 bool exists=true;
 Entry const* indexedItem(std::size_t logical) const{return exists&&logical==0?&entry:nullptr;}
};
struct Pane {unsigned active=0;std::vector<int> pending{0};std::vector<Session> tabs{Session{}};};
struct Render {std::vector<std::uint64_t> renderedLogical{0};std::vector<std::wstring> renderedPaths{L"C:/owned"};};
struct Window {
 struct Model {bool split=true;std::array<Pane,2> panes;} model;
 std::array<Render,2> fileLists;
};
struct Point {
 Point const& Properties() const{return *this;}
 bool IsMiddleButtonPressed() const{return true;}
};
struct Args {bool handled=false;void Handled(bool v){handled=v;}};
struct MainWindow {
 bool mClosing=false;
 Window w;
 std::array<View,2> views;
 std::wstring opened;
 int openedSide=-1;
 Window& ActiveWindowTab(){return w;}
 View LeftFiles() const{return views[0];}
 View RightFiles() const{return views[1];}
 void OpenFolderInNewPaneTab(int side,std::wstring const& path){openedSide=side;opened=path;}
 void Middle(int side,Row row,Point point,Args& args){
#include "middle-click-folder.inc"
 }
};
int main(){
 int failed=0;
 for(int k=0;k<12;++k){
  MainWindow ui;
  Args args;
  const int side=k==1||k==3||k==10?1:0;
  auto& pane=ui.w.model.panes[side];
  auto& render=ui.w.fileLists[side];
  auto& entry=pane.tabs[0].entry;
  if(k==2||k==3)ui.views[side].present=false;
  if(k==4)render.renderedLogical={2};
  if(k==5)render.renderedPaths={};
  if(k==6)render.renderedPaths={L"C:/formerly-owned"};
  if(k==7)pane.pending[0]=1;
  if(k==8)entry.folder=false;
  if(k==9)entry.filesystem=false;
  if(k==10)ui.w.model.split=false;
  if(k==11)ui.mClosing=true;
  ui.Middle(side,Row{},Point{},args);
  const bool ok=k<2?args.handled&&ui.openedSide==side&&ui.opened==L"C:/owned":
                    !args.handled&&ui.openedSide==-1&&ui.opened.empty();
  failed+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failed?1:0;
}
