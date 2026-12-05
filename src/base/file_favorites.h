#pragma once
// Explicit per-window file favorites. No folder imports, OS history or file
// launch/delete APIs here. All operations run on the owning UI thread.
#include "bookmark_store.h"
#include <algorithm>
#include <memory>
#include <utility>

namespace fxfile::filefavorites {
enum class Result { Applied, Invalid, Duplicate, Full, NotFound, ReadFailed, SaveFailed, Conflict };

class Controller final {
public:
    using Ticket=std::shared_ptr<std::wstring const>;
    bool ready() const noexcept {return loaded_&&!closed_;}
    auto const& items() const noexcept {return store_.items();}
    bool reload() {
        invalidateOpen();
        if(closed_)return false;
        auto next=store_;
        loaded_=next.load();
        if(loaded_)store_=std::move(next);
        return loaded_;
    }
    Result add(std::wstring path) {
        if(!ready())return Result::ReadFailed;
        const auto slash=path.find_last_of(L"\\/");
        if(slash==std::wstring::npos)return Result::Invalid;
        auto name=path.substr(slash+1);
        auto next=store_;
        using M=bookmarks::MutationResult;
        switch(next.add(std::move(name),std::move(path))) {
        case M::Applied: return commit(std::move(next));
        case M::Duplicate: return Result::Duplicate;
        case M::Full: return Result::Full;
        default: return Result::Invalid;
        }
    }
    Result remove(std::wstring const& path) {
        if(!ready())return Result::ReadFailed;
        auto const& saved=items();
        auto it=std::find_if(saved.begin(),saved.end(),
            [&](auto const& row){return row.path==path;});
        if(it==saved.end())return Result::NotFound;
        auto next=store_;
        if(!next.erase(static_cast<std::size_t>(it-saved.begin())))return Result::NotFound;
        return commit(std::move(next));
    }
    bool contains(std::wstring const& path) const noexcept {
        return ready()&&std::any_of(items().begin(),items().end(),
            [&](auto const& row){return row.path==path;});
    }
    Ticket beginOpen(std::wstring const& path) {
        if(active_||!contains(path))return {};
        active_=std::make_shared<std::wstring const>(path);
        return active_;
    }
    bool current(Ticket const& ticket) const noexcept {
        return ticket&&ticket==active_&&contains(*ticket);
    }
    bool finish(Ticket const& ticket) noexcept {
        if(!current(ticket))return false;
        invalidateOpen();
        return true;
    }
    void invalidateOpen() noexcept {active_.reset();}
    void close() noexcept {invalidateOpen();closed_=true;loaded_=false;}
private:
    Result commit(bookmarks::Store next) {
        // A failed write leaves the previously displayed list intact.
        invalidateOpen();
        if(!next.save()) {
            if(next.lastSaveConflicted()){loaded_=false;return Result::Conflict;}
            return Result::SaveFailed;
        }
        store_=std::move(next);
        return Result::Applied;
    }
    bookmarks::Store store_{bookmarks::Profile::Files};
    Ticket active_;
    bool loaded_=false,closed_=false;
};
} // namespace fxfile::filefavorites
