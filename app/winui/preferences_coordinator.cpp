#include "preferences_coordinator.h"
#include <thread>
#include <utility>

namespace fxfile::previewprefs {

bool PreferencesCoordinator::load() noexcept
{
    using fxfile::uisettings::ReadState;
    const auto state=fxfile::uisettings::loadState(preferences_);
    writableProfile_=state!=ReadState::Unreadable;
    return state==ReadState::Valid;
}

bool PreferencesCoordinator::persist(Post post,FailureCallback failure)
{
    // Do not replace a recovered profile with defaults from a failed startup.
    if(!canPersist())return false;
    const auto snapshot=preferences_;
    auto guard=writeMutex_;
    auto revision=revision_;
    const auto ticket=revision->fetch_add(1)+1;
    try{
        std::thread([
            snapshot,guard=std::move(guard),revision=std::move(revision),
            ticket,post=std::move(post),failure=std::move(failure)]() mutable {
            std::lock_guard<std::mutex> lock(*guard);
            if(ticket!=revision->load())return;
            if(fxfile::uisettings::save(snapshot))return;
            if(ticket!=revision->load()||!post||!failure)return;
            try{
                post([revision,ticket,failure=std::move(failure)]() mutable {
                    // A newer save can start while the failure is in the UI queue.
                    if(ticket==revision->load())failure();
                });
            }catch(...){}
        }).detach();
    }catch(...){
        return false;
    }
    return true;
}

} // namespace fxfile::previewprefs
