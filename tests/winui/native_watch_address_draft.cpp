// Execute the production address-presentation block with synthetic controls.
#include <iostream>
#include <string>

using hstring=std::wstring;
enum class FocusState {Unfocused, Keyboard};
enum class Visibility {Collapsed, Visible};

struct Editor {
 hstring value=L"unfinished";
 double opacity=1.0;
 ::FocusState focus=::FocusState::Unfocused;
 int writes=0;
 double Opacity() const{return opacity;}
 ::FocusState FocusState() const{return focus;}
 void Text(hstring next){value=next;++writes;}
};

struct Panel {
 ::Visibility state=::Visibility::Collapsed;
 ::Visibility Visibility() const{return state;}
};

struct Input {
 Editor editor;
 Panel panel;
 hstring breadcrumb;
 bool matches=false;
 struct EditorHandle {
  Editor& state;
  double Opacity() const{return state.Opacity();}
  ::FocusState FocusState() const{return state.FocusState();}
  void Text(hstring next){state.Text(next);}
 };
 EditorHandle AddressBox(){return {editor};}
 Panel& AddressSuggestionPanel(){return panel;}
 bool AddressSuggestionsMatchEdit() const{return matches;}
 hstring FriendlyAddress(hstring const& address) const{return L"display:"+address;}
 void UpdateBreadcrumb(hstring const& address){breadcrumb=address;}
 enum class Action {Open, Refresh};
 struct Completion {int side; Action action; bool recovered=false;};
 struct Workspace {struct Model {int activePane=0;} model;} window;
 struct Status { hstring value=L"marker"; hstring Text() const{return value;} } status;
 Workspace& ActiveWindowTab(){return window;}
 Status& StatusText(){return status;}
 void Refresh(hstring const& next,bool preserve){status.value=next;render(preserve);}
 void complete(Completion completed){
#include "watch-complete-address.inc"
 }
 void render([[maybe_unused]] bool preserveAddressDraft){
  struct Nav {
   struct Snapshot {hstring parsingName=L"C:/test";};
   Snapshot snapshot() const{return {};}
  } nav;
#include "watch-address.inc"
 }
};

int main(){
 int failures=0;
 for(int k=0;k<7;++k){
  Input ui;
  if(k==0||k==2||k==3)ui.editor.focus=FocusState::Keyboard;
  if(k==2)ui.editor.opacity=0.0;
  if(k==1||k==4)ui.panel.state=Visibility::Visible;
  if(k==1||k==5)ui.matches=true;
  ui.render(k!=3);
  const bool preserve=k==0||k==1;
  const bool ok=ui.breadcrumb==L"C:/test"&&ui.editor.writes==(preserve?0:1)&&
    ui.editor.value==(preserve?L"unfinished":L"display:C:/test");
  failures+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 auto completion=[&](const char* name,int active,int side,Input::Action action,
                       bool editorActive,bool preserve) {
  Input ui;
  ui.window.model.activePane=active;
  if(editorActive)ui.editor.focus=FocusState::Keyboard;
  ui.complete({side,action});
  const bool ok=ui.breadcrumb==L"C:/test"&&ui.editor.writes==(preserve?0:1)&&
    ui.editor.value==(preserve?L"unfinished":L"display:C:/test")&&
    (ui.status.value==L"marker")== (active!=side);
  std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';
  failures+=!ok;
 };
 using Action=Input::Action;
 completion("left foreground draft and right open",0,1,Action::Open,true,true);
 completion("right foreground draft and left open",1,0,Action::Open,true,true);
 completion("background refresh while editing",0,1,Action::Refresh,true,true);
 completion("foreground open resets previous draft",0,0,Action::Open,true,false);
 completion("foreground refresh preserves active draft",0,0,Action::Refresh,true,true);
 completion("background open without address edit",0,1,Action::Open,false,false);
 return failures?1:0;
}
