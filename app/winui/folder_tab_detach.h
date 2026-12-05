#pragma once
#include "window_workspace_controller.h"
#include <optional>
#include <algorithm>
#include <utility>

namespace fxfile::previewtabs {
// First B23 slice: a committed filesystem folder tab, not a live worker,
// selection, preview, or window-wide settings. The destination reopens it.
struct FolderTabDetach final {
    std::uint64_t window=0,route=0,epoch=0,splitGeneration=0;
    int side=0,sort=0;
    fxfile::previewlist::FileViewMode view=fxfile::previewlist::FileViewMode::Details;
    std::wstring path,parsingName;
    fxfile::shellnav::HistoryLocations history;

    static std::optional<FolderTabDetach> capture(
        WindowWorkspaceController const& workspace,std::uint64_t epoch,
        std::uint64_t splitGeneration) {
        auto const& state=workspace.active();
        if(!state.model.invariant())return {};
        const auto side=state.model.activePane;
        if(side<0||side>1||(side==1&&!state.model.split))return {};
        auto const& pane=state.model.panes[side];
        const auto tab=pane.active;
        // Retain the existing last-folder-tab / last-window policy.
        if(pane.tabs.size()<=1||tab>=pane.tabs.size()||
           tab>=pane.pending.size()||pane.pending[tab]||
           tab>=pane.routeIds.size()||!pane.routeIds[tab]||
           tab>=pane.filesystemPaths.size())return {};
        auto const& session=pane.tabs[tab];
        auto const& snapshot=session.snapshot();
        auto const& path=pane.filesystemPaths[tab];
        if(path.empty()||!snapshot.folder.valid()||snapshot.parsingName.empty())
            return {}; // virtual and uncommitted locations are not movable
        const auto& files=state.fileLists[side];
        if(files.sortMode<0||files.sortMode>7)return {};
        FolderTabDetach result{state.identity,pane.routeIds[tab],epoch,
            splitGeneration,side,files.sortMode,files.viewMode,
            path,snapshot.parsingName,{}};
        if(!session.historyLocations(result.history))return {};
        return result;
    }

    bool stillOwns(WindowWorkspaceController const& workspace,
                   std::uint64_t liveEpoch,std::uint64_t liveSplit) const {
        const auto live=capture(workspace,liveEpoch,liveSplit);
        if(!live||live->window!=window||live->route!=route||live->side!=side||
           live->epoch!=epoch||live->splitGeneration!=splitGeneration||
           live->path!=path||live->parsingName!=parsingName||
           live->sort!=sort||live->view!=view)return false;
        auto same=[](auto const& a,auto const& b){
            return a.size()==b.size()&&std::equal(a.begin(),a.end(),b.begin(),
                [](auto const& x,auto const& y){
                    return x.valid()&&y.valid()&&::ILIsEqual(x.get(),y.get());
                });
        };
        return same(history.back,live->history.back)&&
               same(history.forward,live->history.forward);
    }

    // Called only for the exact destination Open completion. Revalidate its
    // committed folder before importing value-owned navigation history.
    bool acceptTarget(WindowWorkspaceController& target) {
        if(target.count()!=1||!target.active().model.invariant())return false;
        auto& state=target.active();
        auto& pane=state.model.panes[0];
        if(state.model.split||state.model.activePane!=0||pane.tabs.size()!=1||pane.active!=0||
           pane.pending[0]||pane.filesystemPaths[0]!=path||
           !pane.tabs[0].snapshot().folder.valid()||
           pane.tabs[0].snapshot().parsingName!=parsingName)return false;
        if(!pane.tabs[0].adoptHistoryLocations(std::move(history)))return false;
        state.fileLists[0].viewMode=view;
        return true;
    }
};
} // namespace fxfile::previewtabs
