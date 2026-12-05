#include <optional>
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
struct Boxed {hstring value; explicit operator bool()const{return !value.empty();}};
template<class T>T unbox_value(Boxed const& v){return v.value;}
enum class Visibility{Visible,Collapsed};
enum class FocusState{Unfocused,Keyboard,Programmatic};
namespace Windows::System { enum class VirtualKey{Escape,Up,Down,Enter}; }
using Key=Windows::System::VirtualKey;
struct Button {
 int id=0;hstring path;int* focused=nullptr;
 explicit operator bool() const{return id!=0;}
 Boxed Tag()const{return {path};}
 void Focus(::FocusState)const{*focused=id;}
 auto FocusState()const{return *focused==id?::FocusState::Keyboard : ::FocusState::Unfocused;}
};
struct IInspectable{
 Button button{};
 IInspectable(std::nullptr_t){}
 IInspectable(Button b):button(b){}
 template<class T>T try_as() const{return button;}
};
struct RoutedEventArgs{RoutedEventArgs(std::nullptr_t){}};
namespace Input {
struct KeyRoutedEventArgs{
 Windows::System::VirtualKey key;mutable bool handled=false;bool repeat=false;
 auto Key()const{return key;}
 struct Status{bool WasKeyDown;};
 Status KeyStatus()const{return {repeat};}
 void Handled(bool v)const{handled=v;}
};}
struct Cell{
 ::Visibility value=Visibility::Visible;hstring text;double opacity=1;
 int* focused=nullptr;
 std::function<void()> onTextChanged;
 auto Visibility()const{return value;}
 void Visibility(::Visibility x){value=x;}
 double Opacity()const{return opacity;}
 void Opacity(double x){opacity=x;}
 void Text(hstring v){const bool changed=text!=v;text=std::move(v);if(changed&&onTextChanged)onTextChanged();}
 hstring Text()const{return text;}
 void SelectAll(){}
 bool allowFocus=true;
 bool Focus(::FocusState){if(!allowFocus)return false;*focused=-1;return true;}
 auto FocusState()const{return *focused==-1?::FocusState::Keyboard: ::FocusState::Unfocused;}
};
struct Rows {
 std::vector<Button> values;
 const Rows& Children()const{return *this;}
 bool IndexOf(Button const& b,std::uint32_t& i)const{
  for(i=0;i<values.size();++i)if(values[i].id==b.id)return true;
  return false;
 }
 struct Iterator {
  std::vector<Button>::const_iterator inner;
  IInspectable operator*()const{return *inner;}
  void operator++(){++inner;}
  bool operator!=(const Iterator& right)const{return inner!=right.inner;}
 };
 Iterator begin()const{return {values.begin()};}
 Iterator end()const{return {values.end()};}
 size_t Size()const{return values.size();}
 IInspectable GetAt(std::uint32_t i)const{return values.at(i);}
};
hstring ResolveFriendlyAddress(hstring path){return path;}
struct WindowSnapshot{hstring parsingName=L"committed";};
struct FolderModel{WindowSnapshot snapshot()const{return {};}};
struct Queue{std::vector<std::function<void()>> callbacks;void TryEnqueue(std::function<void()> f){callbacks.push_back(f);}};
struct MainWindow {
 bool mClosing=false;
 struct {bool pending=false;bool pendingConfirmationToken()const{return pending;}}
    mFileOperations;

 std::uint64_t mAddressFocusEpoch=0;
 int focused=0;Cell panel,display,box,status,home;Rows rows;Queue queue;
 bool acceptFolder=true;
 int folderAttempts=0;
 struct {int resets=0,side=-1;void reset(int value){++resets;side=value;}} mWorkspaceRestore;
 hstring lastOpened;
 struct Active {
  std::uint64_t identity=1;
  struct Model {
   int activePane=0;
   struct Pane {std::size_t active=0;std::array<std::uint64_t,1> routeIds{7};};
   std::array<Pane,2> panes;
  } model;
 } state;
 struct Owner {hstring draft=L"new draft";std::uint64_t windowIdentity=1,route=7;int side=0;}
    mAddressSuggestionOwner;
 Active& ActiveWindowTab(){return state;}
 bool AddressSuggestionsMatchEdit();
 MainWindow(){box.focused=&focused;display.value=Visibility::Collapsed;}
 struct Weak{MainWindow* ptr;MainWindow* get()const{return ptr;}};
 Weak get_weak(){return {this};}
 auto& AddressSuggestionPanel(){return panel;}
 auto& AddressSuggestionRows(){return rows;}
 auto& AddressDisplayButton(){return display;}
 auto& AddressBox(){return box;}
 auto& StatusText(){return status;}
 auto& DispatcherQueue(){return queue;}
 FolderModel Current(){return {};}
 hstring FriendlyAddress(hstring v){return v;}
 void UpdateBreadcrumb(hstring const&){}
 bool OpenFolder(std::wstring const& path);
 auto& HomeOverviewPanel(){return home;}
 std::uint64_t QueuePath(int,std::wstring const& s){
  ++folderAttempts;
  if(!acceptFolder){status.Text(L"rejected");return 0;}
  lastOpened=s;return 9;
 }
 void HideAddressSuggestions(){panel.value=Visibility::Collapsed;rows.values.clear();}
 bool cachedCandidate=true;
 int candidateRebuilds=0;
 std::optional<std::vector<std::wstring>> CollectAddressSuggestions(
     std::wstring const&,std::wstring const* exact){
  return cachedCandidate?std::vector<std::wstring>{*exact}:std::vector<std::wstring>{};
 }
 void UpdateAddressSuggestions(){++candidateRebuilds;}

 void OnAddressKeyDown(IInspectable const&,Input::KeyRoutedEventArgs const&);
 void OnAddressGotFocus(IInspectable const&,RoutedEventArgs const&);
 void OnAddressLostFocus(IInspectable const&,RoutedEventArgs const&);
 void OnAddressSuggestionClicked(IInspectable const&,RoutedEventArgs const&);
 void OnAddressDisplayClicked(IInspectable const&,RoutedEventArgs const&);
};
#include "functions.inc"
void dispatchKey(MainWindow& w,size_t candidateIndex,IInspectable const& sender,Input::KeyRoutedEventArgs const& args){
 auto weak=w.get_weak();
 (void)sender;
 #include "keys.inc"
}
void dispatchLoss(MainWindow& w,IInspectable const& sender,RoutedEventArgs const& args){
 [[maybe_unused]] auto weak=w.get_weak();
 (void)sender;(void)args;
 #include "candidate-loss.inc"
}
int main(){
 MainWindow w; Button stale{1,L"old",&w.focused},live{2,L"new",&w.focused},next{3,L"next",&w.focused};
 w.rows.values={live};w.box.text=L"new draft";
 w.OnAddressLostFocus(nullptr,nullptr);
 assert(w.queue.callbacks.size()==1);
 w.focused=-1;
 w.OnAddressGotFocus(nullptr,nullptr);
 w.queue.callbacks.front()();
 bool keepsDraft=w.box.text==L"new draft"&&w.panel.value==Visibility::Visible;
 w.panel.value=Visibility::Visible;w.rows.values={live,next};
 w.OnAddressSuggestionClicked(stale,nullptr);
 bool refusesOldClick=w.lastOpened.empty()&&w.rows.Size()==2;
 w.panel.value=Visibility::Visible;w.rows.values={live,next};
 Input::KeyRoutedEventArgs escape{Key::Escape};
 dispatchKey(w,0,stale,escape);
 bool refusesOldEscape=!escape.handled&&w.rows.Size()==2;
 Input::KeyRoutedEventArgs repeatedCandidateEscape{Key::Escape,false,true};
 dispatchKey(w,0,live,repeatedCandidateEscape);
 if(!repeatedCandidateEscape.handled||w.rows.Size()!=2){
   std::cerr<<"held Escape closed a current candidate menu\n";return 7;
 }
 if(!keepsDraft)std::cerr<<"old focus callback erased new draft\n";
 if(!refusesOldClick)std::cerr<<"removed candidate opened old path\n";
 if(!refusesOldEscape)std::cerr<<"removed candidate hid current rows\n";
 if(!keepsDraft||!refusesOldClick||!refusesOldEscape)return 1;
 // The button still exists but its draft or WindowTab is no longer current.
 w.box.text=L"another draft";
 w.OnAddressSuggestionClicked(live,nullptr);
 if(!w.lastOpened.empty()||w.rows.Size()!=2) {
   std::cerr<<"retained candidate replaced changed draft\n";return 2;
 }
 w.box.text=L"new draft";
 ++w.state.identity;
 Input::KeyRoutedEventArgs wrongOwner{Key::Down};
 dispatchKey(w,0,live,wrongOwner);
 w.OnAddressSuggestionClicked(live,nullptr);
 if(wrongOwner.handled||!w.lastOpened.empty()||w.rows.Size()!=2){
   std::cerr<<"retained candidate changed a different window tab\n";return 3;
 }
 --w.state.identity;
 Input::KeyRoutedEventArgs down{Key::Down};
 dispatchKey(w,0,live,down);assert(down.handled&&w.focused==3);
 w.OnAddressSuggestionClicked(live,nullptr);
 assert(w.lastOpened==L"new");
 int failures=0;
 auto check=[&](bool ok,char const* context){
  if(!ok){std::cerr<<context<<'\n';++failures;}
 };
 {
  MainWindow z;z.box.text=L"new draft";
  z.OnAddressLostFocus(nullptr,nullptr);assert(z.queue.callbacks.size()==1);
  z.focused=-1; // Physical focus returns before its GotFocus event.
  z.queue.callbacks.front()();
  check(z.panel.value==Visibility::Visible&&z.box.text==L"new draft",
        "deferred loss hid a live editor");
 }
 {
  MainWindow z;z.box.text=L"new draft";z.focused=-1;
  z.OnAddressLostFocus(nullptr,nullptr);
  check(z.queue.callbacks.empty(),"stale loss queued work for a live editor");
 }
 {
  MainWindow z;z.display.value=Visibility::Visible;z.box.opacity=0;
  z.OnAddressGotFocus(nullptr,nullptr);
  check(z.display.value==Visibility::Visible&&z.box.opacity==0,
        "stale gain reopened the editor");
 }
 {
  MainWindow z;z.box.text=L"new draft";
  z.OnAddressLostFocus(nullptr,nullptr);
  ++z.state.identity;z.queue.callbacks.front()();
  check(z.panel.value==Visibility::Visible&&z.box.text==L"new draft",
        "previous window tab callback cleared the editor");
 }
 {
  MainWindow z;z.box.text=L"new draft";
  z.OnAddressLostFocus(nullptr,nullptr);
  z.OnAddressDisplayClicked(nullptr,nullptr);
  z.panel.value=Visibility::Visible;z.box.text=L"new draft";z.focused=0;
  z.queue.callbacks.front()();
  check(z.panel.value==Visibility::Visible&&z.box.text==L"new draft",
        "previous callback cleared a later editing session");
 }
 {
  MainWindow z;z.box.text=L"new draft";
  z.OnAddressLostFocus(nullptr,nullptr);z.queue.callbacks.front()();
  check(z.panel.value==Visibility::Collapsed&&z.box.text==L"committed",
        "genuine focus loss did not restore committed address");
 }
 for(int staleReason=0;staleReason<4;++staleReason){
  MainWindow z;z.box.text=L"new draft";z.focused=-1;
  z.rows.values={{2,L"new",&z.focused}};
  if(staleReason==0)z.box.text=L"newer draft";
  if(staleReason==1)++z.state.identity;
  if(staleReason==2)++z.state.model.panes[0].routeIds[0];
  if(staleReason==3)z.state.model.activePane=1;
  Input::KeyRoutedEventArgs key{Key::Down};
  z.OnAddressKeyDown(nullptr,key);
  check(!key.handled&&z.focused==-1,
        "Down focused an outline owned by an earlier edit or tab");
 }
 {
  MainWindow z;z.box.text=L"new draft";z.focused=-1;
  z.rows.values={{2,L"new",&z.focused}};
  Input::KeyRoutedEventArgs key{Key::Down};
  z.OnAddressKeyDown(nullptr,key);
  check(key.handled&&z.focused==2,
        "Down did not focus the current edit's first candidate");
 }
 {
  MainWindow z;z.box.text=L"typed path";z.focused=-1;
  Input::KeyRoutedEventArgs key{Key::Enter};
  z.OnAddressKeyDown(nullptr,key);
  check(key.handled&&z.lastOpened==L"typed path",
        "Enter with no matching candidates did not submit the typed path");
 }
 {
  MainWindow z;z.box.text=L"new draft";z.focused=2;z.acceptFolder=false;
  z.rows.values={{2,L"new",&z.focused}};
  z.OnAddressSuggestionClicked(z.rows.GetAt(0),nullptr);
  check(z.box.text==L"new draft"&&z.box.opacity==1&&z.focused==-1&&
        z.panel.value==Visibility::Visible&&z.rows.Size()==1&&z.lastOpened.empty(),
        "immediately rejected suggestion discarded the draft or candidates");
  if(z.rows.Size()==1){
   z.acceptFolder=true;
   z.OnAddressSuggestionClicked(z.rows.GetAt(0),nullptr);
   check(z.lastOpened==L"new"&&z.panel.value==Visibility::Collapsed&&z.box.text==L"committed",
         "a valid retry after a rejected suggestion did not submit");
  }
 }
 {
  MainWindow z;z.box.text=L"typed path";z.focused=-1;z.acceptFolder=false;
  Input::KeyRoutedEventArgs key{Key::Enter};
  z.OnAddressKeyDown(nullptr,key);
  check(key.handled&&z.box.text==L"typed path"&&z.box.opacity==1&&z.focused==-1&&
        z.lastOpened.empty()&&z.folderAttempts==1,
        "immediately rejected Enter discarded the typed path");
  z.acceptFolder=true;
  Input::KeyRoutedEventArgs retry{Key::Enter};
  z.OnAddressKeyDown(nullptr,retry);
  check(retry.handled&&z.lastOpened==L"typed path"&&z.box.text==L"committed"&&
        z.panel.value==Visibility::Collapsed,"a valid retry did not submit the same typed path");
 }
 {
  MainWindow z;z.box.text=L"";z.focused=-1;
  Input::KeyRoutedEventArgs key{Key::Enter};
  z.OnAddressKeyDown(nullptr,key);
  check(key.handled&&z.box.text.empty()&&z.box.opacity==1&&z.folderAttempts==0,
        "empty Enter discarded the address editor or queued a request");
  z.box.text=L" \t\r\n  ";
  Input::KeyRoutedEventArgs blank{Key::Enter};
  z.OnAddressKeyDown(nullptr,blank);
  check(blank.handled&&z.box.text==L" \t\r\n  "&&z.box.opacity==1&&z.folderAttempts==0,
        "whitespace address queued navigation or cleared its draft");
  z.box.text=L"  valid interior space  ";
  Input::KeyRoutedEventArgs valid{Key::Enter};
  z.OnAddressKeyDown(nullptr,valid);
  check(valid.handled&&z.folderAttempts==1&&z.lastOpened==L"  valid interior space  ",
        "blank rejection trimmed subsequent nonblank input");

 }
 {
  MainWindow z;z.box.text=L"new draft";z.focused=-1;
  z.rows.values={{2,L"first",&z.focused},{3,L"next",&z.focused}};
  Input::KeyRoutedEventArgs key{Key::Down};
  z.OnAddressKeyDown(nullptr,key);
  z.OnAddressLostFocus(nullptr,nullptr);
  auto editorLoss=z.queue.callbacks.front();
  z.queue.callbacks.clear();
  editorLoss();
  check(z.panel.value==Visibility::Visible&&z.box.text==L"new draft",
        "editor to live candidate incorrectly closed current edit");
  z.focused=3;
  dispatchLoss(z,z.rows.GetAt(0),nullptr);
  auto flush=[&]{auto pending=std::move(z.queue.callbacks);z.queue.callbacks.clear();
                 for(auto& task:pending)task();};
  flush();
  check(z.panel.value==Visibility::Visible&&z.box.text==L"new draft",
        "moving within candidates incorrectly closed current edit");
  z.focused=0;
  dispatchLoss(z,Button{7,L"obsolete",&z.focused},nullptr);
  check(z.queue.callbacks.empty(),"removed control queued a focus reconciliation");
  dispatchLoss(z,z.rows.GetAt(1),nullptr);
  flush();
  check(z.panel.value==Visibility::Collapsed&&z.box.text==L"committed"&&z.box.opacity==0,
        "leaving the last candidate for an outside control left the old edit visible");
 }
 for(int mode=0;mode<3;++mode){
  MainWindow z;z.focused=-1;z.box.text=L"new draft";
  z.rows.values={{2,L"new",&z.focused}};
  z.panel.value=mode==2?Visibility::Collapsed:Visibility::Visible;
  z.box.onTextChanged=[&]{
    // WinUI can raise TextChanged synchronously; the product renderer
    // may supply valid children for the committed address if still editing.
    if(z.box.opacity>=0.5&&z.box.FocusState()!=FocusState::Unfocused)
     z.panel.value=Visibility::Visible;
  };
  if(mode==1)z.OnAddressSuggestionClicked(z.rows.values.front(),nullptr);
  else{
   Input::KeyRoutedEventArgs event{mode==2?Key::Escape:Key::Enter};
   z.OnAddressKeyDown(nullptr,event);
  }
  check(z.box.text==L"committed"&&z.box.opacity==0&&
        z.panel.value==Visibility::Collapsed,
        "programmatic committed address repopulated closed editor suggestions");
 }
 {
  MainWindow z;
  z.home.value=Visibility::Visible;
  z.state.model.activePane=1;
  z.acceptFolder=false;
  check(!z.OpenFolder(L"folder")&&z.folderAttempts==1&&
        z.home.value==Visibility::Visible&&z.mWorkspaceRestore.resets==0,
        "rejected folder collapsed Home or reset its retained restore queue");
  z.acceptFolder=true;
  check(z.OpenFolder(L"folder")&&z.home.value==Visibility::Collapsed&&
        z.mWorkspaceRestore.resets==1&&z.mWorkspaceRestore.side==1,
        "accepted folder did not close Home or did not reset its own pane");
 }
 {
  MainWindow z;
  z.home.value=Visibility::Visible;
  z.mClosing=true;
  check(!z.OpenFolder(L"folder")&&z.folderAttempts==0&&
        z.home.value==Visibility::Visible&&z.mWorkspaceRestore.resets==0,
        "closing window still submitted navigation");
 }
 {
  MainWindow z;z.box.text=L"draft";
  Input::KeyRoutedEventArgs escape{Key::Escape},cancel{Key::Escape},late{Key::Enter};
  z.OnAddressKeyDown(nullptr,escape);
  check(escape.handled&&z.box.opacity>=0.5&&z.display.value==Visibility::Collapsed,
        "first Escape closes suggestions only");
  Input::KeyRoutedEventArgs repeatedEscape{Key::Escape,false,true};
  z.OnAddressKeyDown(nullptr,repeatedEscape);
  check(repeatedEscape.handled&&z.box.opacity>=0.5&&
        z.display.value==Visibility::Collapsed&&z.box.text==L"draft",
        "held Escape dismissed the draft after dismissing suggestions");
  z.OnAddressKeyDown(nullptr,cancel);
  z.OnAddressKeyDown(nullptr,late);
  check(cancel.handled&&z.box.opacity==0&&z.folderAttempts==0,
        "late Enter after closing the editor unexpectedly navigated");
  z.OnAddressDisplayClicked(nullptr,nullptr);
  z.box.text=L"later edit";
  Input::KeyRoutedEventArgs fresh{Key::Enter},duplicate{Key::Enter};
  z.OnAddressKeyDown(nullptr,fresh);
  check(fresh.handled&&z.folderAttempts==1&&z.lastOpened==L"later edit",
        "an explicitly reopened editor did not accept normal Enter");
  z.OnAddressKeyDown(nullptr,duplicate);
  check(z.folderAttempts==1,"late second Enter submitted again");
 }
 {
  MainWindow z;z.display.value=Visibility::Visible;
  z.box.text=L"stale address";
  Input::KeyRoutedEventArgs late{Key::Enter};
  z.OnAddressKeyDown(nullptr,late);
  check(z.folderAttempts==0,"display-only address accepted Enter");
 }
 {
  MainWindow z;z.box.text=L"new draft";z.rows.values={{2,L"gone",&z.focused}};
  z.cachedCandidate=false;
  z.OnAddressSuggestionClicked(z.rows.GetAt(0),nullptr);
  check(z.folderAttempts==0&&z.candidateRebuilds==1&&z.box.text==L"new draft",
        "removed cached candidate submitted or discarded the draft");
 }
 {
  MainWindow z;z.display.value=Visibility::Visible;z.box.opacity=0;
  z.box.allowFocus=false;
  z.box.text=L"stale";
  z.OnAddressDisplayClicked(nullptr,nullptr);
  check(z.display.value==Visibility::Visible&&z.box.opacity==0&&z.box.text==L"committed",
        "refused address focus left a dead editor visible");
  z.box.allowFocus=true;
  z.OnAddressDisplayClicked(nullptr,nullptr);
  check(z.display.value==Visibility::Collapsed&&z.box.opacity==1&&z.focused==-1,
        "normal explicit editing did not recover after focus refusal");
 }
 {
  MainWindow z;z.display.value=Visibility::Visible;z.box.opacity=0;
  z.mFileOperations.pending=true;
  z.OnAddressDisplayClicked(nullptr,nullptr);
  check(z.display.value==Visibility::Visible&&z.box.opacity==0&&z.focused==0,
        "explicit address input overrode a pending confirmation");
 }
 if(failures)return 4;
 std::cout<<"F06_OLD_FOCUS_AND_REMOVED_CANDIDATE_EVENTS_REJECTED=PASS\n";
}
