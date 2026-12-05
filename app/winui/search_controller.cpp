#include "pch.h"
#include "search_controller.h"
#include <mutex>
#include <thread>
#include <utility>

namespace fxfile::previewsearch {

struct SearchController::SharedState final {
    mutable std::mutex mutex;
    std::uint64_t epoch=0;
    std::uint64_t recentRevision=0;
    bool recentReady=false;
    bool closing=false;
    std::shared_ptr<std::atomic_bool> cancel{};
    std::vector<std::wstring> recent{};
};

SearchController::SearchController()
    : state_(std::make_shared<SharedState>())
{
}

SearchController::~SearchController()
{
    prepareForClose();
}

SearchController::StartStatus SearchController::validateRequest(
    Request const& request) noexcept
{
    if(request.scope.empty()||request.scope.size()>32700)
        return StartStatus::InvalidRequest;
    switch(fxfile::preview::validateSearchQuery(request.query)){
    case fxfile::preview::SearchQueryValidation::Valid:
        return StartStatus::Started;
    case fxfile::preview::SearchQueryValidation::InvalidExtension:
        return StartStatus::InvalidExtension;
    case fxfile::preview::SearchQueryValidation::InvalidSizeRange:
        return StartStatus::InvalidSizeRange;
    case fxfile::preview::SearchQueryValidation::InvalidDateRange:
        return StartStatus::InvalidDateRange;
    case fxfile::preview::SearchQueryValidation::InvalidContentTerm:
        return StartStatus::InvalidContentTerm;
    case fxfile::preview::SearchQueryValidation::InvalidContentEncoding:
        return StartStatus::InvalidContentEncoding;
    case fxfile::preview::SearchQueryValidation::InvalidContentRegex:
        return StartStatus::InvalidContentPattern;
    case fxfile::preview::SearchQueryValidation::InvalidRegex:
        return StartStatus::InvalidPattern;
    case fxfile::preview::SearchQueryValidation::InvalidIndexedCriteria:
        return StartStatus::InvalidIndexedCriteria;
    default:
        return StartStatus::InvalidRequest;
    }
}

bool SearchController::sameContext(
    Context const& a,Context const& b) noexcept
{
    return a.windowIdentity==b.windowIdentity&&
           a.side==b.side&&a.tab==b.tab&&a.route==b.route&&
           a.paneFolder==b.paneFolder&&
           a.scope==b.scope&&
           fxfile::preview::sameSearchQuery(a.query,b.query);
}

bool SearchController::rebaseAfterEarlierTabClosed(
    Context& stored,Context const& live) noexcept
{
    // A route belongs to one WindowTab and one pane. Do not weaken the
    // existing sameContext contract for navigation or stale work.
    if(!stored.route||stored.route!=live.route||
       stored.tab<=live.tab)return false;
    const auto previousTab=stored.tab;
    stored.tab=live.tab;
    if(sameContext(stored,live))return true;
    stored.tab=previousTab;
    return false;
}

SearchController::StartStatus SearchController::start(
    Request request,Context context,Post post,
    CompletionCallback completion)
{
    const auto validation=validateRequest(request);
    if(validation!=StartStatus::Started)return validation;
    if(!post||!completion)return StartStatus::ThreadStartFailed;

    auto cancel=std::make_shared<std::atomic_bool>(false);
    std::uint64_t ticket=0;
    {
        std::lock_guard<std::mutex> lock(state_->mutex);
        if(state_->closing)return StartStatus::Closing;
        if(state_->cancel)state_->cancel->store(true);
        ticket=++state_->epoch;
        state_->cancel=cancel;
    }

    auto shared=state_;
    try{
        std::thread([
            shared,cancel,ticket,request=std::move(request),
            context=std::move(context),post=std::move(post),
            completion=std::move(completion)
        ]() mutable {
            Completion value{};
            value.ticket=ticket;
            value.context=std::move(context);
            value.request=std::move(request);
            try{
                value.result=value.request.query.mode==
                    fxfile::preview::SearchMode::WindowsIndex?
                    fxfile::preview::scanIndexedFiles(
                       value.request.scope,value.request.query,cancel):
                    fxfile::preview::scanFiles(
                       value.request.scope,value.request.query,cancel);
            }catch(...){
                value.result.scope=value.request.scope;
                value.result.term=value.request.query.term;
                value.result.valid=false;
            }
            bool posted=false;
            try{
                posted=post([
                    completion=std::move(completion),
                    value=std::move(value)
                ]() mutable {
                    completion(std::move(value));
                });
            }catch(...){}
            if(!posted){
                try{
                    std::lock_guard<std::mutex> lock(shared->mutex);
                    if(shared->epoch==ticket&&shared->cancel==cancel)
                        shared->cancel.reset();
                }catch(...){}
            }
        }).detach();
        return StartStatus::Started;
    }catch(...){
        std::lock_guard<std::mutex> lock(state_->mutex);
        if(state_->epoch==ticket&&state_->cancel==cancel)
            state_->cancel.reset();
        return StartStatus::ThreadStartFailed;
    }
}

SearchController::Acceptance SearchController::accept(
    Completion const& completion,Context const& liveContext)
{
    Acceptance accepted{};
    std::lock_guard<std::mutex> lock(state_->mutex);
    if(state_->closing||completion.ticket!=state_->epoch)
        return accepted;

    if((state_->cancel&&state_->cancel->load())||
       completion.result.canceled){
        state_->cancel.reset();
        accepted.disposition=Disposition::Canceled;
        return accepted;
    }

    if(!sameContext(completion.context,liveContext)){
        state_->cancel.reset();
        accepted.disposition=Disposition::StaleContext;
        return accepted;
    }

    state_->cancel.reset();
    if(!completion.result.valid){
        accepted.disposition=Disposition::Invalid;
        return accepted;
    }

    accepted.disposition=Disposition::Applied;
    if(completion.request.remember&&
       !completion.result.indexUnavailable&&
       !completion.result.indexTimedOut){
        if(!state_->recentReady){
            accepted.recentSaved=false;
            return accepted;
        }
        auto persist=state_->recent;
        if(!fxfile::preview::rememberScope(persist,completion.request.scope)){
            accepted.recentSaved=false;
            return accepted;
        }
        // Keep the model and disk in the same order as an explicit clear.
        accepted.recentSaved=fxfile::preview::writeRecentScopes(persist);
        if(accepted.recentSaved){
            accepted.recentChanged=persist!=state_->recent;
            state_->recent=std::move(persist);
            ++state_->recentRevision;
        }
    }
    return accepted;
}

void SearchController::invalidate() noexcept
{
    try{
        std::lock_guard<std::mutex> lock(state_->mutex);
        ++state_->epoch;
        if(state_->cancel)state_->cancel->store(true);
        state_->cancel.reset();
    }catch(...){}
}

void SearchController::prepareForClose() noexcept
{
    try{
        std::lock_guard<std::mutex> lock(state_->mutex);
        if(state_->closing)return;
        state_->closing=true;
        ++state_->epoch;
        if(state_->cancel)state_->cancel->store(true);
        state_->cancel.reset();
    }catch(...){}
}

bool SearchController::loadRecents(
    Post post,RecentCallback completion)
{
    if(!post||!completion)return false;
    std::uint64_t revision=0;
    {
        std::lock_guard<std::mutex> lock(state_->mutex);
        if(state_->closing)return false;
        revision=state_->recentRevision;
    }
    auto shared=state_;
    try{
        std::thread([
            shared,revision,post=std::move(post),
            completion=std::move(completion)
        ]() mutable {
            std::vector<std::wstring> loaded;
            const bool readable=fxfile::preview::readRecentScopes(loaded);
            bool applied=false;
            {
                std::lock_guard<std::mutex> lock(shared->mutex);
                if(!shared->closing&&
                   shared->recentRevision==revision){
                    shared->recentReady=readable;
                    if(readable)shared->recent=std::move(loaded);
                    applied=readable;
                }
            }
            try{
                (void)post([
                    completion=std::move(completion),applied
                ]() mutable {
                    completion(applied);
                });
            }catch(...){}
        }).detach();
        return true;
    }catch(...){
        return false;
    }
}

std::vector<std::wstring> SearchController::recentScopes() const
{
    try{
        std::lock_guard<std::mutex> lock(state_->mutex);
        return state_->recent;
    }catch(...){
        return {};
    }
}

bool SearchController::clearRecent()
{
    std::lock_guard<std::mutex> lock(state_->mutex);
    if(state_->closing||!fxfile::preview::writeRecentScopes({}))return false;
    state_->recent.clear();
    state_->recentReady=true;
    ++state_->recentRevision;
    return true;
}

} // namespace fxfile::previewsearch
