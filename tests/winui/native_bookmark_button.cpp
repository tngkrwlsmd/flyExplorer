#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <memory>
#include <vector>
#include <string>
#include <utility>
using RoutedEventArgs=int;
using hstring=std::wstring;
using Thickness=std::array<int,4>;
enum class FocusState{Unfocused,Keyboard,Pointer};
enum class VerticalAlignment{Center};
struct TextBlock {
 void Text(wchar_t const*){} void Opacity(double){} void VerticalAlignment(::VerticalAlignment){}
};
template<class T>T box_value(T value){return value;}
template<class T,class U>T unbox_value(U const& value){return static_cast<T>(value);}
struct ToolTipService {template<class T>static void SetToolTip(T,wchar_t const*){}
 template<class T>static void SetToolTip(T,hstring){}};
struct AutomationProperties {template<class T>static void SetName(T,hstring){}};
struct Button {
 static inline int focused=0,nextId=100;
 static inline ::FocusState focusState=::FocusState::Unfocused;
 int id=++nextId;
 hstring path;
 Button()=default;
 Button(int value):id(value){}
 Button(std::nullptr_t):id(0){}
 ::FocusState FocusState()const{return id==focused?focusState : ::FocusState::Unfocused;}
 bool Focus(::FocusState value){focused=id;focusState=value;return true;}
 void Height(int){} void MinWidth(int){} void MaxWidth(int){} void Padding(Thickness){}
 void Content(hstring){}
 void Tag(hstring value){path=std::move(value);}
 struct BoxedPath {
  hstring text;
  explicit operator bool()const{return !text.empty();}
  operator hstring()const{return text;}
 };
 BoxedPath Tag()const{return {path};}
 template<class F>void Click(F){}
 template<class T>T try_as()const{return *this;}
 explicit operator bool()const{return id!=0;}
 bool operator==(Button const& other)const{return id==other.id;}
};
struct IInspectable {Button b;template<class T>T try_as()const{return b;}};
struct Panel {
 std::shared_ptr<std::vector<Button>> storage=std::make_shared<std::vector<Button>>();
 auto& members()const{return *storage;}
 Panel& Children(){return *this;}
 auto begin()const{return members().begin();}
 auto end()const{return members().end();}
 void Clear(){if(std::any_of(begin(),end(),[](auto b){return b.id==Button::focused;}))
   Button::focused=0;
  members().clear();}
 void Append(Button b){members().push_back(b);}
 void Append(TextBlock){}
 bool IndexOf(Button b, std::uint32_t& index)const{
  auto i=std::find(members().begin(),members().end(),b);
  if(i==members().end())return false;
  index=static_cast<std::uint32_t>(i-members().begin());
  return true;
 }
};
struct Weak;
struct MainWindow {
 enum class Vis {Visible,Collapsed};
 struct Home {Vis state=Vis::Visible; Vis Visibility()const{return state;} void Visibility(Vis x){state=x;}} home;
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
 std::uint64_t mBookmarkButtonsWindow=0;
 int mBookmarkButtonsPane=-1;
 struct Store {
  struct Entry{std::wstring name,path;};
  std::vector<Entry> entries;
  auto const& items()const{return entries;}
 } mBookmarks;
 Weak get_weak();
 void RefreshBookmarks();
 void RefreshHomeOverview(){}
 Panel& BookmarkButtonsPanel(){return panel;}
 MainWindow& StatusText(){return *this;}
 void Text(wchar_t const*){++errors;}
};
struct Weak {MainWindow* ptr;auto get()const{return ptr;}};
struct ButtonBinder {
 template<class F>void Click(F f){f({event},0);}
 Button event;
};
Weak MainWindow::get_weak(){return {this};}
#include "bookmark-open.inc"
#include "bookmark-refresh.inc"
int main(){
 int errors=0;
 auto probe=[&](std::vector<Button> live,Button event,bool closing,bool available,
                int calls,int notices,char const* label,
                std::uint64_t currentWindow=5,int currentPane=1,bool stillSaved=true){
  MainWindow w;w.mClosing=closing;w.pathAvailable=available;w.panel.members()=live;
  Weak weak{&w};
  std::wstring target=L"synthetic";
  if(stillSaved)w.mBookmarks.entries={{L"label",target}};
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
 probe({{1}}, {1},false,true,0,0,"attached button without a saved path is ignored",5,1,false);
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
 auto rebuild=[&](int scenario,bool expected,char const* label){
  MainWindow w;
  w.mBookmarks.entries={{L"same",L"alpha"},{L"same",L"beta"}};
  w.RefreshBookmarks();
  auto oldId=w.panel.members().back().id;
  auto state=scenario==2?FocusState::Pointer:FocusState::Keyboard;
  w.panel.members().back().Focus(state);
  if(scenario==1)w.mBookmarks.entries={{L"same",L"alpha"}};
  if(scenario==3)++w.tab.identity;
  if(scenario==4)w.tab.model.activePane=0;
  if(scenario==5)Button::focused=77; // keyboard focus outside the bookmark bar
  if(scenario==0)w.mBookmarks.entries={{L"renamed",L"beta"},{L"same",L"alpha"}};
  w.RefreshBookmarks();
  int wanted=expected?w.panel.members().front().id:scenario==5?77:0;
  bool ok=Button::focused==wanted&&oldId!=w.panel.members().front().id&&
    (!expected||Button::focusState==FocusState::Keyboard);
  std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';errors+=!ok;
 };
 rebuild(0,true,"same path restores keyboard focus even when renamed and reordered");
 rebuild(1,false,"removed path does not focus another bookmark with same name");
 rebuild(2,false,"pointer focus is not promoted to keyboard focus");
 rebuild(3,false,"new window owner does not inherit focus");
 rebuild(4,false,"opposite pane owner does not inherit focus");
 rebuild(5,false,"focus outside the bookmark bar is not stolen");
 return errors?1:0;
}
