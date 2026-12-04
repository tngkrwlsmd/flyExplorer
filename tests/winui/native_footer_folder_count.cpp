// Compile the real footer update with a Shell index bounded by a synthetic cap.
#include <array>
#include <cstddef>
#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
struct Snapshot {
 bool truncated=false;
 std::size_t nextOffset=12,baseOffset=5;
 std::vector<int> children=std::vector<int>(7);
 std::size_t residentEndOffset() const{return baseOffset+children.size();}
};
struct Session {
 Snapshot folder;
 std::size_t frontier=12;
 Snapshot const& snapshot() const{return folder;}
 std::size_t indexedFrontier() const{return frontier;}
};
struct Pane {std::size_t active=0;std::array<unsigned,1> routeIds{1};std::array<Session,1> tabs;};
struct State {
 unsigned visibleRoute=1;
 std::size_t visibleTab=0;
 bool indexedNameProjection=true,indexToComplete=false;
 std::wstring filenameFilter;
 std::size_t matchedFilterCount=4;
};
struct Window {struct Model {int activePane=0;std::array<Pane,2> panes;} model;std::array<State,2> fileLists;};
struct View {
 unsigned selected=2;
 View const& SelectedItems() const{return *this;}
 unsigned Size() const{return selected;}
};
struct TextBlock {std::wstring& value;void Text(std::wstring s){value=s;}};
struct MainWindow {
 Window window;
 std::wstring items,selection;
 unsigned updates=0,info=0;
 Window& ActiveWindowTab(){return window;}
 View LeftFiles() const{return {};}
 View RightFiles() const{return {0};}
 TextBlock ItemCountText(){return {items};}
 TextBlock SelectionCountText(){return {selection};}
 void UpdateCommandAvailability(){++updates;}
 void UpdateFileInfoPane(){++info;}
 void UpdateFooterSummary();
};
#include "footer-count.inc"
int main(){
 int failed=0;
 for(int k=0;k<10;++k){
  MainWindow ui;
  const int side=k==9?1:0;
  ui.window.model.activePane=side;
  auto& session=ui.window.model.panes[side].tabs[0];
  auto& state=ui.window.fileLists[side];
  const bool filtered=k%2==1||k==4||k==6;
  if(filtered)state.filenameFilter=L"owned";
  if(k==0||k==1||k==8||k==9)session.folder.truncated=true;
  if(k==4)session.frontier=10;
  if(k==5||k==6)state.visibleRoute=2;
  if(k==7){state.indexedNameProjection=false;session.folder.baseOffset=0;session.folder.children.resize(12);}
  if(k==8||k==9)state.indexToComplete=true;
  const auto count=k==5||k==6?7:filtered?4:12;
  const bool incomplete=k==0||k==1||k==4||k==8||k==9;
  ui.UpdateFooterSummary();
  const auto expected=std::to_wstring(count)+(incomplete?L"+개 항목":L"개 항목");
  const bool ok=ui.items==expected&&ui.selection==(side==0?L"2개 선택됨":L"")&&ui.updates==1&&ui.info==1;
  failed+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failed?1:0;
}
