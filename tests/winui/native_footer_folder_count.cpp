// Compile the real footer update with a Shell index bounded by a synthetic cap.
#include <array>
#include <cstddef>
#include <cstdint>
#include <unordered_set>
#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
struct Snapshot {
 bool truncated=false;
 std::wstring parsingName=L"folder";
 std::size_t nextOffset=12,baseOffset=5;
 std::vector<int> children=std::vector<int>(7);
 std::size_t residentEndOffset() const{return baseOffset+children.size();}
};
struct Session {
 Snapshot folder;
 std::size_t frontier=12;
 Snapshot const& snapshot() const{return folder;}
 std::size_t indexedFrontier() const{return frontier;}
 std::vector<int> nameIndex() const{return std::vector<int>(frontier);}
};
struct Pane {std::size_t active=0;std::array<unsigned,1> routeIds{1};std::array<Session,1> tabs;};
struct State {
 unsigned visibleRoute=1;
 std::size_t visibleTab=0;
 bool indexedNameProjection=true,indexToComplete=false;
 std::wstring filenameFilter;
 std::wstring renderedFolder=L"folder";
 std::size_t matchedFilterCount=4;
 int sortMode=0;
 bool indexedMetadataSort=false,metadataPublished=false;
 bool metadataCurrent(std::uint64_t route,std::size_t tab,std::size_t count)const{
  return route==visibleRoute&&tab==visibleTab&&count==12&&metadataPublished;
 }
};
struct Window {unsigned identity=1;struct Model {int activePane=0;std::array<Pane,2> panes;} model;std::array<State,2> fileLists;};
struct IInspectable {
    std::uintptr_t identity=0;
    bool file=true;
    std::uint64_t value=1;
    explicit operator bool()const{return identity!=0;}
    std::uint64_t Tag()const{return file?value:0;}
    template<class T>T try_as()const{return *this;}
};
using ListViewItem=IInspectable;
namespace winrt {
    template<class T>T unbox_value(std::uint64_t value){
        if(value==99)throw "wrong type";
        return static_cast<T>(value);
    }
    void* get_abi(IInspectable item){return reinterpret_cast<void*>(item.identity);}
}
struct Rows:std::vector<IInspectable>{
    unsigned Size()const{return static_cast<unsigned>(size());}
    bool IndexOf(IInspectable row,std::uint32_t& index)const{
        for(index=0;index<size();++index)if((*this)[index].identity==row.identity)return true;
        return false;
    }
};
struct View {
    std::uint64_t owner=1;
    Rows visible,selected;
    Rows const& SelectedItems()const{return selected;}
    Rows const& Items()const{return visible;}
    std::uint64_t Tag()const{return owner;}
};
struct TextBlock {std::wstring& value;void Text(std::wstring s){value=s;}};
struct MainWindow {
 Window window;
 std::wstring items,selection;
 unsigned updates=0,info=0;
 bool mPopulatingFileLists=false;
 View left,right;
 MainWindow(){left.visible=left.selected=Rows{{{11},{12}}};}
 Window& ActiveWindowTab(){return window;}
 View LeftFiles() const{return left;}
 View RightFiles() const{return right;}
 TextBlock ItemCountText(){return {items};}
 TextBlock SelectionCountText(){return {selection};}
 void UpdateCommandAvailability(){++updates;}
 void UpdateFileInfoPane(){++info;}
 void UpdateFooterSummary();
};
#include "footer-count.inc"
int main(){
 int failed=0;
 for(int k=0;k<22;++k){
  MainWindow ui;
  const int side=k==9?1:0;
  ui.window.model.activePane=side;
  auto& session=ui.window.model.panes[side].tabs[0];
  auto& state=ui.window.fileLists[side];
  const bool filtered=k%2==1||k==4||k==6||k>=18;
  if(filtered)state.filenameFilter=L"owned";
  if(k==0||k==1||k==8||k==9)session.folder.truncated=true;
  if(k==4)session.frontier=10;
  if(k==5||k==6)state.visibleRoute=2;
  if(k==7){state.indexedNameProjection=false;session.folder.baseOffset=0;session.folder.children.resize(12);}
  if(k==8||k==9)state.indexToComplete=true;
  if(k==10)ui.left.owner=2;
  if(k==11)ui.left.owner=99;
  if(k==12)state.visibleTab=1;
  if(k==13)state.renderedFolder=L"other";
  if(k==14){ui.left.visible.push_back({13,false});ui.left.selected.push_back({13,false});}
  if(k==15)ui.left.selected.push_back({81});
  if(k==16){
      for(int row=20;row<32;++row){
          IInspectable item{static_cast<std::uintptr_t>(row),row!=30};
          if(row!=31)ui.left.visible.push_back(item);
          ui.left.selected.push_back(item);
      }
  }
  if(k==17)ui.mPopulatingFileLists=true;
  if(k>=18){
      state.sortMode=2;
      state.indexedMetadataSort=true;
      state.metadataPublished=k==19||k==21;
      if(k==18||k==20)state.matchedFilterCount=0;
      if(k==20){session.folder.baseOffset=0;session.folder.children.resize(12);}
      if(k==21){state.metadataPublished=false;state.sortMode=0;state.indexedMetadataSort=false;}
  }
  const auto count=k==5||k==6||k==12?7:k==18||k==20?0:filtered?4:12;
  const bool incomplete=k==0||k==1||k==4||k==8||k==9||k==18||k==20;
  ui.UpdateFooterSummary();
  const auto expected=std::to_wstring(count)+(incomplete?L"+개 항목":L"개 항목");
  const auto selection=k==16?L"12개 선택됨":
      side==1||k==5||k==6||(k>=10&&k<=13)||k==17?L"":L"2개 선택됨";
  const bool ok=ui.items==expected&&ui.selection==selection&&ui.updates==1&&ui.info==1;
  failed+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failed?1:0;
}
