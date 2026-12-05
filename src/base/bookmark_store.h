#pragma once
#include <cstddef>
#include <optional>
#include <string>
#include <vector>

namespace fxfile::bookmarks {

struct Item {
    std::wstring name;
    std::wstring path;
    bool operator==(Item const& other) const noexcept {
        return name == other.name && path == other.path;
    }
};

enum class Profile { Folders, Files };

enum class MutationResult {
    Applied,
    Invalid,
    Duplicate,
    Full,
    NotFound,
};

struct ImportResult {
    bool loaded = false;
    std::size_t added = 0;
    std::size_t skipped = 0;
};

class Store final {
public:
    static constexpr std::size_t kMaxItems = 100;
    static constexpr std::size_t kMaxName = 256;
    static constexpr std::size_t kMaxPath = 32760;

    explicit Store(Profile profile=Profile::Folders) noexcept : mProfile(profile) {}

    std::vector<Item> const& items() const noexcept { return mItems; }

    bool load() noexcept;
    bool save() noexcept;
    bool lastSaveConflicted() const noexcept { return mSaveConflicted; }
    bool loadFrom(std::wstring const& path) noexcept;
    bool saveTo(std::wstring const& path) const noexcept;

    MutationResult add(std::wstring name, std::wstring path) noexcept;
    MutationResult rename(std::size_t index, std::wstring name) noexcept;
    bool erase(std::size_t index) noexcept;
    bool moveAdjacent(std::size_t index, int offset) noexcept;
    ImportResult importLegacy(std::wstring const& path) noexcept;

    static std::wstring privatePath();

private:
    std::wstring storagePath() const {
        auto path=privatePath();
        if(mProfile==Profile::Files&&!path.empty()) {
            const auto slash=path.find_last_of(L"\\/");
            if(slash==std::wstring::npos)return {};
            path.replace(slash+1,std::wstring::npos,L"file-favorites-v1.txt");
        }
        return path;
    }
    wchar_t const* schema() const noexcept {
        return mProfile==Profile::Files?L"schema=file-favorites-1":L"schema=1";
    }
    Profile mProfile;
    bool saveToImpl(std::wstring const& path, bool* conflict,
                    std::vector<Item> const* expected) const noexcept;
    std::vector<Item> mItems;
    std::optional<std::vector<Item>> mPersistedItems;
    bool mProfileExists=false;
    bool mSaveConflicted=false;
};

} // namespace fxfile::bookmarks
