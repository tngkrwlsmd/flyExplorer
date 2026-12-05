#pragma once
#include <cstddef>
#include <optional>
#include <tuple>
#include <string>
#include <vector>

namespace fxfile::searchpresets {

struct Preset final {
    std::wstring name;
    std::wstring term;
    std::wstring contentTerm;
    int contentEncoding=0;
    std::wstring extension;
    std::wstring minSizeKb;
    std::wstring maxSizeKb;
    std::wstring modifiedAfter;
    std::wstring modifiedBefore;
    bool regex=false;
    bool contentRegex=false;
    bool caseSensitive=false;
    int kind=0;

    bool operator==(Preset const& other) const noexcept {
        return fields() == other.fields();
    }

private:
    using Fields = std::tuple<std::wstring const&, std::wstring const&,
        std::wstring const&, int const&, std::wstring const&, std::wstring const&,
        std::wstring const&, std::wstring const&, std::wstring const&, bool const&,
        bool const&, bool const&, int const&>;
    Fields fields() const noexcept {
        return std::tie(name,term,contentTerm,contentEncoding,extension,minSizeKb,
                        maxSizeKb,modifiedAfter,modifiedBefore,regex,contentRegex,
                        caseSensitive,kind);
    }
};

enum class MutationResult { Applied, Invalid, Duplicate, Full, NotFound };

class Store final {
public:
    static constexpr std::size_t kMaxItems=20;
    static constexpr std::size_t kMaxName=56;
    static constexpr std::size_t kMaxField=256;

    std::vector<Preset> const& items() const noexcept { return mItems; }
    bool load() noexcept;
    bool save() noexcept;
    bool lastSaveConflicted() const noexcept { return mSaveConflicted; }
    bool loadFrom(std::wstring const& path) noexcept;
    bool saveTo(std::wstring const& path) const noexcept;
    MutationResult add(Preset value) noexcept;
    MutationResult update(std::size_t index,Preset value) noexcept;
    bool erase(std::size_t index) noexcept;
    static std::wstring privatePath();

private:
    bool saveToImpl(std::wstring const& path,bool* conflict,
                    std::vector<Preset> const* expectedExisting=nullptr) const noexcept;
    std::vector<Preset> mItems;
    std::optional<std::vector<Preset>> mPersistedItems;
    bool mProfileExists=false;
    bool mSaveConflicted=false;
};

} // namespace fxfile::searchpresets
