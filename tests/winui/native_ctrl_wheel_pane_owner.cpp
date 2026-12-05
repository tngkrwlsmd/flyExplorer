#include <algorithm>
#include <array>
#include <iostream>
constexpr int VK_CONTROL=0,VK_SHIFT=1,VK_MENU=2;
std::array<int,3> keys{};
int GetKeyState(int index){return keys[index];}
struct Args {
 int delta{};
 mutable bool handled=false;
 auto GetCurrentPoint(int) const {return *this;}
 auto Properties() const {return *this;}
 int MouseWheelDelta() const {return delta;}
 void Handled(bool value) const {handled=value;}
};
struct Window{
 struct State{
  struct {bool split=true;int activePane=0;} model;
  struct List {int viewMode=1;};
  std::array<List,2> fileLists;
 } state;
 struct {bool modal=false;bool pendingConfirmationToken()const{return modal;}} mFileOperations;
 bool mClosing=false,rejectActivation=false;
 int activations=0,updates=0;
 int LeftFiles()const{return 0;}
 int RightFiles()const{return 1;}
 State& ActiveWindowTab(){return state;}
 void ActivatePane(int side){
  ++activations;
  if(!rejectActivation&&(state.model.split||side==0))state.model.activePane=side;
 }
 void UpdateView(int mode){++updates;state.fileLists[state.model.activePane].viewMode=mode;}
};
void wheel(Window& window,int side,Args const& args){
 struct Weak{Window* p;Window* get()const{return p;}} wheelWeak{&window};
#include "ctrl-wheel-pane-owner.inc"
}
int main(){
 int failures=0;
 auto check=[&](Window& w,int side,int delta,bool handled,int active,int updates,
                int resultingMode,const char* label){
  Args args{delta};wheel(w,side,args);
  bool pass=args.handled==handled&&w.state.model.activePane==active&&w.updates==updates&&
   w.state.fileLists[active].viewMode==resultingMode;
  std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failures+=!pass;
 };
 keys={0x8000,0,0};
 Window left;check(left,0,120,true,0,1,2,"current pane changes mode once");
 Window right;check(right,1,120,true,1,1,2,"visible opposite pane acquires ownership");
 Window hidden;hidden.state.model.split=false;
 check(hidden,1,120,false,0,0,1,"hidden pane event never changes active pane view");
 Window refused;refused.rejectActivation=true;
 check(refused,1,120,false,0,0,1,"rejected activation never changes other pane view");
 Window modal;modal.mFileOperations.modal=true;
 check(modal,1,120,false,0,0,1,"modal state still blocks mode change");
 Window closing;closing.mClosing=true;
 check(closing,0,120,false,0,0,1,"closing ignores the event");
 Window top;top.state.fileLists[0].viewMode=5;
 check(top,0,120,true,0,0,5,"top view step does not dispatch again");
 Window zero;check(zero,0,0,false,0,0,1,"zero delta does not dispatch");
 Window noCtrl;keys={0,0,0};
 check(noCtrl,0,120,false,0,0,1,"ordinary wheel remains available");
 Window mod;keys={0x8000,0x8000,0};
 check(mod,0,120,false,0,0,1,"Shift modifier remains excluded");
 return failures?1:0;
}
