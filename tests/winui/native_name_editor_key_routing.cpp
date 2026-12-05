#include <functional>
#include <iostream>
namespace winrt::Windows::System {enum class VirtualKey { Escape, Enter, Other };}
namespace Microsoft::UI::Xaml::Input {
struct KeyRoutedEventArgs {
 winrt::Windows::System::VirtualKey key;mutable bool handled{};
 auto Key()const{return key;}
 bool Handled()const{return handled;}
 void Handled(bool v)const{handled=v;}
};
}
struct IInspectable{};
using Key=winrt::Windows::System::VirtualKey; using Event=Microsoft::UI::Xaml::Input::KeyRoutedEventArgs;
struct FileToolbar{
 int pendingNameAction_=-1,ends=0,actionCount=0;
 std::function<void(int)> action_=[this](int){++actionCount;};
 void EndNameEdit(){++ends;pendingNameAction_=-1;}
 void OnNameKeyDown(IInspectable const&,Event const&);
};
#include "name-editor-key-routing.inc"
int main(){
 int failed=0;
 auto run=[&](int pending,Key key,bool already,int ends,int commands,bool handled,const char* label){
  FileToolbar bar;bar.pendingNameAction_=pending;Event e{key,already};
  bar.OnNameKeyDown({},e);
  const bool pass=bar.ends==ends&&bar.actionCount==commands&&e.Handled()==handled;
  std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failed+=!pass;
 };
 run(-1,Key::Escape,false,0,0,false,"non-edit Escape is not consumed");
 run(1,Key::Escape,true,0,0,true,"handled Escape is not processed again");
 run(1,Key::Escape,false,1,0,true,"active unhandled Escape ends once");
 run(1,Key::Enter,true,0,0,true,"handled Enter cannot replay a command");
 run(1,Key::Enter,false,0,1,true,"active Enter dispatches once");
 run(-1,Key::Enter,false,0,0,false,"no active action ignores Enter");
 return failed?1:0;
}
