#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>
struct ListViewItem {
 int id=0;
 explicit operator bool() const{return id!=0;}
 bool Tag() const{return id>0;}
 template<class T>T try_as()const{return {id};}
 bool operator==(ListViewItem const&) const=default;
};
struct RowList {
 std::vector<ListViewItem> entries;
 bool IndexOf(ListViewItem item,std::uint32_t& pos) const {
  auto it=std::find(entries.begin(),entries.end(),item);
  if(it==entries.end())return false;
  pos=static_cast<std::uint32_t>(it-entries.begin());
  return true;
 }
};
struct View {RowList items,selected;auto& Items(){return items;} auto& SelectedItems(){return selected;}};
struct Args{std::vector<ListViewItem> added;auto& AddedItems(){return added;}};
struct Window {
 struct Tab {struct Model {int activePane=1;} model;} tab;
 auto& ActiveWindowTab(){return tab;}
 void ActivatePane(int side){tab.model.activePane=side;}
 bool recalc(View view,Args args){
  constexpr int side=0;
  [&]{
#include "selection-focus.inc"
  }();
  return tab.model.activePane==side;
 }
};
int main(){
 int failed=0;
 auto test=[&](View view,Args args,bool expected,char const* name){
  Window win;bool pass=win.recalc(view,args)==expected;
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';
  failed+=!pass;
 };
 test({{{{1},{2}}},{{{1}}}},{{{1}}},true,"live selected item");
 test({{{{1},{2}}},{}},{{{1}}},false,"visible now deselected");
 test({{{{1},{2}}},{{{2}}}},{{{1}}},false,"new selection supersedes old event");
 test({{{{2}}},{{{2}}}},{{{1}}},false,"filtered old item");
 test({{{{-1}}},{{{-1}}}},{{{-1}}},false,"group heading");
 test({{{{1}}},{{{1}}}},{{}},false,"clear event");
 test({{{{1},{2}}},{{{2}}}},{{{1},{2}}},true,"mixed event contains current selection");
 return failed?1:0;
}
