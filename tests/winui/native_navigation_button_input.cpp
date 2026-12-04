// Run the actual toolbar click handlers without a real Shell or desktop.
#include <array>
#include <iostream>
#include <string>

namespace fxfile::shellnav {
enum class HistoryAction { Back,Forward,Up };
enum class NavigationAction { Back,Forward,Up };
}
using IInspectable=int;
using RoutedEventArgs=int;
using Action=fxfile::shellnav::NavigationAction;
using History=fxfile::shellnav::HistoryAction;
struct MainWindow {
    bool mClosing{};
    struct Operations {
        bool confirmation{};
        bool pendingConfirmationToken() const { return confirmation; }
    } mFileOperations;
    struct Model {
        struct Pane { unsigned active=0; std::array<int,1> pending{}; };
        int activePane=1;
        std::array<Pane,2> panes{};
    };
    struct Tab { Model model; } tab;
    struct Navigation {
        bool back=true,forward=true;
        bool canBack() const{return back;}
        bool canForward() const{return forward;}
        History target(History action) const{return action;}
    } navigation;
    struct Status {
        std::wstring value=L"확인 대기";
        void Text(wchar_t const* text){value=text;}
    } status;
    int submitted{},side=-1;
    Action action=Action::Up;
    Tab& ActiveWindowTab(){return tab;}
    Navigation& Current(){return navigation;}
    Status& StatusText(){return status;}
    void QueuePidl(int side_,History,Action action_){
        ++submitted;side=side_;action=action_;
    }
    void OnBackClicked(IInspectable const&,RoutedEventArgs const&);
    void OnForwardClicked(IInspectable const&,RoutedEventArgs const&);
    void OnUpClicked(IInspectable const&,RoutedEventArgs const&);
};
#include "navigation-button-input.inc"

int main(){
 int failed=0;
 using Handler=void (MainWindow::*)(IInspectable const&,RoutedEventArgs const&);
 const std::array<Handler,3> handlers={&MainWindow::OnBackClicked,
     &MainWindow::OnForwardClicked,&MainWindow::OnUpClicked};
 const std::array<Action,3> actions={Action::Back,Action::Forward,Action::Up};
 for(unsigned button=0;button<handlers.size();++button){
  for(int mode=0;mode<5;++mode){
   MainWindow w;
   w.mClosing=mode==1;
   w.mFileOperations.confirmation=mode==2||mode==4;
   if(mode==3||mode==4)w.tab.model.panes[1].pending[0]=71;
   (w.*handlers[button])(0,0);
   bool ok=mode==0?w.submitted==1&&w.side==1&&w.action==actions[button]:
       w.submitted==0&&(mode==3?w.status.value!=L"확인 대기":w.status.value==L"확인 대기");
   std::cout<<(ok?"PASS ":"FAIL ")<<button<<':'<<mode<<'\n';failed+=!ok;
  }
 }
 return failed?1:0;
}
