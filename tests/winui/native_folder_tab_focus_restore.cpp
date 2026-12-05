#include <cstddef>
#include <cstdint>
#include <iostream>
using std::size_t;
int calls=0;
enum class FocusState { Keyboard };
struct TabViewItem {
 int id;
 template<class T> T as() {return T{id};}
 bool operator==(TabViewItem const&) const=default;
 bool Focus(FocusState) const{++calls;return true;}
};
struct View {
 int pick=1; size_t size=2; int id=7;
 size_t Size(){return size;} int SelectedIndex(){return pick;}
 View& TabItems(){return *this;} TabViewItem GetAt(uint32_t){return {id};}
};
struct Window {
 struct Tab {uint64_t identity=9; struct Model {size_t activePane=0; struct Pane {size_t active=1;} panes[2];} model;} tab;
 bool mClosing=false;
 Tab& ActiveWindowTab(){return tab;}
 void Left(View view, TabViewItem selectedTab, uint64_t windowIdentity, size_t index){
#include "Left.inc"
 }
 void Right(View view, TabViewItem selectedTab, uint64_t windowIdentity, size_t index){
#include "Right.inc"
 }
};
int main(){
 int failures=0, checks=0;
 for(int side=0;side<2;++side){
  for(int scenario=0;scenario<9;++scenario){
   Window w; View v; TabViewItem selected{7}; calls=0;
   w.tab.model.activePane=side;
   if(scenario==1) w.tab.model.activePane=1-side;
   if(scenario==2) w.tab.identity=10;
   if(scenario==3) w.mClosing=true;
   if(scenario==4) w.tab.model.panes[side].active=0;
   if(scenario==5) v.pick=0;
   if(scenario==6) v.size=1;
   if(scenario==7) v.id=8;
   if(scenario==8) w.tab.model.panes[1-side].active=0;
   if(side==0)w.Left(v,selected,9,1);else w.Right(v,selected,9,1);
   bool pass=calls==((scenario==0||scenario==8)?1:0);
   std::cout<<(pass?"PASS ":"FAIL ")<<side<<":"<<scenario<<"\n";
   failures+=!pass; ++checks;
  }
 }
 std::cout<<checks<<" checks; "<<failures<<" failures\n";
 return failures>0;
}
