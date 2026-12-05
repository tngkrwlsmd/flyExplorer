#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
struct ListViewItem {
 int id{};
 std::uint64_t logical{};
 explicit operator bool()const{return id!=0;}
 auto Tag()const{return logical;}
 template<class T>T try_as()const{return *this;}
};
struct Collection {
 std::vector<ListViewItem> const& rows;
 auto begin()const{return rows.begin();}
 auto end()const{return rows.end();}
 std::size_t Size()const{return rows.size();}
 bool IndexOf(ListViewItem r,std::uint32_t& n)const{
  auto i=std::find_if(rows.begin(),rows.end(),[&](auto x){return x.id==r.id;});
  n=static_cast<std::uint32_t>(i-rows.begin());return i!=rows.end();
 }
};
struct List{
 std::vector<ListViewItem> rows{{1,1},{2,2}},selected{{1,1}};
 Collection Items()const{return {rows};}
 Collection SelectedItems()const{return {selected};}
};
template<class T>T unbox_value(std::uint64_t v){return static_cast<T>(v);}
namespace fxfile::shelltransfer {constexpr size_t kMaxItems=1024,kMaxSourcePathUnits=8000;}
struct Item {
 std::wstring parsingName;
 bool isFileSystem()const{return true;}
 bool isFolder()const{return false;}
};
struct Session {
 std::vector<Item> items{{L""},{L"one"},{L"two"}};
 Item const* indexedItem(std::size_t i)const{return i<items.size()?&items[i]:nullptr;}
};
struct Pane {std::vector<Session> tabs{Session{}};};
struct Host {
 int accepted=0;
 List left;
 Pane pane;
 std::vector<std::wstring> rendered{L"",L"one",L"two"};
 Host* ui=this;
 Host& StatusText(){return *this;}
 void Text(wchar_t const*){}
 bool IsCurrentRenderedFileRow(int,List const& list,ListViewItem row,
                               std::uint64_t logical,std::wstring const& path){
  std::uint32_t idx{};
  return list.Items().IndexOf(row,idx)&&logical<rendered.size()&&rendered[logical]==path;
 }
 void opening(ListViewItem anchor){
  const int side=0;
  const std::size_t tab=0;
  auto& list=left;
  const auto count=list.SelectedItems().Size();
#include "app-menu-opening.inc"
  ++accepted;
 }
 void clicking(){
  const int side=0;
  const std::size_t tab=0;
  auto& selectedView=left;
  std::vector<std::uint64_t> expectedIds{1};
  std::vector<std::pair<std::uint64_t,std::wstring>> paths{{1,L"one"}};
  auto* expected=&expectedIds;
  auto* expectedPaths=&paths;
#include "app-menu-click.inc"
  ++accepted;
 }
};
int main(){
 int failures=0;
 auto test=[&](bool opening, bool allowed, int scenario,char const* label){
  Host host;
  ListViewItem anchor{1,1};
  if(scenario==1)anchor={99,1};
  if(scenario==2)host.left.selected={{99,1}};
  if(scenario==3)host.rendered[1]=L"stale";
  if(scenario==4)host.left.selected={{2,2}};
  if(scenario==5)host.pane.tabs[0].items[1].parsingName=L"replacement";
  if(opening)host.opening(anchor);else host.clicking();
  const bool pass=host.accepted==static_cast<int>(allowed);
  std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failures+=!pass;
 };
 test(true,true,0,"current anchor and selection open normally");
 test(true,false,1,"retired anchor does not open the menu");
 test(true,false,2,"retired selection does not open the menu");
 test(true,false,3,"menu cannot bind to a mismatched rendered path");
 test(false,true,0,"matching delayed click still executes exactly once");
 test(false,false,2,"delayed click with a detached current selection is ignored");
 test(false,false,3,"delayed click with a mismatched rendered path is ignored");
 test(false,false,4,"different live selection still invalidates the menu");
 test(false,false,5,"reused logical identity with changed model path remains blocked");
 return failures?1:0;
}
