#include <iostream>
#include <string>

struct State {
    bool groupByType{true};
    struct Cache {
        bool disabled{};
        void disable() { disabled = true; }
    } groupTabCache;
    struct Collapse {
        int side{-1};
        void resetFor(int route, int tab, int pane) {
            if (route == 0 && tab == 0) side = pane;
        }
    } groupCollapse;
};

struct Probe {
    struct Tab { struct Model { int activePane{}; } model; } tab;
    struct Toolbar { int clears{}; void SetGroupState(int mode) { clears += mode == 0; } } toolbar;
    struct Notice { std::wstring text{L"active pane message"}; void Text(wchar_t const* value) { text = value; } } notice;
    auto& ActiveWindowTab() { return tab; }
    auto* fileBar() { return &toolbar; }
    auto& StatusText() { return notice; }

    void apply(State& state, int side, bool grouped) {
#include "group-notice.inc"
    }
};

int main() {
    int failures = 0;
    auto check = [&](bool pass, char const* name) {
        std::cout << (pass ? "PASS " : "FAIL ") << name << '\n';
        failures += !pass;
    };
    for (int active : {0, 1}) {
        Probe probe;
        probe.tab.model.activePane = active;
        const int background = 1 - active;
        State bg, fg, ready;
        probe.apply(bg, background, false);
        check(bg.groupTabCache.disabled && !bg.groupByType &&
              bg.groupCollapse.side == background, "background_group_reset_is_local");
        check(probe.toolbar.clears == 0 && probe.notice.text == L"active pane message",
              "background_keeps_active_notice_and_toolbar");
        probe.apply(ready, active, true);
        check(!ready.groupTabCache.disabled && ready.groupByType &&
              probe.toolbar.clears == 0, "ready_projection_is_unchanged");
        probe.apply(fg, active, false);
        check(fg.groupTabCache.disabled && !fg.groupByType &&
              probe.toolbar.clears == 1 && probe.notice.text != L"active pane message",
              "active_group_failure_reports_the_reason");
    }
    return failures != 0;
}
