#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

struct Tag {
    std::uint64_t owner{};
    explicit operator bool() const { return owner != 0; }
};
template<class T> T unbox_value(Tag tag) { return tag.owner; }
// Use the same method spelling as the product.
struct ListView { ::Tag tag; auto Tag() const { return tag; } };

struct Navigation {
    std::wstring parsingName{L"right"};
    const Navigation& snapshot() const { return *this; }
};
struct Pane {
    std::size_t active{};
    std::vector<Navigation> tabs{{}};
    std::vector<int> pending{0};
    std::vector<std::uint64_t> routeIds{5};
    std::vector<std::wstring> filesystemPaths{L"right"};
};
struct Visible {
    std::size_t visibleTab{};
    std::uint64_t visibleRoute{5};
    std::wstring renderedFolder{L"right"};
};
struct Model { int activePane{0}; bool split{true}; Pane panes[2]; };
struct Window { std::uint64_t identity{42}; Model model; Visible fileLists[2]; };
struct Operations { bool confirming{}; bool pendingConfirmationToken() const { return confirming; } };
struct Context {
    std::uint64_t windowTabIdentity{};
    std::size_t tab{};
    std::uint64_t route{};
    std::wstring visibleFolder, visibleShellFolder;
};
struct MainWindow {
    Window window;
    bool mClosing{}, mPopulatingFileLists{};
    Operations mFileOperations;
    std::uint64_t owner{42};
    enum class Activate { Accept, Refuse, NewRoute, NewFolder, NewWindow } activation{};
    int activationCount{}, pastedSide{-1};
    const Window& ActiveWindowTab() const { return window; }
    Context FileOperationContext(int side) const {
        const auto& pane = window.model.panes[side];
        const auto tab = pane.active;
        return {window.identity, tab, pane.routeIds.at(tab),
                pane.filesystemPaths.at(tab), pane.tabs.at(tab).parsingName};
    }
    ListView LeftFiles() const { return {{owner}}; }
    ListView RightFiles() const { return {{owner}}; }
    void ActivatePane(int side) {
        ++activationCount;
        if (activation == Activate::Refuse) return;
        window.model.activePane = side;
        if (activation == Activate::NewRoute)
            window.fileLists[side].visibleRoute = ++window.model.panes[side].routeIds[0];
        if (activation == Activate::NewFolder)
            window.fileLists[side].renderedFolder = window.model.panes[side].tabs[0].parsingName =
                window.model.panes[side].filesystemPaths[0] = L"changed";
        if (activation == Activate::NewWindow) owner = ++window.identity;
    }
    void PasteFromWindowsClipboard() { pastedSide = window.model.activePane; }
    bool ActivateFileListForShortcut(int side);
    void PasteFromFileListShortcut(int side);
};

#include "file-list-paste.inc"

int main() {
    auto check = [](const char* name, auto setup, int side, int activationCount, int pastedSide) {
        MainWindow w;
        setup(w);
        w.PasteFromFileListShortcut(side);
        assert(w.activationCount == activationCount && w.pastedSide == pastedSide);
        std::cout << "PASS " << name << '\n';
    };
    check("active left", [](auto&){}, 0, 0, 0);
    check("visible right activates", [](auto&){}, 1, 1, 1);
    check("refused activation", [](auto& w){w.activation=MainWindow::Activate::Refuse;}, 1, 1, -1);
    check("hidden right", [](auto& w){w.window.model.split=false;}, 1, 0, -1);
    check("closing", [](auto& w){w.mClosing=true;}, 0, 0, -1);
    check("rebuilding", [](auto& w){w.mPopulatingFileLists=true;}, 0, 0, -1);
    check("modal confirmation", [](auto& w){w.mFileOperations.confirming=true;}, 0, 0, -1);
    check("pending navigation", [](auto& w){w.window.model.panes[1].pending[0]=1;}, 1, 0, -1);
    check("stale projection", [](auto& w){++w.window.fileLists[1].visibleRoute;}, 1, 0, -1);
    check("stale list owner", [](auto& w){++w.owner;}, 1, 0, -1);
    check("route replaced during activation", [](auto& w){w.activation=MainWindow::Activate::NewRoute;}, 1, 1, -1);
    check("folder replaced during activation", [](auto& w){w.activation=MainWindow::Activate::NewFolder;}, 1, 1, -1);
    check("window replaced during activation", [](auto& w){w.activation=MainWindow::Activate::NewWindow;}, 1, 1, -1);
}
