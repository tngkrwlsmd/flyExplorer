#include <algorithm>
#include <atomic>
#include <functional>
#include <string>
#include <vector>
#include <deque>
#include <cstdlib>
#include <memory>
#include <iostream>
using hstring=std::wstring;
namespace winrt { auto box_value(hstring x){return x;} }
struct NodeData { bool open=true, unrealized=true; };
struct Children { template<class T> void Append(T){} void Clear(){} };
struct TreeViewNode {
 std::shared_ptr<NodeData> d;
 TreeViewNode():d(std::make_shared<NodeData>()){}
 TreeViewNode(std::nullptr_t){}
 explicit operator bool()const{return bool(d);}
 bool operator==(TreeViewNode const&)const=default;
 bool IsExpanded()const{return d->open;}
 bool HasUnrealizedChildren()const{return d->unrealized;}
 void HasUnrealizedChildren(bool b)const{d->unrealized=b;}
 void Content(hstring)const{}
 ::Children Children()const{return {};}
};
struct TreeView {};
struct TreeViewCollapsedEventArgs {TreeViewNode n; auto Node()const{return n;}};
using TreeViewExpandingEventArgs=TreeViewCollapsedEventArgs;
std::deque<std::function<void()>> work,ui;
struct MockThread {explicit MockThread(std::function<void()> f){work.push_back(std::move(f));} void detach(){}};
struct Queue {bool TryEnqueue(std::function<void()> f){ui.push_back(std::move(f));return true;}};
std::vector<std::wstring> attempts;
std::wstring failing;
namespace fxfile::foldertree {
 struct RequestIdentity{int a,b,c; unsigned long generation;};
 bool normalizedDrivePath(std::wstring const& x){return !x.empty();}
 struct Result{bool complete,limited;std::vector<std::wstring> names;};
 Result enumerateFixedChildren(std::wstring const& path,std::atomic_bool const& c){
  attempts.push_back(path);return {!c.load()&&path!=failing,false,{}};
 }
 bool childPath(std::wstring const&,std::wstring const&,std::wstring&){return false;}
}
struct Status {std::wstring& value; void Text(wchar_t const* text){value=text;}};
struct NavigationSidebar {
 struct Owner{int side=0,tab=1,route=1;};
 bool valid=true;
 bool mClosing=false,mTreePending=false;
 unsigned long mTreeGeneration=1;
 std::shared_ptr<std::atomic_bool> mTreeBusy=std::make_shared<std::atomic_bool>(false),mTreeCancel;
 struct TreeEntry{TreeViewNode node;std::wstring path;};
 std::vector<TreeEntry> mTreeNodes;
 std::vector<TreeViewNode> mTreeWaiting;
 std::wstring mTreeLoadingPath, status;
 Owner mTreeCurrent(){return {};}
 bool IsCurrentTreeOwner()const{return valid;}
 Status FolderTreeStatus(){return {status};}
 Queue DispatcherQueue(){return {};}
 struct Weak{NavigationSidebar* p; auto get()const{return p;}};
 auto get_weak(){return Weak{this};}
 std::wstring TreePath(TreeViewNode const&)const;
 void BeginTreeLoad(TreeViewNode const&);
 void StartWaitingTreeLoad();
 void OnTreeExpanding(TreeView const&,TreeViewExpandingEventArgs const&);
 void OnTreeCollapsed(TreeView const&,TreeViewCollapsedEventArgs const&);
};
// @@METHODS@@
void drain(){
 for(int i=0;i<16;++i){
  auto& q=work.empty()?ui:work;
  if(q.empty())return;
  auto f=std::move(q.front());q.pop_front();f();
 }
 std::exit(2);
}
int main(){
 int fails=0;
 auto check=[&](bool ok,char const* t){std::cout<<(ok?"PASS ":"FAIL ")<<t<<'\n';fails+=!ok;};
 for(int mode=0;mode<6;++mode){
  attempts.clear();failing.clear();NavigationSidebar bar;
  TreeViewNode a,b,c;
  std::wstring ap=L"C:\\Root\\A",bp=L"C:\\Root\\B",cp=L"C:\\Root\\C";
  bar.mTreeNodes={{a,ap},{b,bp},{c,cp}};
  bar.OnTreeExpanding({}, {a});
  if(mode==1)failing=ap;
  if(mode!=4)bar.OnTreeExpanding({}, {b});
  if(mode==2){c.d->open=false;bar.OnTreeCollapsed({}, {c});}
  if(mode==3){b.d->open=false;bar.OnTreeCollapsed({}, {b});}
  if(mode==5)bar.OnTreeExpanding({}, {b});
  drain();
  if(mode==0)check(attempts==std::vector{ap,bp}&&!b.HasUnrealizedChildren(),"queued sibling");
  if(mode==1)check(attempts==std::vector{ap,bp}&&!b.HasUnrealizedChildren(),"failure then sibling");
  if(mode==2)check(attempts==std::vector{ap,bp}&&!a.HasUnrealizedChildren(),"unrelated collapse");
  if(mode==3)check(attempts==std::vector{ap}&&!a.HasUnrealizedChildren(),"collapsed waiter dropped");
  if(mode==4)check(attempts==std::vector{ap}&&!a.HasUnrealizedChildren(),"normal expansion");
  if(mode==5)check(attempts==std::vector{ap,bp},"duplicate waiter");
 }
 {
  attempts.clear();failing.clear();NavigationSidebar bar;
  TreeViewNode node;
  const std::wstring path=L"C:\\Root\\A";
  bar.mTreeNodes={{node,path}};
  bar.OnTreeExpanding({}, {node});
  const auto activeGeneration=bar.mTreeGeneration;
  bar.OnTreeCollapsed({}, {node}); // A queued collapse after the node reopened.
  const bool pending=bar.mTreePending&&bar.mTreeGeneration==activeGeneration&&
      !bar.mTreeCancel->load();
  drain();
  check(pending&&attempts==std::vector{path}&&!node.HasUnrealizedChildren(),
        "obsolete collapse does not cancel expanded node");
 }
 const std::wstring loading=L"하위 폴더를 확인하고 있습니다.";
 for(int mode=0;mode<5;++mode){
  attempts.clear();failing.clear();NavigationSidebar bar;
  TreeViewNode parent,node,sibling;
  const std::wstring pp=L"C:\\Root\\A",np=pp+L"\\Child",sp=L"C:\\Root\\B";
  bar.mTreeNodes={{parent,pp},{node,np},{sibling,sp}};
  bar.OnTreeExpanding({}, {node});
  if(mode==3)bar.OnTreeExpanding({}, {sibling});
  const bool initiallyLoading=bar.status==loading;
  if(mode==4){
   auto worker=std::move(work.front());work.pop_front();worker();
   node.d->open=false; // WinUI changed the visual state before dispatching Collapsed.
   drain();
   check(initiallyLoading&&bar.status.empty()&&!bar.mTreePending,
         "completion cannot leave a collapsed node loading");
   continue;
  }
  auto collapsed=mode==1?parent:mode==2?sibling:node;
  collapsed.d->open=false;
  bar.OnTreeCollapsed({}, {collapsed});
  const auto afterCollapse=bar.status;
  if(mode==3){
   auto worker=std::move(work.front());work.pop_front();worker();
   auto callback=std::move(ui.front());ui.pop_front();callback();
   const auto nextIsLoading=bar.status==loading&&bar.mTreeLoadingPath==sp;
   drain();
   check(initiallyLoading&&afterCollapse.empty()&&nextIsLoading&&
         bar.status!=loading&&attempts==std::vector{np,sp},
         "queued sibling publishes its own loading state");
  }else{
   drain();
   if(mode==0)check(initiallyLoading&&afterCollapse.empty()&&bar.status.empty(),
                    "active collapse clears loading");
   if(mode==1)check(initiallyLoading&&afterCollapse.empty()&&bar.status.empty(),
                    "ancestor collapse clears descendant loading");
   if(mode==2)check(initiallyLoading&&afterCollapse==loading&&bar.status!=loading,
                    "unrelated collapse preserves active loading");
  }
 }
 return fails?1:0;
}
