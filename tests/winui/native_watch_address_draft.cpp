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
 return failures?1:0;
}
