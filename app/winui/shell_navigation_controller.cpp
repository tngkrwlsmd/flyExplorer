#include "pch.h"
#include "shell_navigation_controller.h"
#include "../../src/base/shell_isolation_wire.h"
#include <algorithm>
#include <utility>

namespace fxfile::previewnav {
namespace {
fxfile::shellnav::HistoryAction historyAction(
    fxfile::shellnav::NavigationAction action) noexcept
{
    using Action=fxfile::shellnav::NavigationAction;
    using History=fxfile::shellnav::HistoryAction;
    if(action==Action::Back)return History::Back;
    if(action==Action::Forward)return History::Forward;
    if(action==Action::Up)return History::Up;
    if(action==Action::Refresh)return History::Refresh;
    return History::Open;
}
}

ShellNavigationController::ShellNavigationController(
    fxfile::shellnav::IsolatedCallback result,
    fxfile::directorychange::Callback change)
{
    supervisor_=std::make_unique<fxfile::shellnav::IsolatedShellSupervisor>(
        std::move(result));
    watcher_=std::make_unique<fxfile::directorychange::DirectoryWatcher>(change);
    shellWatcher_=std::make_unique<fxfile::directorychange::ShellNamespaceWatcher>(
        std::move(change));
}

ShellNavigationController::~ShellNavigationController()
{
    shutdown();
}

ShellNavigationController::StartFailure ShellNavigationController::start(
    std::wstring absoluteHelperExe)
{
    if(!supervisor_->start(std::move(absoluteHelperExe)))
        return StartFailure::Supervisor;
    if(!watcher_->start()){
        supervisor_->shutdown();
        return StartFailure::DirectoryWatcher;
    }
    if(!shellWatcher_->start()){
        watcher_->shutdown();
        supervisor_->shutdown();
        return StartFailure::ShellNamespaceWatcher;
    }
    return StartFailure::None;
}

void ShellNavigationController::shutdown() noexcept
{
    if(supervisor_)supervisor_->shutdown();
    if(watcher_)watcher_->shutdown();
    if(shellWatcher_)shellWatcher_->shutdown();
    for(int side=0;side<2;++side)clearWatch(side);
}

bool ShellNavigationController::validTab(
    fxfile::explorerui::Model const& model,int side,std::size_t tab) const noexcept
{
    if(side<0||side>1)return false;
    auto const& pane=model.panes[static_cast<std::size_t>(side)];
    return tab<pane.tabs.size()&&tab<pane.routeIds.size()&&
        tab<pane.pending.size()&&tab<pane.filesystemPaths.size();
}

std::uint64_t ShellNavigationController::submitParsing(
    fxfile::explorerui::Model& model,int side,std::size_t tab,
    std::wstring path,bool supersedeOthers)
{
    if(!validTab(model,side,tab))return 0;
    auto& pane=model.panes[static_cast<std::size_t>(side)];
    const auto id=supervisor_->submitParsing(
        side,pane.routeIds[tab],std::move(path));
    if(id)model.markPending(side,tab,id,supersedeOthers);
    return id;
}

std::uint64_t ShellNavigationController::submitActive(
    fxfile::explorerui::Model& model,int side,
    fxfile::shellnav::Location target,
    fxfile::shellnav::NavigationAction action)
{
    if(side<0||side>1||!target.valid())return 0;
    auto& pane=model.panes[static_cast<std::size_t>(side)];
    if(!validTab(model,side,pane.active))return 0;
    const auto tab=pane.active;
    const auto route=pane.routeIds[tab];
    const auto id=supervisor_->submit(side,route,std::move(target),action);
    if(id){
        if(watchedDirectory_[side]&&watchedRoutes_[side]==route){
            // F5 and watcher refreshes share the same live subscription.
            // Carry one dirty indication only across a same-folder refresh.
            const bool sameFolder=action==fxfile::shellnav::NavigationAction::Refresh&&
                (side==0||model.split)&&pane.filesystemPaths[tab]==watchedPaths_[side];
            refreshDirty_[side]=sameFolder&&refreshRequests_[side]!=0&&
                pane.pending[tab]==refreshRequests_[side]&&refreshDirty_[side];
            refreshRequests_[side]=sameFolder?id:0;
        }
        model.markPending(side,tab,id,true);
    }
    return id;
}

std::uint64_t ShellNavigationController::submitNextPage(
    fxfile::explorerui::Model& model,int side,std::size_t ceiling)
{
    if(side<0||side>1)return 0;
    ceiling=(std::min)(
        ceiling,
        static_cast<std::size_t>(fxfile::isolation::kMaxBrowseEntries));
    if(!ceiling)return 0;
    auto& pane=model.panes[static_cast<std::size_t>(side)];
    if(!validTab(model,side,pane.active)||
       pane.pending[pane.active])return 0;
    auto& session=pane.tabs[pane.active];
    auto const& snapshot=session.snapshot();
    const auto residentEnd=snapshot.residentEndOffset();
    if(residentEnd>=ceiling)return 0;
    std::size_t offset=residentEnd;
    std::size_t limit=0;
    if(residentEnd<snapshot.nextOffset){
        limit=(std::min)({
            static_cast<std::size_t>(fxfile::isolation::kMaxPageEntries),
            snapshot.nextOffset-residentEnd,
            ceiling-residentEnd});
    }else{
        offset=snapshot.nextOffset;
        if(!snapshot.truncated||offset>=ceiling)return 0;
        limit=(std::min)(
            static_cast<std::size_t>(fxfile::isolation::kMaxPageEntries),
            ceiling-offset);
    }
    if(!limit)return 0;
    fxfile::shellnav::Location target(snapshot.folder);
    if(!target.valid())return 0;
    const auto id=supervisor_->submitPage(
        side,pane.routeIds[pane.active],std::move(target),
        static_cast<std::uint32_t>(offset),
        static_cast<std::uint32_t>(limit));
    if(id)model.markPending(side,pane.active,id,true);
    return id;
}

std::uint64_t ShellNavigationController::submitPreviousPage(
    fxfile::explorerui::Model& model,int side)
{
    if(side<0||side>1)return 0;
    auto& pane=model.panes[static_cast<std::size_t>(side)];
    if(!validTab(model,side,pane.active)||
       pane.pending[pane.active])return 0;
    auto& session=pane.tabs[pane.active];
    auto const& snapshot=session.snapshot();
    if(!snapshot.baseOffset)return 0;
    const auto offset=snapshot.baseOffset>
        fxfile::isolation::kMaxPageEntries?
        snapshot.baseOffset-fxfile::isolation::kMaxPageEntries:0;
    const auto limit=snapshot.baseOffset-offset;
    fxfile::shellnav::Location target(snapshot.folder);
    if(!target.valid()||!limit)return 0;
    const auto id=supervisor_->submitPage(
        side,pane.routeIds[pane.active],std::move(target),
        static_cast<std::uint32_t>(offset),
        static_cast<std::uint32_t>(limit));
    if(id)model.markPending(side,pane.active,id,true);
    return id;
}

ShellNavigationController::Completion ShellNavigationController::accept(
    fxfile::explorerui::Model& model,
    fxfile::shellnav::IsolatedResult result)
{
    Completion completed{};
    completed.action=result.action;
    completed.recovered=result.recovered;
    completed.timedOut=result.timedOut;
    completed.networkRequest=result.networkRequest;
    completed.helperExitKnown=result.helperExitKnown;
    completed.helperExitCode=result.helperExitCode;
    completed.retryHr=result.retryHr;
    completed.retryHelperExitKnown=result.retryHelperExitKnown;
    completed.retryHelperExitCode=result.retryHelperExitCode;
    completed.hr=result.hr;
    completed.request=result.request;

    for(int side=0;side<2;++side){
        auto& pane=model.panes[static_cast<std::size_t>(side)];
        for(std::size_t tab=0;tab<pane.routeIds.size();++tab){
            if(pane.routeIds[tab]!=result.route ||
               pane.pending[tab]!=result.request)continue;
            completed.side=side;
            completed.tab=tab;
            completed.active=tab==pane.active;
            if(!model.completeRequest(
                side,tab,result.route,result.request))return completed;
            if(FAILED(result.hr)){
                completed.kind=CompletionKind::Failed;
                return completed;
            }
            if(result.action==fxfile::shellnav::NavigationAction::Continue){
                auto& session=pane.tabs[tab];
                auto const& current=session.snapshot();
                const auto residentEnd=current.residentEndOffset();
                HRESULT pageHr=HRESULT_FROM_WIN32(ERROR_INVALID_STATE);
                if(result.pageOffset==residentEnd){
                    if(result.pageOffset<current.nextOffset&&
                       result.snapshot.nextOffset!=
                           static_cast<std::size_t>(result.pageOffset)+
                           result.pageLimit){
                        completed.hr=pageHr;
                        completed.kind=CompletionKind::Rejected;
                        return completed;
                    }
                    pageHr=session.appendPage(
                        std::move(result.snapshot),result.pageOffset);
                    completed.pageDirection=PageDirection::Forward;
                }else if(result.pageOffset<current.baseOffset&&
                         result.snapshot.nextOffset==current.baseOffset){
                    pageHr=session.prependPage(
                        std::move(result.snapshot),current.baseOffset);
                    completed.pageDirection=PageDirection::Backward;
                }
                completed.hr=pageHr;
                completed.kind=SUCCEEDED(pageHr)?
                    CompletionKind::Extended:CompletionKind::Rejected;
                return completed;
            }
            const auto applied=pane.tabs[tab].accept(
                std::move(result.snapshot),historyAction(result.action));
            completed.hr=applied;
            if(applied==S_OK){
                pane.filesystemPaths[tab]=std::move(result.filesystemPath);
                completed.kind=CompletionKind::Applied;
            }else if(FAILED(applied)){
                completed.kind=CompletionKind::Rejected;
            }else{
                completed.kind=CompletionKind::NoChange;
            }
            return completed;
        }
    }
    return completed;
}

void ShellNavigationController::clearWatch(int side) noexcept
{
    if(side<0||side>1)return;
    watchedRoutes_[side]=0;
    watchTokens_[side]=0;
    watchedPaths_[side].clear();
    watchedDirectory_[side]=false;
    refreshRequests_[side]=0;
    refreshDirty_[side]=false;
}

void ShellNavigationController::clearWatchForRoute(std::uint64_t route) noexcept
{
    for(int side=0;side<2;++side)
        if(watchedRoutes_[side]==route)clearWatch(side);
}

void ShellNavigationController::updateWatch(
    fxfile::explorerui::Model const& model,int side,bool force,
    bool forceShellNamespace)
{
    if(side<0||side>1)return;
    auto detachWatch=[&]{
        const auto watchedRoute=watchedRoutes_[side];
        clearWatch(side);
        if(watchedRoute){
            watcher_->unwatch(watchedRoute);
            shellWatcher_->unwatch(watchedRoute);
        }
    };
    // An unsplit window retains the right tab, but not an active subscription.
    if(side==1&&!model.split){
        detachWatch();
        return;
    }
    auto const& pane=model.panes[static_cast<std::size_t>(side)];
    if(!validTab(model,side,pane.active))return;
    const auto route=pane.routeIds[pane.active];
    const auto& path=pane.filesystemPaths[pane.active];
    if(!force&&route==watchedRoutes_[side]&&path==watchedPaths_[side])return;

    detachWatch();

    auto const& location=pane.tabs[pane.active].snapshot().folder;
    if(path.empty()&&!location.valid())return;

    const auto token=nextWatchToken_++;
    const bool watchDirectory=!path.empty()&&!(forceShellNamespace&&side==0);
    if(watchDirectory)
        watcher_->watch(route,token,path);
    else if(location.valid())
        shellWatcher_->watch(route,token,location.get());
    else
        return;

    watchedRoutes_[side]=route;
    watchTokens_[side]=token;
    watchedPaths_[side]=path;
    watchedDirectory_[side]=watchDirectory;
}

ShellNavigationController::ChangeDisposition
ShellNavigationController::handleChange(
    fxfile::explorerui::Model& model,
    std::uint64_t route,std::uint64_t token)
{
    for(int side=0;side<2;++side){
        if(route!=watchedRoutes_[side]||token!=watchTokens_[side])continue;
        if(side==1&&!model.split)return ChangeDisposition::Ignored;
        auto& pane=model.panes[static_cast<std::size_t>(side)];
        if(!validTab(model,side,pane.active)||
           pane.routeIds[pane.active]!=route)
            return ChangeDisposition::Ignored;
        if(const auto pending=pane.pending[pane.active]){
            // Coalesce only while refreshing this watched folder.
            if(watchedDirectory_[side]&&pending==refreshRequests_[side])
                refreshDirty_[side]=true;
            return ChangeDisposition::Ignored;
        }
        refreshRequests_[side]=0;
        refreshDirty_[side]=false;
        auto target=pane.tabs[pane.active].target(
            fxfile::shellnav::HistoryAction::Refresh);
        if(!target.valid())return ChangeDisposition::InvalidTarget;
        const auto request=submitActive(
            model,side,std::move(target),
            fxfile::shellnav::NavigationAction::Refresh);
        return request?ChangeDisposition::Queued:ChangeDisposition::SubmitFailed;
    }
    return ChangeDisposition::Ignored;
}

ShellNavigationController::DeferredWatchChange
ShellNavigationController::takeDeferredWatchChange(
    fxfile::explorerui::Model const& model,
    std::uint64_t route,std::uint64_t request)
{
    if(!route||!request)return {};
    for(int side=0;side<2;++side){
        if(watchedRoutes_[side]!=route||refreshRequests_[side]!=request)
            continue;
        refreshRequests_[side]=0;
        if(!std::exchange(refreshDirty_[side],false))return {};
        auto const& pane=model.panes[side];
        if((side==1&&!model.split)||!validTab(model,side,pane.active)||
           pane.routeIds[pane.active]!=route||pane.pending[pane.active]!=request||
           pane.filesystemPaths[pane.active]!=watchedPaths_[side])
            return {};
        return {side,route,watchedPaths_[side]};
    }
    return {};
}

std::uint64_t ShellNavigationController::replayDeferredWatchChange(
    fxfile::explorerui::Model& model,DeferredWatchChange const& change)
{
    const auto side=change.side;
    if(side<0||side>1||(side==1&&!model.split)||
       !watchedDirectory_[side]||watchedRoutes_[side]!=change.route||
       watchedPaths_[side]!=change.path)
        return 0;
    auto const& pane=model.panes[side];
    if(!validTab(model,side,pane.active)||pane.pending[pane.active]||
       pane.routeIds[pane.active]!=change.route||
       pane.filesystemPaths[pane.active]!=change.path)
        return 0;
    // A fresh registration for the same path may have a new token.
    // Attempt one follow-up; a refused submission is not retried here.
    return handleChange(model,change.route,watchTokens_[side])==ChangeDisposition::Queued
        ?pane.pending[pane.active]:0;
}

void ShellNavigationController::forget(std::uint64_t route)
{
    if(!route)return;
    supervisor_->forget(route);
    watcher_->unwatch(route);
    shellWatcher_->unwatch(route);
    clearWatchForRoute(route);
}

void ShellNavigationController::suspend(fxfile::explorerui::Model& model)
{
    for(int side=0;side<2;++side){
        auto& pane=model.panes[static_cast<std::size_t>(side)];
        for(auto route:pane.routeIds){
            watcher_->unwatch(route);
            shellWatcher_->unwatch(route);
        }
        for(auto& pending:pane.pending)pending=0;
        clearWatch(side);
    }
}

void ShellNavigationController::release(fxfile::explorerui::Model& model)
{
    for(int side=0;side<2;++side){
        auto& pane=model.panes[static_cast<std::size_t>(side)];
        for(auto route:pane.routeIds)forget(route);
        for(auto& pending:pane.pending)pending=0;
    }
}

#if defined(_DEBUG)
std::uint64_t ShellNavigationController::submitOwnedTestDelay(
    fxfile::explorerui::Model& model,int side,std::size_t tab,
    std::wstring recoveryFolder,bool supersedeOthers)
{
    if(!validTab(model,side,tab))return 0;
    auto& pane=model.panes[static_cast<std::size_t>(side)];
    const auto id=supervisor_->submitOwnedTestDelay(
        side,pane.routeIds[tab],std::move(recoveryFolder));
    if(id)model.markPending(side,tab,id,supersedeOthers);
    return id;
}

std::uint64_t ShellNavigationController::submitOwnedComDelay(
    fxfile::explorerui::Model& model,int side,std::size_t tab,
    std::wstring recoveryFolder,bool exhaust,bool supersedeOthers)
{
    if(!validTab(model,side,tab))return 0;
    auto& pane=model.panes[static_cast<std::size_t>(side)];
    const auto id=supervisor_->submitOwnedComDelay(
        side,pane.routeIds[tab],std::move(recoveryFolder),exhaust);
    if(id)model.markPending(side,tab,id,supersedeOthers);
    return id;
}
#endif

} // namespace fxfile::previewnav
