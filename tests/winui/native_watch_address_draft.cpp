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
 void HideAddressSuggestions(){panel.state=Visibility::Collapsed;}
 hstring FriendlyAddress(hstring const& address) const{return L"display:"+address;}
 void UpdateBreadcrumb(hstring const& address){breadcrumb=address;}
 enum class Action {Open, Refresh};
 enum class Kind {Applied, NoChange};
 struct Completion {int side; Action action; bool recovered=false; Kind kind=Kind::Applied; bool active=true;};
 struct Workspace {struct Model {int activePane=0;} model; hstring fileOperationNotice=L"existing warning";} window;
 struct Status { hstring value=L"marker"; hstring Text() const{return value;} void Text(hstring next){value=next;} } status;
 Workspace& ActiveWindowTab(){return window;}
 Status& StatusText(){return status;}
 void Refresh(hstring const& next,bool preserve){status.value=next;render(preserve);}
 void complete(Completion completed,bool continuation=false,bool restoring=false){
#include "watch-complete-address.inc"
 }
 void noChange(Completion completed,bool ownsLoadingNotice,
               bool continuation=false,bool acceptedSearchLocate=false){
#include "watch-no-change-notice.inc"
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
                       bool editorActive,bool preserve,bool keepNotice,
                       Input::Kind kind=Input::Kind::Applied,bool continuation=false,
                       bool restoring=false) {
  Input ui;
  ui.window.model.activePane=active;
  if(editorActive)ui.editor.focus=FocusState::Keyboard;
  ui.complete({side,action,false,kind},continuation,restoring);
  const bool ok=ui.breadcrumb==L"C:/test"&&ui.editor.writes==(preserve?0:1)&&
    ui.editor.value==(preserve?L"unfinished":L"display:C:/test")&&
    ((ui.status.value==L"marker")== (active!=side))&&
    ui.window.fileOperationNotice==(keepNotice?L"existing warning":L"");
  std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';
  failures+=!ok;
 };
 using Action=Input::Action;
 completion("left foreground draft and right open",0,1,Action::Open,true,true,true);
 completion("right foreground draft and left open",1,0,Action::Open,true,true,true);
 completion("background refresh while editing",0,1,Action::Refresh,true,true,true);
 // A draft currently focused at completion can have started after submit.
 completion("foreground open preserves newer draft",0,0,Action::Open,true,true,false);
 completion("foreground refresh preserves active draft",0,0,Action::Refresh,true,true,true);
 completion("background open without address edit",0,1,Action::Open,false,false,true);
 {
  Input ui;
  ui.status.value=L"폴더를 불러오는 중입니다.";
  ui.editor.focus=FocusState::Keyboard;
  ui.noChange({0,Action::Open,false,Input::Kind::NoChange},true);
  const bool ok=ui.status.value==L"existing warning"&&ui.editor.writes==0&&
   ui.editor.value==L"unfinished";
  std::cout<<(ok?"PASS ":"FAIL ")<<"foreground no-change keeps file notice and draft\n";
  failures+=!ok;
 }
 completion("foreground continuation keeps file notice and draft",0,0,
            Action::Open,true,true,true,Input::Kind::Applied,true);
 completion("foreground restore keeps file notice and draft",0,0,
            Action::Open,true,true,true,Input::Kind::Applied,false,true);
 return failures?1:0;
}
