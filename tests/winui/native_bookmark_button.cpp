#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>
#include <string>
using RoutedEventArgs=int;
struct Button {
 int id=0;
 explicit operator bool()const{return id!=0;}
 bool operator==(Button const&)const=default;
};
struct IInspectable {Button b;template<class T>T try_as()const{return b;}};
struct Panel {
 std::vector<Button> members;
 Panel const& Children()const{return *this;}
 bool IndexOf(Button b, std::uint32_t& index)const{
  auto i=std::find(members.begin(),members.end(),b);
  if(i==members.end())return false;
  index=static_cast<std::uint32_t>(i-members.begin());
  return true;
 }
};
struct MainWindow {
 enum class Vis {Visible,Collapsed};
 struct Home {Vis state=Vis::Visible; void Visibility(Vis x){state=x;}} home;
 using Visibility=Vis;
 struct Restore {int resets=0; void reset(int){++resets;}} mWorkspaceRestore;
 struct Tab {std::uint64_t identity=5;struct Model {int activePane=1;} model;} tab;
 Tab& ActiveWindowTab(){return tab;}
 Home& HomeOverviewPanel(){return home;}
 bool OpenBookmarkFolder(std::wstring const&);
 bool OpenFolder(std::wstring const& path);
 std::uint64_t QueuePath(int,std::wstring const&){++requests;return pathAvailable?1:0;}
 bool mClosing=false;
 bool pathAvailable=true;
 int requests=0,errors=0;
 Panel panel;
 Panel& BookmarkButtonsPanel(){return panel;}
 MainWindow& StatusText(){return *this;}
 void Text(wchar_t const*){++errors;}
};
struct Weak {MainWindow* ptr;auto get()const{return ptr;}};
struct ButtonBinder {
 template<class F>void Click(F f){f({event},0);}
 Button event;
};
#include "bookmark-open.inc"
int main(){
 int errors=0;
 auto probe=[&](std::vector<Button> live,Button event,bool closing,bool available,
                int calls,int notices,char const* label,
                std::uint64_t currentWindow=5,int currentPane=1){
  MainWindow w;w.mClosing=closing;w.pathAvailable=available;w.panel.members=live;
  Weak weak{&w};
  std::wstring target=L"synthetic";
  [[maybe_unused]] const std::uint64_t ownerWindow=5;
  [[maybe_unused]] const int ownerPane=1;
  w.tab.identity=currentWindow;w.tab.model.activePane=currentPane;
  ButtonBinder button{event};
#include "bookmark-click.inc"
  bool ok=w.requests==calls&&w.errors==notices;
  std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';errors+=!ok;
 };
 probe({{1}}, {1},false,true,1,0,"live bookmark opens");
 probe({{2}}, {1},false,true,0,0,"replaced bookmark ignored");
 probe({}, {1},false,true,0,0,"removed bookmark ignored");
 probe({{1}}, {1},true,true,0,0,"closing window ignores old event");
 probe({{1}}, {1},false,false,1,1,"live invalid target retains failure notice");
 probe({{1}}, {1},false,true,0,0,"old window action ignored even when button still attached",6,1);
 probe({{1}}, {1},false,true,0,0,"old pane action ignored even when button still attached",5,0);
 auto submit=[&](std::wstring target,bool canSubmit,bool expected,char const* name){
  MainWindow window;window.pathAvailable=canSubmit;
  const auto accepted=window.OpenBookmarkFolder(target);
  const bool visible=window.home.state==MainWindow::Vis::Visible;
  const bool ok=accepted==expected&&visible==!expected&&
      window.mWorkspaceRestore.resets==(expected?1:0);
  std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';errors+=!ok;
 };
 submit(L"owned",false,false,"queue refusal keeps home and restore state");
 submit(L"owned",true,true,"accepted request closes home and resets restore");
 submit(L"",true,false,"blank target does not close home");
 return errors?1:0;
}
