#include "pch.h"
#include "NavigationSidebar.xaml.h"
#include "../../src/base/shell_assoc_type_core.h"
#include <cstring>
#include <filesystem>
#include <thread>
#include <robuffer.h>
#include "folder_tree_worker.h"
#include <algorithm>
#include <winrt/Microsoft.UI.Xaml.Media.Imaging.h>
#include <winrt/Microsoft.UI.Xaml.Automation.h>
#if __has_include("NavigationSidebar.g.cpp")
#include "NavigationSidebar.g.cpp"
#endif
using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;
namespace winrt::FlyExplorer::implementation {
NavigationSidebar::NavigationSidebar(){
 InitializeComponent();
 LoadKnownFolderArtwork();
}
void NavigationSidebar::PrepareForClose() noexcept{
 if(mClosing)return;
 mClosing=true;
 if(mTreeCancel)mTreeCancel->store(true);
 ++mTreeGeneration;
 mTreePending=false;
 mTreeWaiting.clear();
 mTreeLoadingPath.clear();
 // Drop callbacks into MainWindow before XAML/window ownership is released.
 mHandler={};
 mQuickLinkSelection={};
 mTreeCurrent={};
 mTreeNavigate={};
}
void NavigationSidebar::SetNavigateCallback(std::function<void(int)> handler){
 if(mClosing)return;
 mHandler=std::move(handler);
}
void NavigationSidebar::SetQuickLinkSelectionCallback(std::function<int()> selected){
 if(!mClosing)mQuickLinkSelection=std::move(selected);
}
void NavigationSidebar::SyncQuickLinkSelection(){
 if(!mClosing&&mQuickLinkSelection)SetSelected(mQuickLinkSelection());
}
void NavigationSidebar::LoadKnownFolderArtwork(){
 wchar_t exe[32768]{};
 const auto count=::GetModuleFileNameW(nullptr,exe,32768);
 if(!count||count>=32768)return;
 auto helper=(std::filesystem::path(exe).parent_path()/
              L"FlyShellIsolationHelper.exe").native();
 auto queue=DispatcherQueue();
 auto weak=get_weak();
 std::thread([weak,queue,helper=std::move(helper)]() mutable {
  auto visuals=fxfile::filetype::queryKnownFolderVisuals(
      helper,{L"desktop",L"documents",L"downloads",
              L"pictures",L"music",L"videos"},2500,16);
  if(visuals.empty())return;
  queue.TryEnqueue([weak,visuals=std::move(visuals)]() mutable {
   if(auto self=weak.get();self&&!self->mClosing){
    for(auto const& [key,visual]:visuals)
     if(!visual.bgra.empty())
      self->ApplyKnownFolderArtwork(
          key,visual.bgra,visual.width,visual.height);
   }
  });
 }).detach();
}
void NavigationSidebar::ApplyKnownFolderArtwork(
 std::wstring const& key,std::vector<unsigned char> const& bgra,
 std::uint32_t width,std::uint32_t height){
 if(mClosing||width!=16||height!=16||bgra.size()!=16u*16u*4u)return;
 Image image{nullptr};
 FontIcon fallback{nullptr};
 if(key==L"desktop"){image=DesktopArtwork();fallback=DesktopFallbackIcon();}
 else if(key==L"documents"){image=DocumentsArtwork();fallback=DocumentsFallbackIcon();}
 else if(key==L"downloads"){image=DownloadsArtwork();fallback=DownloadsFallbackIcon();}
 else if(key==L"pictures"){image=PicturesArtwork();fallback=PicturesFallbackIcon();}
 else if(key==L"music"){image=MusicArtwork();fallback=MusicFallbackIcon();}
 else if(key==L"videos"){image=VideosArtwork();fallback=VideosFallbackIcon();}
 else return;
 try{
  Microsoft::UI::Xaml::Media::Imaging::WriteableBitmap pixels(16,16);
  auto backing=pixels.PixelBuffer();
  winrt::com_ptr<::Windows::Storage::Streams::IBufferByteAccess> access;
  if(FAILED(reinterpret_cast<::IUnknown*>(winrt::get_abi(backing))->
      QueryInterface(__uuidof(::Windows::Storage::Streams::IBufferByteAccess),
                     access.put_void())))return;
  BYTE* target=nullptr;
  if(FAILED(access->Buffer(&target))||!target)return;
  std::memcpy(target,bgra.data(),bgra.size());
  pixels.Invalidate();
  image.Source(pixels);
  image.Visibility(Visibility::Visible);
  fallback.Visibility(Visibility::Collapsed);
 }catch(...){}
}
void NavigationSidebar::SetSelected(int target){
 if(mClosing)return;
 Button buttons[]={HomeButton(),DocumentsButton(),DownloadsButton(),ThisPCButton(),
                   DesktopButton(),PicturesButton(),MusicButton(),VideosButton()};
 Microsoft::UI::Xaml::Media::Brush accent{nullptr};
 try{
  accent=Application::Current().Resources().Lookup(
      winrt::box_value(L"SystemControlHighlightAccentBrush")).try_as<
          Microsoft::UI::Xaml::Media::Brush>();
 }catch(...){ }
 for(int i=0;i<8;++i){
  buttons[i].BorderThickness(i==target?
      Thickness{2.0,0.0,0.0}:Thickness{0.0,0.0,0.0,0.0});
  if(i==target&&accent)buttons[i].BorderBrush(accent);
 }
}
void NavigationSidebar::OnHomeClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(0);
}
void NavigationSidebar::OnDocumentsClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(1);
}
void NavigationSidebar::OnDownloadsClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(2);
}
void NavigationSidebar::OnThisPCClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(3);
}
void NavigationSidebar::OnDesktopClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(4);
}
void NavigationSidebar::OnPicturesClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(5);
}
void NavigationSidebar::OnMusicClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(6);
}
void NavigationSidebar::OnVideosClicked(IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 if(mHandler)mHandler(7);
}
void NavigationSidebar::SetTreeCallbacks(
 std::function<TreeContext()> current,
 std::function<void(std::wstring const&)> navigate){
 if(mClosing)return;
 mTreeCurrent=std::move(current);
 mTreeNavigate=std::move(navigate);
}
bool NavigationSidebar::IsCurrentTreeOwner() const {
 if(mClosing||!mTreeVisible||!mTreeCurrent)return false;
 auto next=mTreeCurrent();
 return next.side==mTreeOwner.side && next.tab==mTreeOwner.tab &&
        next.route!=0 && next.route==mTreeOwner.route &&
        next.path==mTreeOwner.path;
}
std::wstring NavigationSidebar::TreePath(TreeViewNode const& node) const {
 for(auto const& item:mTreeNodes)if(item.node==node)return item.path;
 return {};
}
void NavigationSidebar::ResetTree(){
 if(mTreeCancel)mTreeCancel->store(true);
 ++mTreeGeneration;
 mTreePending=false;
 mTreeLoadingPath.clear();
 mTreeWaiting.clear();
 FolderTreeView().RootNodes().Clear();
 mTreeNodes.clear();
 mTreeOwner={};
 FolderTreeStatus().Text(L"");
}
void NavigationSidebar::SyncTreeContext(){
 if(mClosing)return;
 SyncQuickLinkSelection();
 if(!mTreeVisible||!mTreeCurrent)return;
 auto next=mTreeCurrent();
 if(next.side==mTreeOwner.side&&next.tab==mTreeOwner.tab&&
    next.route&&next.route==mTreeOwner.route&&
    next.path==mTreeOwner.path)return;
 ResetTree();
 mTreeOwner=next;
 if(next.side<0||next.side>1||!next.route||
    !fxfile::foldertree::normalizedDrivePath(next.path)){
  FolderTreeStatus().Text(L"로컬 폴더에서만 트리를 사용할 수 있습니다.");
  return;
 }
 TreeViewNode node;
 auto rootLabel=std::filesystem::path(next.path).filename().native();
 if(rootLabel.empty())rootLabel=next.path;
 node.Content(winrt::box_value(hstring(rootLabel)));
 node.HasUnrealizedChildren(true);
 mTreeNodes.push_back({node,next.path});
 FolderTreeView().RootNodes().Append(node);
 node.IsExpanded(true);
 BeginTreeLoad(node);
}
void NavigationSidebar::OnFolderTreeToggleClicked(
 IInspectable const&,RoutedEventArgs const&){
 if(mClosing)return;
 mTreeVisible=!mTreeVisible;
 FolderTreePanel().Visibility(mTreeVisible?Visibility::Visible:Visibility::Collapsed);
 FolderTreeToggle().Content(winrt::box_value(
  mTreeVisible?L"폴더 트리 접기":L"폴더 트리 펼치기"));
 Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
  FolderTreeToggle(),mTreeVisible?L"폴더 트리 숨기기":L"폴더 트리 표시");
 ResetTree();
 if(mTreeVisible)SyncTreeContext();
}
void NavigationSidebar::StartWaitingTreeLoad(){
 if(!IsCurrentTreeOwner()||mTreePending||mTreeBusy->load())return;
 while(!mTreeWaiting.empty()){
  auto node=mTreeWaiting.front();
  mTreeWaiting.erase(mTreeWaiting.begin());
  if(node.IsExpanded()&&node.HasUnrealizedChildren()&&BeginTreeLoad(node))
   return;
 }
}
bool NavigationSidebar::BeginTreeLoad(TreeViewNode const& node){
 if(mClosing||!IsCurrentTreeOwner()||!node||!node.HasUnrealizedChildren())return false;
 auto path=TreePath(node);
 if(!fxfile::foldertree::normalizedDrivePath(path))return false;
 if(mTreePending||mTreeBusy->load()){
  if(path!=mTreeLoadingPath&&
     std::find(mTreeWaiting.begin(),mTreeWaiting.end(),node)==mTreeWaiting.end())
   mTreeWaiting.push_back(node);
  return false;
 }
 mTreeLoadingPath=path;
 const auto next=mTreeCurrent();
 fxfile::foldertree::RequestIdentity request{
  next.side,next.tab,next.route,++mTreeGeneration};
 auto cancel=std::make_shared<std::atomic_bool>(false);
 mTreeCancel=cancel;
 mTreePending=true;
 mTreeBusy->store(true);
 FolderTreeStatus().Text(L"하위 폴더를 확인하고 있습니다.");
 auto queue=DispatcherQueue();
 auto weak=get_weak();
 auto busy=mTreeBusy;
 std::thread worker;
 try{
  worker=std::thread([path=std::move(path),request,cancel,busy,queue,weak]() mutable {
   auto result=fxfile::foldertree::enumerateFixedChildren(path,*cancel);
   busy->store(false);
   queue.TryEnqueue([path=std::move(path),request,cancel,weak,
                     result=std::move(result)]() mutable {
    if(auto self=weak.get();self&&!self->mClosing){
     if(request.generation!=self->mTreeGeneration ||
        cancel->load() || !self->IsCurrentTreeOwner()){
       self->StartWaitingTreeLoad();
       return;
     }
     self->mTreePending=false;
     self->mTreeLoadingPath.clear();
     TreeViewNode parent{nullptr};
     for(auto const& entry:self->mTreeNodes)
      if(entry.path==path){parent=entry.node;break;}
     if(!parent||!parent.IsExpanded()){
      self->FolderTreeStatus().Text(L"");
      self->StartWaitingTreeLoad();
      return;
     }
     if(!result.complete){
      self->FolderTreeStatus().Text(L"폴더를 안전하게 확인할 수 없습니다.");
      self->StartWaitingTreeLoad();
      return;
     }
     bool limited=result.limited;
     bool displayed=false;
     for(auto const& leaf:result.names){
      std::wstring child;
      if(!fxfile::foldertree::childPath(path,leaf,child)){
       limited=true;
       continue;
      }
      displayed=true;
      TreeViewNode next;
      next.Content(winrt::box_value(hstring(leaf)));
      next.HasUnrealizedChildren(true);
      self->mTreeNodes.push_back({next,std::move(child)});
      parent.Children().Append(next);
     }
     parent.HasUnrealizedChildren(false);
     self->FolderTreeStatus().Text(
      limited?(displayed?L"표시 제한에 도달했습니다. 일부 폴더만 표시합니다.":
                         L"표시 제한에 도달했습니다. 하위 폴더를 표시할 수 없습니다."):
      displayed?L"":L"하위 폴더가 없습니다.");
     self->StartWaitingTreeLoad();
    }
   });
  });
 }catch(...){
  // No worker owns this reservation. Keep the node retryable and let
  // the waiting loop consider the next sibling without recursion.
  mTreeCancel.reset();
  mTreeLoadingPath.clear();
  mTreePending=false;
  mTreeBusy->store(false);
  FolderTreeStatus().Text(L"폴더를 안전하게 확인할 수 없습니다.");
  return false;
 }
 worker.detach();
 return true;
}
void NavigationSidebar::OnTreeExpanding(
 TreeView const&,TreeViewExpandingEventArgs const& args){
 if(mClosing)return;
 if(!BeginTreeLoad(args.Node()))StartWaitingTreeLoad();
}
void NavigationSidebar::OnTreeCollapsed(
 TreeView const&,TreeViewCollapsedEventArgs const& args){
 if(mClosing)return;
 auto node=args.Node();
 // An older event can arrive after this node was expanded again.
 if(!node||node.IsExpanded())return;
 auto path=TreePath(node);
 if(path.empty())return;
 const auto prefix=path.back()==L'\\'?path:path+L'\\';
 auto isDescendant=[&prefix](std::wstring const& candidate){
  return candidate.size()>prefix.size()&&candidate.compare(0,prefix.size(),prefix)==0;
 };
 if(mTreePending&&(mTreeLoadingPath==path||isDescendant(mTreeLoadingPath))){
  if(mTreeCancel)mTreeCancel->store(true);
  ++mTreeGeneration;
  mTreePending=false;
  mTreeLoadingPath.clear();
  FolderTreeStatus().Text(L"");
 }
 mTreeWaiting.erase(std::remove_if(mTreeWaiting.begin(),mTreeWaiting.end(),
  [&](TreeViewNode const& waiting){
   return waiting==node||isDescendant(TreePath(waiting));
  }),mTreeWaiting.end());
 mTreeNodes.erase(std::remove_if(mTreeNodes.begin(),mTreeNodes.end(),
  [&isDescendant](TreeEntry const& entry){
   return isDescendant(entry.path);
  }),mTreeNodes.end());
 node.Children().Clear();
 node.HasUnrealizedChildren(true);
 StartWaitingTreeLoad();
}
void NavigationSidebar::OnTreeSelectionChanged(
 TreeView const& sender,TreeViewSelectionChangedEventArgs const& args){
 if(mClosing)return;
 // Diagnostic stages contain no folder names or paths and are available
 // only in the explicit owned GUI fixture, not in a normal user session.
 wchar_t diagnosticFlag[8]{};
 const bool diagnostic=
  mTreeOwner.path.find(L"\\logs\\phase6-winui\\shell-owned-")!=std::wstring::npos &&
  ::GetEnvironmentVariableW(L"FLY_F04_TREE_ONLY",diagnosticFlag,8)==3 &&
  !wcscmp(diagnosticFlag,L"YES");
 auto stage=[this,diagnostic](wchar_t const* message){
  if(diagnostic)FolderTreeStatus().Text(message);
 };
 stage(L"F04_EVENT_ENTERED");
 if(!IsCurrentTreeOwner()||!mTreeNavigate){
  stage(L"F04_OWNER_REJECTED");
  return;
 }
 auto node=sender.SelectedNode();
 if(!node){
  stage(L"F04_NODE_NULL");
  return;
 }
 // RootNodes supplies TreeViewNode items. A removal or an old event must
 // not activate a different node just because it is now selected.
 auto added=args.AddedItems();
 if(!added||added.Size()!=1||added.GetAt(0).try_as<TreeViewNode>()!=node)return;
 auto path=TreePath(node);
 if(!fxfile::foldertree::normalizedDrivePath(path)){
  stage(L"F04_PATH_REJECTED");
  return;
 }
 if(path==mTreeOwner.path){
  stage(L"F04_CURRENT_ROOT_SELECTED");
  return;
 }
 stage(L"F04_NAV_REQUESTED");
 // The existing active-pane Shell controller still performs navigation.
 mTreeNavigate(path);
}

}
