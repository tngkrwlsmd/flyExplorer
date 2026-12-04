// Run the actual view selection handler against synthetic controls.
#include <array>
#include <iostream>
#include <string>
using hstring=std::wstring;
enum class FileViewMode{Details,List};
struct MainWindow {
 struct Window {
  struct Model{int activePane=0;}model;
  struct List{FileViewMode viewMode=FileViewMode::Details;};
  std::array<List,2> fileLists;
 } w;
 bool mDetailColumnPointerDrag=true;
 int mDetailColumnPointerSide=0,mDetailColumnPointerColumn=2;
 struct Timer{int stops=0;explicit operator bool()const{return true;}void Stop(){++stops;}} mDetailColumnDragTimer;
 int persisted=0;
 struct Preferences {void setDefaultViewMode(int){}} mPreferencesCoordinator;
 struct Bar {void SetViewIndex(int){}} bar;
 Window& ActiveWindowTab(){return w;}
 Bar* fileBar(){return &bar;}
 void ScheduleFileDetails(int){}void FillFiles(int){}
 void UpdateSelectionChrome(){}void UpdateFooterSummary(){}
 MainWindow& StatusText(){return *this;}void Text(hstring const&){}
 void PersistPreferences(){++persisted;}
 void UpdateView(int selection);
};
#include "column-view-switch.inc"
int main(){
 int fails=0;
 auto check=[&](bool ok,char const* what){
  std::cout<<(ok?"PASS ":"FAIL ")<<what<<'\n';fails+=!ok;
 };
 MainWindow changed;changed.UpdateView(1);
 check(!changed.mDetailColumnPointerDrag&&changed.mDetailColumnPointerSide==-1&&
  changed.mDetailColumnPointerColumn==-1&&changed.mDetailColumnDragTimer.stops==1&&
  changed.w.fileLists[0].viewMode==FileViewMode::List,"leaving details cancels before the next timer tick");
 changed.UpdateView(0);
 check(!changed.mDetailColumnPointerDrag&&changed.mDetailColumnDragTimer.stops==1&&
  changed.w.fileLists[0].viewMode==FileViewMode::Details&&changed.persisted==2,
  "return to details cannot reactivate the old drag");
 MainWindow same;same.UpdateView(0);
 check(same.mDetailColumnPointerDrag&&same.mDetailColumnDragTimer.stops==0,
  "reselecting the same view leaves the live gesture alone");
 MainWindow invalid;invalid.UpdateView(-1);
 check(invalid.mDetailColumnPointerDrag&&invalid.mDetailColumnDragTimer.stops==0&&invalid.persisted==0,
  "invalid view has no effects");
 MainWindow other;other.w.model.activePane=1;other.UpdateView(1);
 check(other.mDetailColumnPointerDrag&&other.mDetailColumnDragTimer.stops==0&&
  other.w.fileLists[1].viewMode==FileViewMode::List,"other pane has no authority to cancel this gesture");
 return fails?1:0;
}
