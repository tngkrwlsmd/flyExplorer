// Exercise the actual width write and owner checks without native mouse input.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
struct POINT {long x;};
bool GetCursorPos(POINT* point){point->x=320;return true;}
int GetEnvironmentVariableW(wchar_t const*,void*,int){return 0;}
enum class FileViewMode{Details};
struct MainWindow {
 bool mClosing=false,mDetailColumnPointerDrag=true;
 int mDetailColumnPointerSide=0,mDetailColumnPointerColumn=0;
 std::uint64_t mDetailColumnPointerWindowIdentity=7,mDetailColumnPointerRoute=41;
 std::size_t mDetailColumnPointerPaneTab=1;
 long mDetailColumnPointerLastScreenX=300;
 int layouts=0;
 struct Timer {int stops=0;explicit operator bool()const{return true;}void Stop(){++stops;}}
  mDetailColumnDragTimer;
 struct Window {
  std::uint64_t identity=7;
  struct Pane {std::size_t active=1;std::vector<std::uint64_t> routeIds{40,41};};
  struct Model {int activePane=0;std::array<Pane,2> panes;} model;
  struct FileList {FileViewMode viewMode=FileViewMode::Details;
   double nameColumnWidth=200,typeColumnWidth=120,sizeColumnWidth=100;};
  std::array<FileList,2> fileLists;
 } window;
 Window& ActiveWindowTab(){return window;}
 int DetailLayoutProfile(int){return 3;}
 struct Root {
  Root XamlRoot()const{return {};}
  explicit operator bool()const{return false;}
  double RasterizationScale()const{return 1.0;}
 };
 Root RootShell(){return {};}
 MainWindow& StatusText(){return *this;}
 void Text(hstring const&){}
 void ApplyDetailColumnLayout(int){++layouts;}
 void ApplyDetailColumnPointerPosition();
};

#include "column-apply.inc"
int main(){
 int failures=0;
 auto run=[&](MainWindow& w,bool cancel,char const* label){
  w.ApplyDetailColumnPointerPosition();
  bool ok=w.window.fileLists[0].nameColumnWidth==(cancel?200:220)&&
    w.layouts==(cancel?0:1)&&w.mDetailColumnPointerDrag==!cancel&&
    w.mDetailColumnDragTimer.stops==(cancel?1:0);
  std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';failures+=!ok;
 };
 MainWindow same;run(same,false,"same route continues the drag");
 MainWindow replaced;replaced.window.model.panes[0].routeIds[1]=99;
 run(replaced,true,"different route at reused index cancels the drag");
 MainWindow removed;removed.window.model.panes[0].routeIds.pop_back();
 run(removed,true,"missing route cancels without a width write");
 MainWindow other;other.window.model.activePane=1;
 run(other,true,"opposite pane still cancels the drag");
 return failures?1:0;
}
