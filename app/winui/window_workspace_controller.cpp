#include "window_workspace_controller.h"
#include <algorithm>
#include <utility>

namespace fxfile::previewtabs {
namespace {
bool validViewMode(WindowTabState::ViewMode mode) noexcept
{
    return mode>=WindowTabState::ViewMode::Details&&
           mode<=WindowTabState::ViewMode::Content;
}
}


WindowWorkspaceController::WindowWorkspaceController()
{
    states_.emplace_back(0);
}

WindowTabState& WindowWorkspaceController::active()
{
    return states_.at(active_);
}

WindowTabState const& WindowWorkspaceController::active() const
{
    return states_.at(active_);
}

WindowTabState& WindowWorkspaceController::state(std::size_t index)
{
    return states_.at(index);
}

WindowTabState const& WindowWorkspaceController::state(std::size_t index) const
{
    return states_.at(index);
}

std::vector<WindowTabState> const& WindowWorkspaceController::states() const noexcept
{
    return states_;
}

std::size_t WindowWorkspaceController::count() const noexcept
{
    return states_.size();
}

std::size_t WindowWorkspaceController::activeIndex() const noexcept
{
    return active_;
}

bool WindowWorkspaceController::isActive(std::size_t index) const noexcept
{
    return index<states_.size()&&index==active_;
}

bool WindowWorkspaceController::canCreate() const noexcept
{
    return states_.size()<kMaxWindowTabs&&nextIdentity_<=kMaxWindowTabIdentity;
}

bool WindowWorkspaceController::create()
{
    if(!canCreate())return false;
    states_.emplace_back(nextIdentity_++);
    active_=states_.size()-1;
    return true;
}

bool WindowWorkspaceController::activate(std::size_t index) noexcept
{
    if(index>=states_.size())return false;
    active_=index;
    return true;
}

bool WindowWorkspaceController::close(std::size_t index)
{
    if(states_.size()<=1||index>=states_.size())return false;
    const bool closingActive=index==active_;
    states_.erase(states_.begin()+static_cast<std::ptrdiff_t>(index));
    if(index<active_)--active_;
    else if(closingActive&&active_>=states_.size())active_=states_.size()-1;
    return true;
}

fxfile::explorerui::Change WindowWorkspaceController::dispatch(
    fxfile::explorerui::Command command,int side,std::size_t tab)
{
    auto& state=active();
    if(command!=fxfile::explorerui::Command::SelectTab&&
       command!=fxfile::explorerui::Command::AddTab&&
       command!=fxfile::explorerui::Command::CloseTab&&
       command!=fxfile::explorerui::Command::CloseTabAt)
        return state.model.dispatch(command,side,tab);
    if(side<0||side>1)return {};
    auto& pane=state.model.panes[side];
    auto& modes=state.tabSortModes[side];
    auto& views=state.tabViewModes[side];
    if(modes.size()!=pane.tabs.size()||views.size()!=pane.tabs.size()||
       pane.active>=modes.size()||!validViewMode(state.fileLists[side].viewMode))
        return {};
    const auto previous=pane.active;
    const bool targetedClose=
        command==fxfile::explorerui::Command::CloseTabAt;
    const auto closing=targetedClose?tab:previous;
    if(targetedClose&&closing>=modes.size())return {};
    const int current=state.fileLists[side].sortMode;
    const auto currentView=state.fileLists[side].viewMode;
    // Ensure projection growth cannot fail after the model accepts AddTab.
    if(command==fxfile::explorerui::Command::AddTab&&
       pane.tabs.size()<fxfile::explorerui::kMaxTabsPerPane){
        try{
            modes.reserve(modes.size()+1);
            views.reserve(views.size()+1);
        }catch(...){return {};}
    }
    const auto result=state.model.dispatch(command,side,tab);
    if(!result.accepted)return result;
    modes[previous]=current;
    views[previous]=currentView;
    if(command==fxfile::explorerui::Command::AddTab){
        modes.push_back(0);
        views.push_back(currentView); // same initial view as the source pane
    }else if(command==fxfile::explorerui::Command::CloseTab||targetedClose){
        modes.erase(modes.begin()+static_cast<std::ptrdiff_t>(closing));
        views.erase(views.begin()+static_cast<std::ptrdiff_t>(closing));
        state.fileLists[side].onTabClosed(closing,result.releasedRoute,side);
    }
    state.fileLists[side].sortMode=modes[pane.active];
    state.fileLists[side].viewMode=views[pane.active];
    return result;
}

bool WindowWorkspaceController::resetActive(
    bool split,std::array<std::size_t,2> counts,
    std::array<std::size_t,2> selected)
{
    auto& state=active();
    if(!state.model.reset(split,counts,selected))return false;
    for(int side=0;side<2;++side){
        state.tabSortModes[side].assign(counts[side],0);
        state.tabViewModes[side].assign(counts[side],state.fileLists[side].viewMode);
        state.fileLists[side].sortMode=0;
    }
    return true;
}

std::uint64_t WindowWorkspaceController::reserveRestoreIdentities() noexcept
{
    // A restore worker must never reproduce IDs that callbacks from an
    // earlier workspace still hold. Reserve a full session block before
    // posting the worker and never recycle its unused IDs.
    if(nextIdentity_>kMaxWindowTabIdentity-(kMaxWindowTabs-1))return 0;
    const auto first=nextIdentity_;
    nextIdentity_+=kMaxWindowTabs;
    return first;
}

bool WindowWorkspaceController::replace(
    std::vector<WindowTabState>&& states,std::size_t activeIndex)
{
    if(states.empty()||states.size()>kMaxWindowTabs||activeIndex>=states.size())
        return false;
    std::uint64_t maxIdentity=0;
    for(std::size_t i=0;i<states.size();++i){
        if(states[i].identity>kMaxWindowTabIdentity||
           !states[i].model.invariant())return false;
        for(int side=0;side<2;++side){
            auto const& pane=states[i].model.panes[side];
            auto const& modes=states[i].tabSortModes[side];
            auto const& views=states[i].tabViewModes[side];
            if(views.size()!=pane.tabs.size()||pane.active>=views.size()||
               views[pane.active]!=states[i].fileLists[side].viewMode||
               !std::all_of(views.begin(),views.end(),validViewMode))return false;
            if(modes.size()!=pane.tabs.size()||pane.active>=modes.size()||
               modes[pane.active]!=states[i].fileLists[side].sortMode)
                return false;
            if(std::any_of(modes.begin(),modes.end(),
                           [](int mode){return mode<0||mode>7;}))return false;
        }
        maxIdentity=(std::max)(maxIdentity,states[i].identity);
        for(std::size_t j=i+1;j<states.size();++j)
            if(states[i].identity==states[j].identity)return false;
    }
    states_=std::move(states);
    active_=activeIndex;
    nextIdentity_=(std::max)(nextIdentity_,maxIdentity+1);
    return true;
}

} // namespace fxfile::previewtabs
