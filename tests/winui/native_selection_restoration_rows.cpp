// Compile the production selection capture with live, detached and malformed rows.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

struct Row {
 int identity,tag=-1;
 explicit operator bool() const{return identity!=0;}
 struct TagValue {
  int value;
  explicit operator bool() const{return value!=-1;}
 };
 TagValue Tag() const{return {tag};}
};
namespace winrt {
 template<class T> T unbox_value(Row::TagValue tag){
  if(tag.value<0)throw std::runtime_error("not a numeric row tag");
  return static_cast<T>(tag.value);
 }
}
using ListViewItem=Row;
struct Item {
 Row row;
 template<class T> T try_as() const{return row;}
};
struct RowCollection {
 std::vector<Item> entries;
 bool IndexOf(Item const& item,std::uint32_t& index) const {
  for(std::uint32_t i=0;i<entries.size();++i){
   if(entries[i].row.identity==item.row.identity){index=i;return true;}
  }
  return false;
 }
};
struct View {
 std::vector<Item> selected;
 RowCollection items;
 auto const& SelectedItems() const{return selected;}
 auto const& Items() const{return items;}
};
struct Render {
 std::vector<std::uint64_t> renderedLogical{0,1,2};
 std::vector<std::wstring> renderedPaths{L"A",L"B",L"C"};
};
struct Window {std::array<Render,2> fileLists;};
struct Probe {
 Window w;
 Window& ActiveWindowTab(){return w;}
 std::vector<std::wstring> Capture(View const& view,int side,bool sameRenderedFolder,bool revealAfterRefresh){
  std::vector<std::wstring> selected;
#include "selection-restoration.inc"
  return selected;
 }
};
int main(){
 const Item a{{10,0}},b{{11,1}},detached{{12,0}},badTag{{13,-2}},
            heading{{14,-1}},unmapped{{15,8}},missingPath{{16,2}};
 int failed=0;
 for(int k=0;k<9;++k){
  Probe p;
  View v;
  v.items.entries={a,b,badTag,heading,unmapped,missingPath};
  switch(k){
   case 0:v.selected={a,b};break;
   case 1:v.selected={detached};break;
   case 2:v.selected={badTag,a};break;
   case 3:v.selected={heading,a};break;
   case 4:v.selected={unmapped};break;
   case 5:v.selected={missingPath};p.w.fileLists[0].renderedPaths.resize(2);break;
   case 6:case 7:v.selected={a};break;
   default:v.selected={detached,b};break;
  }
  std::vector<std::wstring> expected;
  if(k==0||k==2||k==3)expected.push_back(L"A");
  if(k==0||k==8)expected.push_back(L"B");
  bool ok=false;
  try{ok=p.Capture(v,0,k!=6,k==7)==expected;}catch(...){}
  failed+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failed?1:0;
}
