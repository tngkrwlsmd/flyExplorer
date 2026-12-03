#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>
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
struct Window {
 bool mClosing=false;
 bool pathAvailable=true;
 int requests=0,errors=0;
 Panel panel;
 Panel& BookmarkButtonsPanel(){return panel;}
 bool OpenFolder(int){++requests;return pathAvailable;}
 Window& StatusText(){return *this;}
 void Text(wchar_t const*){++errors;}
};
struct Weak {Window* ptr;auto get()const{return ptr;}};
struct ButtonBinder {
 template<class F>void Click(F f){f({event},0);}
 Button event;
};
int main(){
 int errors=0;
 auto probe=[&](std::vector<Button> live,Button event,bool closing,bool available,
                int calls,int notices,char const* label){
  Window w;w.mClosing=closing;w.pathAvailable=available;w.panel.members=live;
  Weak weak{&w};
  int target=8;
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
 return errors?1:0;
}
