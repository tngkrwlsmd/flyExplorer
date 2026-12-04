#include <iostream>

struct IInspectable {};
struct RoutedEventArgs {};
struct SizeChangedEventArgs {};
enum class Visibility { Collapsed, Visible };
enum class FocusState { Unfocused, Keyboard };

struct MainWindow {
    bool mClosing{};
    bool visible{true};
    bool focus{true};
    int paneReads{}, buttonReads{}, stateReads{}, scrolled{}, synced{}, queued{};
    struct WindowState {
        bool fileInfoPaneVisible{true};
        bool textPreviewEnabled{};
    } state;
    struct Pane {
        bool visible;
        explicit operator bool() const { return true; }
        auto Visibility() const -> ::Visibility {
            return visible ? ::Visibility::Visible : ::Visibility::Collapsed;
        }
    };
    struct Button {
        MainWindow& ui;
        explicit operator bool() const { return true; }
        auto FocusState() const -> ::FocusState {
            return ui.focus ? ::FocusState::Keyboard : ::FocusState::Unfocused;
        }
        void StartBringIntoView() const { ++ui.scrolled; }
    };
    Pane FileInfoPane() { ++paneReads; return {visible}; }
    Button TextPreviewToggleButton() { ++buttonReads; return {*this}; }
    WindowState& ActiveWindowTab() { ++stateReads; return state; }
    void SyncTextPreviewToggle() { ++synced; }
    void QueueTextPreview() { ++queued; }
    void OnFileInfoViewportSizeChanged(IInspectable const&, SizeChangedEventArgs const&);
    void OnToggleTextPreview(IInspectable const&, RoutedEventArgs const&);
};

#include "preview_events.inc"

int main() {
    int failures = 0;
    auto check = [&](bool ok, char const* name) {
        std::cout << (ok ? "PASS " : "FAIL ") << name << '\n';
        failures += !ok;
    };
    MainWindow closed;
    closed.mClosing = true;
    closed.OnFileInfoViewportSizeChanged({}, {});
    check(!closed.paneReads && !closed.buttonReads && !closed.scrolled,
          "closing_resize_avoids_xaml");
    closed.OnToggleTextPreview({}, {});
    check(!closed.stateReads && !closed.state.textPreviewEnabled && !closed.synced
          && !closed.queued, "closing_toggle_avoids_workspace");
    MainWindow open;
    open.OnFileInfoViewportSizeChanged({}, {});
    check(open.scrolled == 1 && !open.queued, "visible_focused_resize_scrolls_only");
    open.focus = false;
    open.OnFileInfoViewportSizeChanged({}, {});
    check(open.scrolled == 1, "unfocused_resize_keeps_focus");
    open.visible = false;
    open.OnFileInfoViewportSizeChanged({}, {});
    check(open.buttonReads == 2 && open.scrolled == 1, "hidden_resize_avoids_button");
    open.OnToggleTextPreview({}, {});
    check(open.state.textPreviewEnabled && open.synced == 1 && open.queued == 1,
          "active_toggle_still_enables_preview");
    open.state.fileInfoPaneVisible = false;
    open.OnToggleTextPreview({}, {});
    check(open.state.textPreviewEnabled && open.synced == 1 && open.queued == 1,
          "hidden_toggle_leaves_consent_unchanged");
    return failures != 0;
}
