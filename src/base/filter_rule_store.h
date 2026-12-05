#pragma once
#include <cstddef>
#include <optional>
#include <string>
#include <vector>

namespace fxfile::filterrules {

struct Rule final {
    std::wstring name;
    std::wstring masks;
    int color=0; // 0=theme default, 1..4=bounded accent palette
    int icon=0;  // 0=none, 1..4=secondary classification badge
    bool operator==(Rule const&) const = default;
};

enum class MutationResult {
    Applied,
    Invalid,
    Duplicate,
    Full,
    NotFound,
};

class Store final {
public:
    static constexpr std::size_t kMaxItems = 20;
    static constexpr std::size_t kMaxName = 56;
    static constexpr std::size_t kMaxMasks = 260;
    static constexpr int kMaxColor = 4;
    static constexpr int kMaxIcon = 4;

    std::vector<Rule> const& items() const noexcept { return mItems; }

    bool load() noexcept;
    bool save() noexcept;
    bool lastSaveConflicted() const noexcept { return mSaveConflicted; }
    bool loadFrom(std::wstring const& path) noexcept;
    bool saveTo(std::wstring const& path) const noexcept;

    MutationResult add(std::wstring name, std::wstring masks,
                       int color=0, int icon=0) noexcept;
    MutationResult update(
        std::size_t index, std::wstring name, std::wstring masks,
        int color=0, int icon=0) noexcept;
    bool erase(std::size_t index) noexcept;

    static std::wstring privatePath();
    // Same validation and whitespace rules for saving and applying a preset.
    // An empty return denotes an invalid preset expression.
    static std::wstring normalizeExpression(std::wstring const& expression) noexcept;
    static bool matches(
        std::wstring const& filename,
        std::wstring const& expression) noexcept;

private:
    bool writeTo(std::wstring const& path,bool* conflict,
                 std::vector<Rule> const* expected) const noexcept;
    std::vector<Rule> mItems;
    std::optional<std::vector<Rule>> mPersistedItems;
    bool mProfileExists=false;
    bool mSaveConflicted=false;
};

} // namespace fxfile::filterrules
