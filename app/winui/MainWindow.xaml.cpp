#include "pch.h"
#include <winrt/Microsoft.UI.Input.h>
#include <winrt/Microsoft.UI.Windowing.h>
#include "MainWindow.xaml.h"
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <optional>
#include "../../src/base/shell_assoc_type_core.h"
#include "../../src/base/shell_thumbnail_core.h"
#if __has_include("MainWindow.g.cpp")
#include "MainWindow.g.cpp"
#endif
#include <shellapi.h>
#include <commctrl.h>
#include <microsoft.ui.xaml.window.h>
#include "../../src/base/file_operation_core.h"
#include "../../src/base/shell_isolation_wire.h"
#include "../../src/base/shell_transfer_core.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cwchar>
#include <cwctype>
#include <thread>
#include <numeric>
#include <iterator>
#include <limits>
#include <system_error>
#include <winrt/Windows.System.h>
#include <winrt/Windows.UI.Core.h>
#include <winrt/Windows.UI.Text.h>
#include <winrt/Microsoft.UI.Xaml.Input.h>
#include <winrt/Microsoft.UI.Xaml.Automation.h>
#include <winrt/Microsoft.UI.Xaml.Media.h>
#include <winrt/Microsoft.UI.Xaml.Media.Imaging.h>
#include <robuffer.h>
#include <cstring>
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "comctl32.lib")

using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;

namespace {
    // Failure-only G01 lifecycle phase trace. Only a dedicated column-resize
    // owned fixture enables this; never log user paths or emit normal-app files.
    bool G01OwnedCloseTraceEnabled() noexcept
    {
        wchar_t enabled[8]{};
        if(::GetEnvironmentVariableW(
                L"FLY_G01_OWNED_CLOSE_TRACE",enabled,8)!=3||
           std::wcscmp(enabled,L"YES")!=0)return false;
        wchar_t temp[MAX_PATH]{};
        const auto length=::GetTempPathW(MAX_PATH,temp);
        if(!length||length>=MAX_PATH)return false;
        return std::wstring(temp,length).find(L"columns-gui-owned-")!=
               std::wstring::npos;
    }
    void TraceG01OwnedClose(char const* stage) noexcept
    {
        try{
            if(!G01OwnedCloseTraceEnabled())return;
            wchar_t temp[MAX_PATH]{};
            const auto length=::GetTempPathW(MAX_PATH,temp);
            if(!length||length>=MAX_PATH)return;
            std::wstring path(temp,length);
            path+=L"fly-g01-close-"+std::to_wstring(::GetCurrentProcessId())+
                  L".log";
            auto file=::CreateFileW(path.c_str(),FILE_APPEND_DATA,
                FILE_SHARE_READ,nullptr,OPEN_ALWAYS,
                FILE_ATTRIBUTE_NORMAL|FILE_FLAG_WRITE_THROUGH,nullptr);
            if(file==INVALID_HANDLE_VALUE)return;
            const auto bytes=static_cast<DWORD>(std::strlen(stage));
            if(bytes&&bytes<80){
                DWORD written{};
                ::WriteFile(file,stage,bytes,&written,nullptr);
                ::WriteFile(file,"\n",1,&written,nullptr);
            }
            ::CloseHandle(file);
        }catch(...){}
    }

    // G01 synthetic-startup diagnostics: record only fixed integer phases
    // into a test-owned, PID-qualified read-only-observable shared page.
    // This avoids file-open/write timing on the initial navigation path.
    // No user paths, data, remote memory access or ordinary-app artifacts.
    constexpr LONG kG01StartupMagic=0x47303150;
    constexpr LONG kG01StartupCapacity=64;
    char const* const kG01StartupPhases[]={
        "LEFT_SUBMIT_BEGIN","RIGHT_SUBMIT_BEGIN",
        "LEFT_SUBMIT_ACCEPTED","LEFT_SUBMIT_REJECTED",
        "RIGHT_SUBMIT_ACCEPTED","RIGHT_SUBMIT_REJECTED",
        "RESULT_CALLBACK","RESULT_ENQUEUE_OK",
        "RESULT_ENQUEUE_REJECTED","RESULT_IGNORED",
        "LEFT_APPLIED","LEFT_FAILED","LEFT_REJECTED",
        "LEFT_EXTENDED","LEFT_NOCHANGE",
        "RIGHT_APPLIED","RIGHT_FAILED","RIGHT_REJECTED",
        "RIGHT_EXTENDED","RIGHT_NOCHANGE",
        // Append-only IDs preserve the original event identities.
        "LEFT_HELPER_EXIT_0","LEFT_HELPER_EXIT_1",
        "LEFT_HELPER_EXIT_2","LEFT_HELPER_EXIT_3",
        "LEFT_HELPER_EXIT_4","LEFT_HELPER_EXIT_5",
        "LEFT_HELPER_EXIT_6","LEFT_HELPER_EXIT_7",
        "LEFT_HELPER_EXIT_NTSTATUS","LEFT_HELPER_EXIT_OTHER",
        "LEFT_HELPER_EXIT_UNKNOWN",
        "LEFT_RETRY_BROKEN_PIPE","LEFT_RETRY_TIMEOUT",
        "LEFT_RETRY_HELPER_EXIT_0","LEFT_RETRY_HELPER_EXIT_1",
        "LEFT_RETRY_HELPER_EXIT_2","LEFT_RETRY_HELPER_EXIT_3",
        "LEFT_RETRY_HELPER_EXIT_4","LEFT_RETRY_HELPER_EXIT_5",
        "LEFT_RETRY_HELPER_EXIT_6","LEFT_RETRY_HELPER_EXIT_7",
        "LEFT_RETRY_HELPER_EXIT_NTSTATUS","LEFT_RETRY_HELPER_EXIT_OTHER",
        "LEFT_RETRY_HELPER_EXIT_UNKNOWN"
    };
    struct G01StartupPage final {
        LONG magic=0;
        LONG pid=0;
        volatile LONG count=0;
        volatile LONG events[kG01StartupCapacity]{};
        volatile LONG leftFailureHr=0; // synthetic child only, no user data
    };
    struct G01StartupMapping final {
        HANDLE handle=nullptr;
        G01StartupPage* page=nullptr;
        G01StartupMapping() noexcept {
            wchar_t flag[8]{};
            const bool dedicated=
                ::GetEnvironmentVariableW(
                    L"FLY_G01_INTEGRATED_STARTUP_ONLY",flag,8)==3&&
                !std::wcscmp(flag,L"YES");
            // The full synthetic GUI can capture the same fixed PID-owned
            // phases on failure, without entering the G01-only test flow.
            const bool ownedGui=
                ::GetEnvironmentVariableW(
                    L"FLY_G01_OWNED_TRACE",flag,8)==3&&
                !std::wcscmp(flag,L"YES");
            if(!dedicated&&!ownedGui)return;
            wchar_t temp[MAX_PATH]{};
            const DWORD length=::GetTempPathW(MAX_PATH,temp);
            if(!length||length>=MAX_PATH)return;
            if(!std::wcsstr(temp,L"shell-owned-") ||
               !std::wcsstr(temp,L"\\tmp\\"))return;
            wchar_t name[100]{};
            const auto pid=::GetCurrentProcessId();
            if(swprintf_s(name,std::size(name),
                L"Local\\flyExplorer-G01-startup-%lu",
                static_cast<unsigned long>(pid))<0)return;
            handle=::CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,
                PAGE_READWRITE,0,sizeof(G01StartupPage),name);
            if(!handle)return;
            page=static_cast<G01StartupPage*>(
                ::MapViewOfFile(handle,FILE_MAP_WRITE,0,0,sizeof(G01StartupPage)));
            if(!page)return;
            page->magic=kG01StartupMagic;
            page->pid=static_cast<LONG>(pid);
            page->count=0;
        }
        ~G01StartupMapping() noexcept {
            if(page)::UnmapViewOfFile(page);
            if(handle)::CloseHandle(handle);
        }
        G01StartupMapping(G01StartupMapping const&)=delete;
        G01StartupMapping& operator=(G01StartupMapping const&)=delete;
    };
    void TraceG01OwnedStartup(char const* phase,HRESULT failureHr=S_OK) noexcept
    {
        // Construct once at the first test-owned QueuePath request.
        static G01StartupMapping mapping;
        if(!mapping.page||!phase)return;
        LONG code=0;
        for(std::size_t i=0;i<std::size(kG01StartupPhases);++i){
            if(std::strcmp(phase,kG01StartupPhases[i])==0){
                code=static_cast<LONG>(i+1);
                break;
            }
        }
        if(!code)return;
        if(std::strcmp(phase,"LEFT_FAILED")==0)
            ::InterlockedExchange(&mapping.page->leftFailureHr,
                static_cast<LONG>(failureHr));
        const LONG pos=::InterlockedIncrement(&mapping.page->count);
        if(pos>0&&pos<=kG01StartupCapacity)
            ::InterlockedExchange(&mapping.page->events[pos-1],code);
    }

    char const* G01OwnedHelperExitPhase(bool retry,bool known,
                                       std::uint32_t code) noexcept
    {
        constexpr char const* phases[2][11]={
            {"LEFT_HELPER_EXIT_0","LEFT_HELPER_EXIT_1",
             "LEFT_HELPER_EXIT_2","LEFT_HELPER_EXIT_3",
             "LEFT_HELPER_EXIT_4","LEFT_HELPER_EXIT_5",
             "LEFT_HELPER_EXIT_6","LEFT_HELPER_EXIT_7",
             "LEFT_HELPER_EXIT_NTSTATUS","LEFT_HELPER_EXIT_OTHER",
             "LEFT_HELPER_EXIT_UNKNOWN"},
            {"LEFT_RETRY_HELPER_EXIT_0","LEFT_RETRY_HELPER_EXIT_1",
             "LEFT_RETRY_HELPER_EXIT_2","LEFT_RETRY_HELPER_EXIT_3",
             "LEFT_RETRY_HELPER_EXIT_4","LEFT_RETRY_HELPER_EXIT_5",
             "LEFT_RETRY_HELPER_EXIT_6","LEFT_RETRY_HELPER_EXIT_7",
             "LEFT_RETRY_HELPER_EXIT_NTSTATUS","LEFT_RETRY_HELPER_EXIT_OTHER",
             "LEFT_RETRY_HELPER_EXIT_UNKNOWN"}
        };
        const auto index=!known?10u:code<8?code:
            (code&0xC0000000u)==0xC0000000u?8u:9u;
        return phases[retry?1:0][index];
    }

    constexpr UINT_PTR kDetailColumnCursorSubclassId=0xF1E08;
    constexpr UINT_PTR kDetailColumnInputSubclassId=0xF1E09;

    void SetNameFilterEditorVisible(TextBox const& box,bool show)
    {
        box.Width(show?125:1);box.Height(show?32:1);
        box.Opacity(show?1.0:0.0);
        box.IsHitTestVisible(show);box.IsTabStop(show);
    }

    std::wstring SidebarQuickLinkPath(std::filesystem::path const& home,int target)
    {
        switch(target){
        case 1:return (home/L"Documents").wstring();
        case 2:return (home/L"Downloads").wstring();
        case 4:return (home/L"Desktop").wstring();
        case 5:return (home/L"Pictures").wstring();
        case 6:return (home/L"Music").wstring();
        case 7:return (home/L"Videos").wstring();
        default:return {};
        }
    }

    int SidebarQuickLinkSelection(bool homeVisible,
        std::filesystem::path const& home,std::wstring const& path,
        std::wstring const& parsing)
    {
        if(homeVisible)return 0;
        auto equal=[](std::wstring const& lhs,std::wstring const& rhs){
            return ::CompareStringOrdinal(lhs.c_str(),-1,rhs.c_str(),-1,TRUE)
                ==CSTR_EQUAL;
        };
        if(equal(parsing,L"shell:MyComputerFolder")||
           equal(parsing,L"::{20D04FE0-3AEA-1069-A2D8-08002B30309D}")||
           equal(parsing,L"shell:::{20D04FE0-3AEA-1069-A2D8-08002B30309D}"))
            return 3;
        if(path.empty())return -1;
        for(int target:{1,2,4,5,6,7}){
            if(equal(path,SidebarQuickLinkPath(home,target)))return target;
        }
        return -1;
    }

    std::wstring FriendlyAddress(std::wstring value)
    {
        auto lower=value;
        std::transform(lower.begin(),lower.end(),lower.begin(),
            [](wchar_t c){ return static_cast<wchar_t>(::towlower(c)); });
        // Translate only the virtual root, not real paths or descendants
        // that happen to contain the same identifier.
        if(lower==L"shell:mycomputerfolder" ||
           lower==L"::{20d04fe0-3aea-1069-a2d8-08002b30309d}" ||
           lower==L"shell:::{20d04fe0-3aea-1069-a2d8-08002b30309d}")
            return L"\uB0B4 PC";
        return value;
    }

    std::wstring CompactAddress(std::wstring const& value)
    {
        const auto friendly=FriendlyAddress(value);
        if(friendly!=value || value.rfind(L"shell:",0)==0)return friendly;
        try{
            std::vector<std::wstring> parts;
            for(auto const& part:std::filesystem::path(value)){
                auto text=part.native();
                if(text.empty()||text==L"\\")continue;
                if(text.size()==3&&text[1]==L':'&&text[2]==L'\\')text.resize(2);
                parts.push_back(std::move(text));
            }
            if(parts.empty())return friendly;
            const auto start=parts.size()>3?parts.size()-3:0;
            std::wstring result=start?L"\u2026  >  ":L"";
            for(size_t i=start;i<parts.size();++i){
                if(i!=start)result+=L"  >  ";
                result+=parts[i];
            }
            return result;
        }catch(...){return friendly;}
    }

    std::wstring ResolveFriendlyAddress(std::wstring value)
    {
        // Explorer accepts pasted quoted absolute/UNC paths. Remove exactly
        // one surrounding pair, never modify an interior whitespace or slash.
        auto const first=value.find_first_not_of(L" \t\r\n");
        auto const last=value.find_last_not_of(L" \t\r\n");
        if(first!=std::wstring::npos && last>first &&
           value[first]==L'"' && value[last]==L'"'){
            value=value.substr(first+1,last-first-1);
        }
        if(value==L"\uB0B4 PC")return L"shell:MyComputerFolder";
        return value;
    }

    bool SupportsSortableMetadataDrive(UINT driveType) noexcept
    {
        return driveType==DRIVE_FIXED||driveType==DRIVE_REMOVABLE||
               driveType==DRIVE_REMOTE;
    }

    std::filesystem::path StartFolder()
    {
        int count=0;
        const auto freeArgs=[](wchar_t** value){::LocalFree(value);};
        std::unique_ptr<wchar_t*,decltype(freeArgs)> argv(
            ::CommandLineToArgvW(::GetCommandLineW(),&count),freeArgs);
        if(argv&&count>1&&argv.get()[1][0]&&argv.get()[1][0]!=L'-')
            return std::filesystem::path(argv.get()[1]);
        std::error_code error;
        auto cwd=std::filesystem::current_path(error);
        if(error||cwd.empty())return std::filesystem::path(L"shell:MyComputerFolder");
        return cwd;
    }

}

namespace winrt::FlyExplorer::implementation
{
    // Share the existing opt-in test-owned phase trace with App lifecycle.
    // Do not change WinUI object destruction order or window ownership.
    void TraceG01AppLifecycle(char const* stage) noexcept
    {
        TraceG01OwnedClose(stage);
    }
    bool G01OwnedAppDiagnosticsEnabled() noexcept
    {
        return G01OwnedCloseTraceEnabled();
    }
    void TraceG01AppUnhandledHresult(std::uint32_t code) noexcept
    {
        char phase[40]{};
        const int length=std::snprintf(
            phase,sizeof(phase),"APP_UNHANDLED_HRESULT_%08X",code);
        if(length>0&&length<static_cast<int>(sizeof(phase)))
            TraceG01OwnedClose(phase);
    }

    MainWindow::MainWindow():MainWindow(false){}
    MainWindow::MainWindow(bool detachedSession):mDetachedSession(detachedSession)
    {
        InitializeComponent();
        // Allocate synthetic diagnostic page before starting Shell worker
        // threads. Tracing QueuePath must not pay mapping setup latency.
        TraceG01OwnedStartup("PREINIT");
        // ListViewItem can consume RightTapped for its own selection/menu
        // behavior. The pane's custom menu must also see handled events.
        // Register exactly once, rather than duplicating XAML bindings.
        using Microsoft::UI::Xaml::Input::RightTappedEventHandler;
        for(auto const& files:{LeftFiles(),RightFiles()}){
            files.AddHandler(
                UIElement::RightTappedEvent(),
                winrt::box_value(RightTappedEventHandler{
                    this,&MainWindow::OnFileRightTapped}),
                true);
        }
        using Microsoft::UI::Xaml::Input::PointerEventHandler;
        // Explorer Ctrl+wheel changes the hovered pane's view size. Reuse the
        // existing active-pane view owner so panel and session policy stay intact.
        const auto wheelWeak=get_weak();
        for(int side=0;side<2;++side){
            auto files=side==0?LeftFiles():RightFiles();
            files.AddHandler(
                UIElement::PointerWheelChangedEvent(),
                box_value(PointerEventHandler{[wheelWeak,side](
                    IInspectable const&,
                    Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
                    if((::GetKeyState(VK_CONTROL)&0x8000)==0||
                       (::GetKeyState(VK_SHIFT)&0x8000)!=0||
                       (::GetKeyState(VK_MENU)&0x8000)!=0)return;
                    if(auto ui=wheelWeak.get()){
                        if(ui->mClosing||
                           ui->mFileOperations.pendingConfirmationToken())return;
                        auto view=side==0?ui->LeftFiles():ui->RightFiles();
                        const int delta=args.GetCurrentPoint(view).
                            Properties().MouseWheelDelta();
                        if(!delta)return;
                        if(side!=ui->ActiveWindowTab().model.activePane)
                            ui->ActivatePane(side);
                        if(side!=ui->ActiveWindowTab().model.activePane)return;
                        const int current=static_cast<int>(
                            ui->ActiveWindowTab().fileLists[side].viewMode);
                        const int next=(std::max)(0,(std::min)(5,
                            current+(delta>0?1:-1)));
                        if(next!=current)ui->UpdateView(next);
                        args.Handled(true);
                    }
                }}),true);
        }
        // A file-row ListViewItem can mark Tapped as handled before the
        // pane's XAML Tapped handler observes it. Establish the owning pane on
        // the routed primary pointer press even for handled child events.
        // This does not select files or invoke their commands.
        const auto panePointerOwner=get_weak();
        for(int side=0;side<2;++side){
            auto files=side==0?LeftFiles():RightFiles();
            files.AddHandler(
                UIElement::PointerPressedEvent(),
                winrt::box_value(PointerEventHandler{[panePointerOwner,side](
                    IInspectable const&,
                    Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
                    if(auto ui=panePointerOwner.get()){
                        if(ui->mClosing)return;
                        auto view=side==0?ui->LeftFiles():ui->RightFiles();
                        if(view.Visibility()!=Visibility::Visible)return;
                        if(!args.GetCurrentPoint(view).Properties().IsLeftButtonPressed())
                            return;
                        if(ui->ActiveWindowTab().model.activePane!=side)
                            ui->ActivatePane(side);
                    }
                }}),true);
        }
        RootShell().AddHandler(
            UIElement::PointerPressedEvent(),
            winrt::box_value(PointerEventHandler{
                this,&MainWindow::OnDetailColumnResizePointerPressed}),
            true);
        RootShell().AddHandler(
            UIElement::PointerReleasedEvent(),
            winrt::box_value(PointerEventHandler{
                this,&MainWindow::OnDetailColumnResizePointerReleased}),
            true);
        RootShell().AddHandler(
            UIElement::PointerCaptureLostEvent(),
            winrt::box_value(PointerEventHandler{
                this,&MainWindow::OnDetailColumnResizePointerCaptureLost}),
            true);
        // L08 opt-in only: distinguish routed WinUI mouse movement from the
        // narrow Grid's PointerEntered. This never handles or alters input.
        if(::GetEnvironmentVariableW(
               L"FLYEXPLORER_COLUMN_RESIZE_DIAGNOSTIC",nullptr,0)>0){
            RootShell().AddHandler(
                UIElement::PointerMovedEvent(),
                winrt::box_value(PointerEventHandler{
                    [this](IInspectable const&,
                           Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&){
                        if(mL08RootPointerMoves<99999)
                            ++mL08RootPointerMoves;
                    }}),
                true);
        }
        // M2.6 uses the public WinUI 3 custom-titlebar/backdrop path only.
        // Pane-local folder TabViews remain inside each pane; the titlebar now
        // hosts a separate functional WindowTab workspace strip.
        try{
            ExtendsContentIntoTitleBar(true);
            auto titleHeader=winrt::get_self<
                winrt::FlyExplorer::implementation::ShellHeader>(
                    HeaderView());
            SetTitleBar(titleHeader->DragRegion());
            SystemBackdrop(Microsoft::UI::Xaml::Media::MicaBackdrop{});
        }catch(...){
            // Older/runtime-restricted hosts retain an opaque theme fallback.
            try{
                auto brush=Application::Current().Resources().Lookup(
                    winrt::box_value(L"ApplicationPageBackgroundThemeBrush"))
                    .try_as<Microsoft::UI::Xaml::Media::Brush>();
                if(brush)RootShell().Background(brush);
            }catch(...){ }
        }
        mColumnControlsReady=true;
        InitializeOwnedMetadataSortTest();
        // Each reusable XAML control forwards intent; the window owns the
        // shared native state/settings. Never attach a permanent MFC host.
        const auto nativeWeak=get_weak();
        // AppWindow.Closing runs before XAML input services are dismantled.
        AppWindow().Closing([nativeWeak](
            Microsoft::UI::Windowing::AppWindow const&,
            Microsoft::UI::Windowing::AppWindowClosingEventArgs const&){
            TraceG01OwnedClose("APPWINDOW_CLOSING_ENTER");
            if(auto ui=nativeWeak.get())ui->PrepareXamlForClose();
            TraceG01OwnedClose("APPWINDOW_CLOSING_EXIT");
        });
        Closed([nativeWeak](IInspectable const&,WindowEventArgs const&){
            TraceG01OwnedClose("WINDOW_CLOSED_ENTER");
            if(auto ui=nativeWeak.get())ui->PrepareForClose();
            TraceG01OwnedClose("WINDOW_CLOSED_EXIT");
        });
        // L08: some WinUI hosts never dispatch PointerEntered for the
        // composable Grid, even though root-level resize presses work.
        // A lightweight owned-window hover check sets the native cursor
        // independent of XAML entry events; no global hook or mouse capture.
        HWND cursorHwnd{};
        if(SUCCEEDED(get_strong().as<::IWindowNative>()->get_WindowHandle(
               &cursorHwnd))&&cursorHwnd){
            mDetailColumnHoverHwnd=cursorHwnd;
            // WM_SETCURSOR is the native, synchronous cursor boundary.
            // SetCursor from an idle timer alone can be reset to an arrow on
            // the next mouse message before WinUI raises PointerEntered.
            mDetailColumnHoverSubclassInstalled=
                ::SetWindowSubclass(
                    cursorHwnd,&MainWindow::OnDetailColumnCursorMessage,
                    kDetailColumnCursorSubclassId,
                    reinterpret_cast<DWORD_PTR>(this))!=FALSE;
            auto timer=DispatcherQueue().CreateTimer();
            timer.Interval(std::chrono::milliseconds(40));
            timer.Tick([nativeWeak](auto const&,auto const&){
                if(auto ui=nativeWeak.get();ui&&!ui->mClosing){
                    ++ui->mL08HoverTimerTicks;
                    const bool gripHovered=ui->ApplyDetailColumnHoverCursor();
                    ui->UpdateDetailColumnInputSite(gripHovered);
                    // Only a test-owned opt-in launch publishes UIA diagnostics.
                    if((ui->mL08HoverTimerTicks%4)==0&&
                       ::GetEnvironmentVariableW(
                           L"FLYEXPLORER_COLUMN_RESIZE_DIAGNOSTIC",
                           nullptr,0)>0){
                        try{
                            auto value=std::wstring(L"L08_NATIVE ticks=")+
                                std::to_wstring(ui->mL08HoverTimerTicks)+
                                L" wm="+std::to_wstring(ui->mL08HoverCursorMessages)+
                                L" rootMove="+std::to_wstring(ui->mL08RootPointerMoves)+
                                L" hits="+std::to_wstring(ui->mL08HoverMatches)+
                                L" subclass="+std::to_wstring(
                                    ui->mDetailColumnHoverSubclassInstalled?1:0)+
                                L" siteHook="+std::to_wstring(
                                    ui->mDetailColumnInputSubclassInstalled?1:0)+
                                L" why="+ui->mL08HoverLastReason+
                                L" pos="+std::to_wstring(ui->mL08HoverLastX)+
                                L","+std::to_wstring(ui->mL08HoverLastY)+
                                L" grip="+std::to_wstring(ui->mL08HoverLeftNameX)+
                                L","+std::to_wstring(ui->mL08HoverLeftNameY)+
                                L","+std::to_wstring(ui->mL08HoverLeftNameW)+
                                L","+std::to_wstring(ui->mL08HoverLeftNameH);
                            // Observe the *system* HCURSOR separately from
                            // this UI thread's SetCursor/GetCursor state.
                            // This distinguishes a WinUI child input HWND
                            // from a simple wrong XAML hit rectangle.
                            CURSORINFO info{};
                            info.cbSize=sizeof(info);
                            const bool globalOk=::GetCursorInfo(&info)!=FALSE;
                            const auto sizeWe=::LoadCursorW(nullptr,IDC_SIZEWE);
                            POINT screen{};
                            HWND site{};
                            DWORD sitePid=0;
                            DWORD siteTid=0;
                            if(::GetCursorPos(&screen)){
                                site=::WindowFromPoint(screen);
                                if(site)siteTid=::GetWindowThreadProcessId(
                                    site,&sitePid);
                            }
                            value+=L" os="+std::to_wstring(
                                globalOk&&info.hCursor==sizeWe?1:0)+
                                L" ui="+std::to_wstring(
                                    ::GetCursor()==sizeWe?1:0)+
                                L" site="+std::to_wstring(
                                    site==ui->mDetailColumnHoverHwnd?1:0)+
                                L" child="+std::to_wstring(
                                    site&&::IsChild(ui->mDetailColumnHoverHwnd,site)?1:0)+
                                L" sameThread="+std::to_wstring(
                                    siteTid==::GetCurrentThreadId()?1:0)+
                                L" ownProc="+std::to_wstring(
                                    sitePid==::GetCurrentProcessId()?1:0);
                            ui->StatusText().Text(winrt::hstring(value));
                        }catch(...){}
                    }
                }
            });
            mDetailColumnHoverTimer=timer;
            timer.Start();
        }
        auto titleHeader=winrt::get_self<
            winrt::FlyExplorer::implementation::ShellHeader>(HeaderView());
        titleHeader->SetWindowTabCallbacks(
            [nativeWeak]{if(auto ui=nativeWeak.get()){
                ui->CreateWindowTab(L"shell:MyComputerFolder");
            }},
            [nativeWeak](int index){if(auto ui=nativeWeak.get()){
                struct Reset final{bool& flag;~Reset(){flag=false;}};
                ui->mSuppressWindowTabRefresh=true;
                Reset reset{ui->mSuppressWindowTabRefresh};
                ui->ActivateWindowTab(static_cast<size_t>(index));
            }},
            [nativeWeak](std::uint64_t identity){if(auto ui=nativeWeak.get()){
                if(ui->mClosing)return;
                auto const& states=ui->mWorkspace.states();
                auto found=std::find_if(states.begin(),states.end(),
                    [identity](auto const& state){return state.identity==identity;});
                if(found==states.end())return;
                if(ui->mWorkspace.count()==1){ui->PrepareXamlForClose();ui->Close();return;}
                ui->CloseWindowTab(static_cast<size_t>(std::distance(states.begin(),found)));
            }});
        // TextBox may mark Down handled before the normal bubbling KeyDown
        // event reaches app code. Register once for handled routed input;
        // do not intercept ordinary caret navigation without candidates.
        AddressBox().AddHandler(
            UIElement::KeyDownEvent(),
            winrt::box_value(Microsoft::UI::Xaml::Input::KeyEventHandler{
                [nativeWeak](IInspectable const&,
                    Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const& args){
                    if(auto ui=nativeWeak.get()){
                        if(ui->mClosing)return;
                        const auto key=args.Key();
                        if(key==Windows::System::VirtualKey::Down){
                            if((::GetKeyState(VK_CONTROL)&0x8000)!=0||
                               (::GetKeyState(VK_SHIFT)&0x8000)!=0||
                               (::GetKeyState(VK_MENU)&0x8000)!=0||
                               ui->AddressBox().Opacity()<0.5||
                               ui->AddressSuggestionPanel().Visibility()!=Visibility::Visible)
                                return;
                            ui->OnAddressKeyDown(nullptr,args);
                        }else if(!args.Handled()&&
                            (key==Windows::System::VirtualKey::Enter||
                             key==Windows::System::VirtualKey::Escape)){
                            // Preserve handled IME composition Enter semantics.
                            ui->OnAddressKeyDown(nullptr,args);
                        }
                    }
                }}),true);
        RootShell().PreviewKeyDown(
            Microsoft::UI::Xaml::Input::KeyEventHandler(
            [nativeWeak](IInspectable const&,
                Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const& args){
                // A file confirmation owns input until its token settles.
                // Leave the event unhandled for the dialog's Enter/Escape/Tab.
                if(auto ui=nativeWeak.get(); !ui||
                   ui->mFileOperations.pendingConfirmationToken())return;
                // If a dialog event reaches the window root, leave it local.
                for(auto node=args.OriginalSource().try_as<DependencyObject>();node;
                    node=Microsoft::UI::Xaml::Media::VisualTreeHelper::GetParent(node)){
                    if(node.try_as<ContentDialog>())return;
                }
                const bool control=(::GetKeyState(VK_CONTROL)&0x8000)!=0;
                const bool shift=(::GetKeyState(VK_SHIFT)&0x8000)!=0;
                const bool alt=(::GetKeyState(VK_MENU)&0x8000)!=0;
                const auto key=args.Key();
                // The native TabView may focus its inner CloseButton.
                // Match the focused element's owning folder TabViewItem
                // before interpreting plain arrows; never redirect Enter or
                // capture keyboard input from other controls or tab strips.
                if(!control&&!shift&&!alt&&!args.Handled()&&
                   (key==Windows::System::VirtualKey::Left||
                    key==Windows::System::VirtualKey::Right)){
                    if(auto ui=nativeWeak.get();ui&&!ui->mClosing){
                        auto node=Microsoft::UI::Xaml::Input::FocusManager::
                            GetFocusedElement(ui->RootShell().XamlRoot())
                                .try_as<DependencyObject>();
                        TabViewItem focused{nullptr};
                        for(int depth=0;node&&depth<32;++depth){
                            if(auto tab=node.try_as<TabViewItem>()){
                                focused=tab;
                                break;
                            }
                            node=Microsoft::UI::Xaml::Media::VisualTreeHelper::
                                GetParent(node);
                        }
                        if(focused){
                            for(int side=0;side<2;++side){
                                if(side==1&&!ui->ActiveWindowTab().model.split)
                                    continue;
                                auto strip=side==0?ui->LeftTabs():ui->RightTabs();
                                const auto items=strip.TabItems();
                                const auto count=items.Size();
                                for(uint32_t tab=0;tab<count;++tab){
                                    if(items.GetAt(tab).as<TabViewItem>()!=focused)
                                        continue;
                                    const auto next=static_cast<int32_t>(tab)+
                                        (key==Windows::System::VirtualKey::Left?-1:1);
                                    if(next>=0&&next<static_cast<int32_t>(count)){
                                        const auto target=items.GetAt(
                                            static_cast<uint32_t>(next))
                                                .as<TabViewItem>();
                                        (void)target.Focus(FocusState::Keyboard);
                                    }
                                    args.Handled(true);
                                    return;
                                }
                            }
                        }
                    }
                }
                const bool addressAlias=!control&&!shift&&
                    ((!alt&&key==Windows::System::VirtualKey::F4)||
                     (alt&&key==Windows::System::VirtualKey::D));
                const bool searchAlias=!control&&!shift&&!alt&&
                    key==Windows::System::VirtualKey::F3;
                const bool refreshAlias=!shift&&!alt&&
                    ((!control&&key==Windows::System::VirtualKey::F5)||
                     (control&&key==Windows::System::VirtualKey::R));
                const bool previewAlias=alt&&!control&&!shift&&
                    key==Windows::System::VirtualKey::P;
                const bool detailsAlias=alt&&!control&&shift&&
                    key==Windows::System::VirtualKey::P;
                const bool windowAlias=!control&&!shift&&!alt&&
                    key==Windows::System::VirtualKey::F11;
                int windowTabShortcut=-1;
                if(control&&!shift&&!alt&&
                   key>=Windows::System::VirtualKey::Number1&&
                   key<=Windows::System::VirtualKey::Number9)
                    windowTabShortcut=static_cast<int>(key)-
                        static_cast<int>(Windows::System::VirtualKey::Number1);
                // Explorer's supported view keys reuse the menu's pane-local
                // owner. Tiles and Content have their own layouts, not icon zoom steps.
                int viewShortcut=-1;
                if(control&&shift&&!alt){
                    switch(key){
                    case Windows::System::VirtualKey::Number1:
                        viewShortcut=static_cast<int>(FileViewMode::ExtraLargeIcons);break;
                    case Windows::System::VirtualKey::Number2:
                        viewShortcut=static_cast<int>(FileViewMode::LargeIcons);break;
                    case Windows::System::VirtualKey::Number3:
                        viewShortcut=static_cast<int>(FileViewMode::MediumIcons);break;
                    case Windows::System::VirtualKey::Number4:
                        viewShortcut=static_cast<int>(FileViewMode::SmallIcons);break;
                    case Windows::System::VirtualKey::Number5:
                        viewShortcut=static_cast<int>(FileViewMode::List);break;
                    case Windows::System::VirtualKey::Number6:
                        viewShortcut=static_cast<int>(FileViewMode::Details);break;
                    case Windows::System::VirtualKey::Number7:
                        viewShortcut=static_cast<int>(FileViewMode::Tiles);break;
                    case Windows::System::VirtualKey::Number8:
                        viewShortcut=static_cast<int>(FileViewMode::Content);break;
                    default:break;
                    }
                }
                if(addressAlias||searchAlias||refreshAlias||viewShortcut>=0||previewAlias||windowAlias||windowTabShortcut>=0||detailsAlias){
                    auto ui=nativeWeak.get();
                    if(!ui||ui->mClosing)return;
                    // Keep modal/menu/combo input and inline file-name edits
                    // local. Address/search editors may use focus aliases;
                    // Refresh/view/panel/window changes stay out of text editors.
                    auto node=args.OriginalSource().try_as<DependencyObject>();
                    while(node){
                        if(node.try_as<PasswordBox>()||
                           node.try_as<RichEditBox>()||
                           node.try_as<ComboBox>()||
                           node.try_as<AutoSuggestBox>()||
                           node.try_as<MenuFlyoutPresenter>()||
                           node.try_as<ContentDialog>())return;
                        if(auto box=node.try_as<TextBox>();box&&
                           (refreshAlias||viewShortcut>=0||previewAlias||windowAlias||windowTabShortcut>=0||detailsAlias||
                            (box!=ui->AddressBox()&&box!=ui->QuickSearchBox())))
                            return;
                        node=Microsoft::UI::Xaml::Media::VisualTreeHelper::
                            GetParent(node);
                    }
                    if(addressAlias){
                        ui->OnAddressDisplayClicked(nullptr,nullptr);
                        args.Handled(true);
                        return;
                    }
                    if(searchAlias){
                        auto search=ui->QuickSearchBox();
                        search.Focus(Microsoft::UI::Xaml::FocusState::Keyboard);
                        search.SelectAll();
                        args.Handled(true);
                        return;
                    }
                    if(viewShortcut>=0){
                        ui->UpdateView(viewShortcut);
                        args.Handled(true);
                        return;
                    }
                    if(windowTabShortcut>=0){
                        // Match Ctrl+T/Tab's top-level workspace owner. Missing
                        // numbers and repeated selection never create tabs.
                        const auto index=static_cast<std::size_t>(windowTabShortcut);
                        if(index<ui->mWorkspace.count()&&
                           index!=ui->mWorkspace.activeIndex()&&
                           ui->ActivateWindowTab(index))ui->RefreshWindowTabs();
                        args.Handled(true);
                        return;
                    }
                    if(windowAlias){
                        using namespace Microsoft::UI::Windowing;
                        try{
                            auto presenter=ui->AppWindow().Presenter().
                                try_as<OverlappedPresenter>();
                            if(!presenter)return;
                            // One physical press, one transition. Never replace
                            // a FullScreen/CompactOverlay presenter to implement F11.
                            if(!args.KeyStatus().WasKeyDown){
                                if(presenter.State()==OverlappedPresenterState::Maximized)
                                    presenter.Restore();
                                else if(presenter.State()==OverlappedPresenterState::Restored&&
                                        presenter.IsMaximizable())
                                    presenter.Maximize();
                                else return;
                            }
                        }catch(winrt::hresult_error const&){
                            ui->StatusText().Text(L"창 크기를 변경할 수 없습니다.");
                        }
                        args.Handled(true);
                        return;
                    }
                    if(detailsAlias){
                        // Explorer's Alt+Shift+P toggles the Details pane. Keep
                        // file reading opt-in and do not redirect keyboard focus.
                        if(!args.KeyStatus().WasKeyDown)
                            ui->OnToggleFileInfoPane(nullptr,nullptr);
                        args.Handled(true);
                        return;
                    }
                    if(previewAlias){
                        // Reuse the shared Details/Preview pane and its existing
                        // opt-in/cancellation rules; do not enable file reading.
                        ui->OnToggleFileInfoPane(nullptr,nullptr);
                        // Toggling can recreate the focused file row and expand
                        // a previously collapsed preview subtree. Finish this
                        // one command's layout before assigning keyboard focus.
                        ui->RootShell().UpdateLayout();
                        if(ui->ActiveWindowTab().fileInfoPaneVisible){
                            ui->OnRevealTextPreview(nullptr,nullptr);
                        }else{
                            const int side=ui->ActiveWindowTab().model.activePane;
                            auto view=side==0?ui->LeftFiles():ui->RightFiles();
                            view.Focus(Microsoft::UI::Xaml::FocusState::Keyboard);
                        }
                        args.Handled(true);
                        return;
                    }
                }
                // Closed set of Ctrl-only non-mutating focus shortcuts.
                // File operations and F5/F6 keep their fixed bindings.
                if(control&&!shift&&!alt){
                    if(auto ui=nativeWeak.get()){
                        constexpr Windows::System::VirtualKey choices[]{
                            Windows::System::VirtualKey::L,
                            Windows::System::VirtualKey::E,
                            Windows::System::VirtualKey::F,
                            Windows::System::VirtualKey::K,
                            Windows::System::VirtualKey::G,
                            Windows::System::VirtualKey::J,
                        };
                        static_assert(std::size(choices)==
                            fxfile::uisettings::kFocusShortcutCount);
                        auto const& pref=ui->mPreferencesCoordinator.current();
                        if(key==choices[pref.addressShortcut]){
                            ui->OnAddressDisplayClicked(nullptr,nullptr);
                            args.Handled(true);
                            return;
                        }
                        if(key==choices[pref.searchShortcut]){
                            auto search=ui->QuickSearchBox();
                            search.Focus(
                                Microsoft::UI::Xaml::FocusState::Keyboard);
                            search.SelectAll();
                            args.Handled(true);
                            return;
                        }
                    }
                }
                // Explorer navigation keys target the active pane only.
                // Do not consume Alt+arrows while an editor, menu or dialog
                // owns the key route; their local keyboard behavior wins.
                if(alt&&!control&&!shift&&
                   (key==Windows::System::VirtualKey::Left||
                    key==Windows::System::VirtualKey::Right||
                    key==Windows::System::VirtualKey::Up)){
                    auto node=args.OriginalSource().try_as<DependencyObject>();
                    while(node){
                        if(node.try_as<TextBox>()||
                           node.try_as<PasswordBox>()||
                           node.try_as<RichEditBox>()||
                           node.try_as<ComboBox>()||
                           node.try_as<AutoSuggestBox>()||
                           node.try_as<MenuFlyoutPresenter>()||
                           node.try_as<ContentDialog>())
                            return;
                        node=Microsoft::UI::Xaml::Media::VisualTreeHelper::
                            GetParent(node);
                    }
                    if(auto ui=nativeWeak.get()){
                        if(key==Windows::System::VirtualKey::Left)
                            ui->OnBackClicked(nullptr,nullptr);
                        else if(key==Windows::System::VirtualKey::Right)
                            ui->OnForwardClicked(nullptr,nullptr);
                        else
                            ui->OnUpClicked(nullptr,nullptr);
                        args.Handled(true);
                    }
                    return;
                }
                if(refreshAlias){
                    if(auto ui=nativeWeak.get()){
                        const int side=ui->ActiveWindowTab().model.activePane;
                        auto const& pane=ui->ActiveWindowTab().model.panes[side];
                        // A refresh of the previously committed folder must
                        // not supersede navigation awaiting its native result.
                        if(pane.active>=pane.tabs.size()||
                           pane.active>=pane.pending.size()||
                           pane.pending[pane.active]){
                            args.Handled(true);
                            return;
                        }
                        auto const& current=pane.tabs[pane.active].snapshot();
                        if(current.folder.valid()){
                            ui->QueuePidl(side,
                                fxfile::shellnav::Location(current.folder),
                                fxfile::shellnav::NavigationAction::Refresh);
                        }else{
                            ui->StatusText().Text(
                                L"현재 위치를 새로 고칠 수 없습니다.");
                        }
                        args.Handled(true);
                    }
                    return;
                }
                if(!control&&!shift&&!alt&&
                   key==Windows::System::VirtualKey::F6){
                    if(auto ui=nativeWeak.get()){
                        auto const& model=ui->ActiveWindowTab().model;
                        if(model.split){
                            // One pane switch per physical F6 press. A held
                            // key must not toggle focus back and forth.
                            if(args.KeyStatus().WasKeyDown){
                                args.Handled(true);
                                return;
                            }
                            const int other=1-model.activePane;
                            ui->ActivatePane(other);
                            auto otherView=other==0?
                                ui->LeftFiles():ui->RightFiles();
                            const bool focused=otherView.Focus(
                                Microsoft::UI::Xaml::FocusState::Keyboard);
                            ui->StatusText().Text(
                                focused?
                                    (other==0?
                                        L"왼쪽 창으로 포커스를 이동했습니다.":
                                        L"오른쪽 창으로 포커스를 이동했습니다."):
                                    L"선택한 패널의 파일 목록에 포커스를 이동할 수 없습니다.");
                            args.Handled(true);
                        }
                    }
                    return;
                }
                const bool createFolderShortcut=
                    !alt&&control&&shift&&key==Windows::System::VirtualKey::N;
                if(createFolderShortcut){
                    if(auto ui=nativeWeak.get()){
                        ui->BeginFileNameCommand(
                            fxfile::filecommand::Kind::CreateFolder);
                        args.Handled(true);
                    }
                    return;
                }
                if(!control)return;
                if(key!=Windows::System::VirtualKey::T&&
                   key!=Windows::System::VirtualKey::W&&
                   key!=Windows::System::VirtualKey::Tab)return;
                if(auto ui=nativeWeak.get()){
                    if(key==Windows::System::VirtualKey::T){
                        if(ui->CreateWindowTab(L"shell:MyComputerFolder"))ui->RefreshWindowTabs();
                    }else if(key==Windows::System::VirtualKey::W){
                        if(ui->mWorkspace.count()==1){ui->PrepareXamlForClose();ui->Close();}
                        else if(ui->CloseWindowTab(ui->mWorkspace.activeIndex()))ui->RefreshWindowTabs();
                    }else if(ui->mWorkspace.count()>1){
                        const auto count=ui->mWorkspace.count();
                        const auto active=ui->mWorkspace.activeIndex();
                        const auto next=shift?(active+count-1)%count:
                            (active+1)%count;
                        if(ui->ActivateWindowTab(next))ui->RefreshWindowTabs();
                    }
                    args.Handled(true);
                }
            }));
        RefreshWindowTabs();
        winrt::get_self<winrt::FlyExplorer::implementation::NavigationSidebar>(
            SidebarView())->SetNavigateCallback([nativeWeak](int target){
            if(auto ui=nativeWeak.get()){
                if(target==0)ui->ShowHomeOverview();
                else if(target==3)ui->OpenFolder(L"shell:MyComputerFolder");
                else ui->OpenFolder(SidebarQuickLinkPath(ui->HomePath(),target));
            }
        });
        winrt::get_self<winrt::FlyExplorer::implementation::NavigationSidebar>(
            SidebarView())->SetTreeCallbacks(
            [nativeWeak](){
                winrt::FlyExplorer::implementation::NavigationSidebar::TreeContext ctx;
                if(auto ui=nativeWeak.get()){
                    auto const& model=ui->ActiveWindowTab().model;
                    const int side=model.activePane;
                    if(side<0||side>1||(side==1&&!model.split))return ctx;
                    auto const& pane=model.panes[side];
                    if(pane.active>=pane.routeIds.size()||
                       pane.active>=pane.filesystemPaths.size())return ctx;
                    ctx={pane.filesystemPaths[pane.active],side,pane.active,
                         pane.routeIds[pane.active]};
                }
                return ctx;
            },
            [nativeWeak](std::wstring const& path){
                if(auto ui=nativeWeak.get())ui->OpenFolder(path);
            });
        winrt::get_self<winrt::FlyExplorer::implementation::NavigationSidebar>(
            SidebarView())->SetQuickLinkSelectionCallback([nativeWeak]{
                if(auto ui=nativeWeak.get()){
                    const bool home=ui->HomeOverviewPanel().Visibility()==Visibility::Visible;
                    auto const& model=ui->ActiveWindowTab().model;
                    auto const& pane=model.panes[model.activePane];
                    if(pane.active<pane.filesystemPaths.size()&&
                       pane.active<pane.tabs.size())
                        return SidebarQuickLinkSelection(
                            home,ui->HomePath(),pane.filesystemPaths[pane.active],
                            pane.tabs[pane.active].snapshot().parsingName);
                }
                return -1;
            });
        // Home is a view rather than a committed Shell folder. Its visibility
        // also changes when another feature opens without a navigation.
        HomeOverviewPanel().RegisterPropertyChangedCallback(
            UIElement::VisibilityProperty(),[nativeWeak](auto const&,auto const&){
                if(auto ui=nativeWeak.get();ui&&!ui->mClosing)
                    winrt::get_self<winrt::FlyExplorer::implementation::NavigationSidebar>(
                        ui->SidebarView())->SyncQuickLinkSelection();
            });
        mPreferencesCoordinator.load();
        AddressShortcutBox().SelectedIndex(
            mPreferencesCoordinator.current().addressShortcut);
        SearchShortcutBox().SelectedIndex(
            mPreferencesCoordinator.current().searchShortcut);
        InitializeBookmarks();
        InitializeFilterRules();
        InitializeSearchPresets();
        auto const& preferences=mPreferencesCoordinator.current();
        const auto initialView=(std::clamp)(preferences.defaultViewMode,0,7);
        for(auto& state:ActiveWindowTab().fileLists)state.viewMode=static_cast<FileViewMode>(initialView);
        winrt::get_self<winrt::FlyExplorer::implementation::ShellHeader>(
            HeaderView())->RestoreTheme(static_cast<int>(preferences.theme));
        RootShell().RequestedTheme(
            preferences.theme==fxfile::uisettings::Theme::Dark?
                ElementTheme::Dark:
            preferences.theme==fxfile::uisettings::Theme::Light?
                ElementTheme::Light:ElementTheme::Default);
        RootShell().ActualThemeChanged([nativeWeak](
            FrameworkElement const&,IInspectable const&){
            if(auto ui=nativeWeak.get())ui->UpdateCaptionButtonTheme();
        });
        UpdateCaptionButtonTheme();
        winrt::get_self<winrt::FlyExplorer::implementation::ShellHeader>(
            HeaderView())->SetThemeCallback([nativeWeak](int selection){
                if(auto ui=nativeWeak.get())ui->ApplyThemeChoice(selection);
            });
        // Newly extracted real file toolbar and status footer share
        // the M2.0 native command model; callbacks hold only weak UI refs.
        fileBar()->SetAction([nativeWeak](int command){
            if(auto ui=nativeWeak.get()){
                if(command==0)ui->BeginFileNameCommand(
                    fxfile::filecommand::Kind::CreateFolder);
                else if(command==1)ui->BeginFileNameCommand(
                    fxfile::filecommand::Kind::RenameSelected);
                else if(command==2)ui->RunTransfer(
                    fxfile::shelltransfer::Kind::Copy);
                else if(command==3)ui->RunTransfer(
                    fxfile::shelltransfer::Kind::Move);
                else if(command==4)ui->RunTransfer(
                    fxfile::shelltransfer::Kind::Recycle);
                else if(command==5 && ui->mFileOperations.cancellable())
                    ui->mFileOperations.cancel();
                else if(command==6)
                    ui->CopySelectedToWindowsClipboard(ui->ActiveWindowTab().model.activePane,true);
                else if(command==7)
                    ui->CopySelectedToWindowsClipboard(ui->ActiveWindowTab().model.activePane,false);
                else if(command==8)
                    ui->PasteFromWindowsClipboard();
                else if(command==9)ui->ExecuteFileCommand(
                    fxfile::filecommand::Kind::CreateFolder);
                else if(command==10)ui->ExecuteFileCommand(
                    fxfile::filecommand::Kind::RenameSelected);
                else if(command==16)ui->ExecuteFileCommand(
                    fxfile::filecommand::Kind::CreateTextFile);
                else if(command==17)ui->BeginFileNameCommand(
                    fxfile::filecommand::Kind::CreateTextFile);
                else if(command==18)ui->ChangeFileSelection(false);
                else if(command==19)ui->ChangeFileSelection(true);
                else if(command==20)ui->ExecuteFileCommand(
                    fxfile::filecommand::Kind::CreateMarkdownFile);
                else if(command==21)ui->BeginFileNameCommand(
                    fxfile::filecommand::Kind::CreateMarkdownFile);
                else if(command==22)ui->ExecuteFileCommand(
                    fxfile::filecommand::Kind::CreateShortcut);
                else if(command==23&&!ui->mFileOperations.busy()&&
                        !ui->mFileOperations.pendingConfirmationToken())
                    ui->OnToggleFileInfoPane(nullptr,nullptr);
                else if(command==24)ui->ExecuteFileCommand(
                    fxfile::filecommand::Kind::CreateCsvFile);
                else if(command==25)ui->BeginFileNameCommand(
                    fxfile::filecommand::Kind::CreateCsvFile);
                else if(command>=11&&command<=13){
                    const int theme=command-11;
                    ui->ApplyThemeChoice(theme);
                    winrt::get_self<winrt::FlyExplorer::implementation::ShellHeader>(
                        ui->HeaderView())->RestoreTheme(theme);
                }
                else if(command==14)ui->ToggleNameFilter(0);
                else if(command==15)ui->ToggleNameFilter(1);
            }
        });
        // A deferred Details command must never target a different WindowTab.
        fileBar()->SetFileInfoPaneContext([nativeWeak]()->std::optional<std::uint64_t>{
            if(auto ui=nativeWeak.get()){
                if(!ui->mClosing)return ui->ActiveWindowTab().identity;
            }
            return std::nullopt;
        });
        using ViewMenuContext=winrt::FlyExplorer::implementation::FileToolbar::ViewMenuContext;
        fileBar()->SetViewMenuContext([nativeWeak]()->std::optional<ViewMenuContext>{
            if(auto ui=nativeWeak.get();ui&&!ui->mClosing){
                auto const& window=ui->ActiveWindowTab();
                const int side=window.model.activePane;
                if(side<0||side>1||(side==1&&!window.model.split))return std::nullopt;
                auto const& pane=window.model.panes[side];
                const auto tab=pane.active;
                if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||
                   tab>=pane.pending.size()||!pane.routeIds[tab]||pane.pending[tab])
                    return std::nullopt;
                auto const& folder=pane.tabs[tab].snapshot().parsingName;
                if(!folder.empty())
                    return ViewMenuContext{window.identity,pane.routeIds[tab],side,folder};
            }
            return std::nullopt;
        });
        fileBar()->SetSort([nativeWeak](int index){
            if(auto ui=nativeWeak.get())ui->UpdateSort(index);
        });
        fileBar()->SetView([nativeWeak](int index){
            if(auto ui=nativeWeak.get())ui->UpdateView(index);
        });
        fileBar()->SetViewIndex(initialView);
        fileBar()->SetFolderViewAction([nativeWeak](bool remember){
            if(auto ui=nativeWeak.get())ui->RememberCurrentFolderView(remember);
        });
        fileBar()->SetListDisplay([nativeWeak](int option){
            if(auto ui=nativeWeak.get())ui->ToggleListDisplay(option);
        });
        fileBar()->SetListDisplayState(false,false,true,false);
        fileBar()->SetGroup([nativeWeak](int mode){
            if(auto ui=nativeWeak.get())ui->ToggleGroupMode(mode);
        });
        fileBar()->SetGroupState(0);
        const auto dispatch=DispatcherQueue();
        const auto weak=get_weak();
        // The worker owns NO MainWindow/WinRT UI object. Cross-apartment
        // notifications carry only owned native value snapshots/PIDLs and
        // enter the XAML thread through its actual DispatcherQueue.
        mShellNavigation=std::make_unique<fxfile::previewnav::ShellNavigationController>(
            [weak,dispatch](fxfile::shellnav::IsolatedResult answer) {
                TraceG01OwnedStartup("RESULT_CALLBACK");
                auto envelope=std::make_shared<fxfile::shellnav::IsolatedResult>(
                    std::move(answer));
                const bool queued=dispatch.TryEnqueue([weak,envelope] {
                    if(auto ui=weak.get();ui&&!ui->mClosing){
                        auto deferred=ui->mShellNavigation->takeDeferredWatchChange(
                            ui->ActiveWindowTab().model,envelope->route,envelope->request);
                        ui->OnNativeResult(std::move(*envelope));
                        // Normal presentation or restore may have queued more work.
                        if(!ui->mClosing&&deferred.route&&
                           !ui->mWorkspaceRestore.active(deferred.side)){
                            auto& model=ui->ActiveWindowTab().model;
                            const auto request=ui->mShellNavigation->replayDeferredWatchChange(
                                model,deferred);
                            if(request&&deferred.side==model.activePane){
                                ui->mNavigationLoadingRequest=request;
                                ui->UpdateNavigationChrome();
                                ui->StatusText().Text(L"폴더를 불러오는 중입니다.");
                            }
                        }
                    }
                });
                TraceG01OwnedStartup(queued?
                    "RESULT_ENQUEUE_OK":"RESULT_ENQUEUE_REJECTED");
            },
            [weak,dispatch](std::uint64_t route,std::uint64_t token) {
                dispatch.TryEnqueue([weak,route,token] {
                    if(auto ui=weak.get();ui&&!ui->mClosing)
                        ui->OnNativeChange(route,token);
                });
            });
        // Exact sibling of THIS preview binary, never a PATH lookup or
        // arbitrary installed product/Explorer process.
        wchar_t module[32768]{};
        const DWORD chars=::GetModuleFileNameW(nullptr,module,
             static_cast<DWORD>(std::size(module)));
        if(!chars || chars>=std::size(module))
            throw winrt::hresult_error(E_FAIL,L"현재 실행 파일 경로를 확인할 수 없습니다.");
        std::wstring helper(module,chars);
        const auto last=helper.find_last_of(L"\\/");
        if(last==std::wstring::npos)
            throw winrt::hresult_error(E_FAIL,L"현재 실행 파일 경로가 올바르지 않습니다.");
        helper.resize(last+1);
        helper+=L"FlyShellIsolationHelper.exe";
        using StartFailure=fxfile::previewnav::ShellNavigationController::StartFailure;
        const auto startFailure=mShellNavigation->start(std::move(helper));
        if(startFailure==StartFailure::Supervisor)
            throw winrt::hresult_error(E_FAIL,L"독립 Shell 작업자를 시작할 수 없습니다.");
        if(startFailure==StartFailure::DirectoryWatcher)
            throw winrt::hresult_error(E_FAIL,L"독립 파일 변경 감시를 시작할 수 없습니다.");
        if(startFailure==StartFailure::ShellNamespaceWatcher)
            throw winrt::hresult_error(E_FAIL,L"Shell 폴더 변경 감시를 시작할 수 없습니다.");
        if(mDetachedSession){
            // A provisional child is not activated and never restores the
            // process command line or the primary window's saved session.
            SaveSessionButton().IsEnabled(false);
            RestoreSessionButton().IsEnabled(false);
            ClearSessionButton().IsEnabled(false);
            return;
        }
        const auto initial=StartFolder().native();
        bool testLeftDelay=false;
        bool testLeftComDelay=false;
#if defined(_DEBUG)
        wchar_t notifyFlag[8]{};
        if(::GetEnvironmentVariableW(
             L"FLY_M18_OWNED_SHELL_NOTIFY",notifyFlag,8)==3 &&
             !wcscmp(notifyFlag,L"YES")){
            int argc=0;
            auto argv=::CommandLineToArgvW(::GetCommandLineW(),&argc);
            if(argv){
                for(int i=2;i<argc;++i)
                    if(!wcscmp(argv[i],L"--m18-owned-shell-notification"))
                        mOwnedShellNotifyTest=true;
                ::LocalFree(argv);
            }
        }
#endif
#if defined(_DEBUG)
        // Only a user-owned isolated test process explicitly opting in
        // can inject a synthetic slow helper. No UI path string triggers it.
        wchar_t ownedFlag[8]{};
        if(::GetEnvironmentVariableW(
             L"FLY_M16_OWNED_TEST_ONLY",ownedFlag,8)==3 &&
             !wcscmp(ownedFlag,L"YES")){
            int argc=0;
            auto argv=::CommandLineToArgvW(::GetCommandLineW(),&argc);
            if(argv){
                for(int i=2;i<argc;++i)
                    if(!wcscmp(argv[i],L"--m17-test-left-helper-hang"))
                        testLeftDelay=true;
                ::LocalFree(argv);
            }
        }
        wchar_t comFlag[8]{};
        if(::GetEnvironmentVariableW(
             L"FLY_M18_OWNED_COM_TEST_ONLY",comFlag,8)==3 &&
             !wcscmp(comFlag,L"YES")){
            int argc=0;
            auto argv=::CommandLineToArgvW(::GetCommandLineW(),&argc);
            if(argv){
                for(int i=2;i<argc;++i) {
                    if(!wcscmp(argv[i],L"--m18-test-left-com-hang"))
                        testLeftComDelay=true;
                    if(!wcscmp(argv[i],L"--m18-test-exhaust-com-on-virtual"))
                        mOwnedComExhaustOnVirtual=true;
                }
                ::LocalFree(argv);
            }
        }
#endif
        for(int side=0;side!=2;++side) {
            auto& pane=ActiveWindowTab().model.panes[side];
#if defined(_DEBUG)
            if(side==0 && testLeftDelay){
                mShellNavigation->submitOwnedTestDelay(
                    ActiveWindowTab().model,0,0,initial,true);
                continue;
            }
            if(side==0 && testLeftComDelay){
                mShellNavigation->submitOwnedComDelay(
                    ActiveWindowTab().model,0,0,initial,false,true);
                continue;
            }
#endif
            QueuePath(side,initial);
        }
        const bool nativeCoreLinked =
            fxfile::fileop::execute(nullptr)==ERROR_INVALID_PARAMETER;
        Refresh(nativeCoreLinked?
            L"독립 Shell 탐색 준비 중 · 파일 작업은 명시적 요청만 처리합니다.":
            L"기본 파일 작업 엔진을 연결하지 못했습니다.");
        InitializeM19();
        InitializePrivateSession();
        InitializeOwnedNetworkVisualCaptureTest();
        InitializeOwnedShellProviderVisualCaptureTest();
        InitializeOwnedSearchVisualCaptureTest();
        InitializeOwnedF05VisualCaptureTest();
    }
    void MainWindow::InitializeOwnedF05VisualCaptureTest()
    {
        wchar_t value[32768]{};
        const DWORD used=::GetEnvironmentVariableW(
            L"FLY_F05_OWNED_XAML_VISUAL_DIR",value,
            static_cast<DWORD>(std::size(value)));
        if(!used||used>=std::size(value))return;
        std::wstring directory(value,used);
        // Reject arbitrary paths: the GUI harness owns the ignored evidence
        // directory. Never read/write personal folders for this test hook.
        if(directory.find(L"\\logs\\f05-visual-modes\\")==std::wstring::npos ||
           directory.find(L"..")!=std::wstring::npos)return;
        mOwnedF05VisualCaptureDirectory=std::move(directory);
        ScheduleOwnedF05VisualCapture(L"before");

        // Only the synthetic GUI fixture may request a group-state
        // screenshot without physical keyboard/menu input. It does not
        // replace the independently accepted real input/output GUI test.
        wchar_t modeValue[16]{};
        const DWORD modeLength=::GetEnvironmentVariableW(
            L"FLY_F05_OWNED_XAML_VISUAL_GROUP_MODE",modeValue,
            static_cast<DWORD>(std::size(modeValue)));
        if(!modeLength||modeLength>=std::size(modeValue))return;
        std::wstring_view mode(modeValue,modeLength);
        const int choice=mode==L"type"?1:mode==L"name"?2:
                         mode==L"size"?3:mode==L"month"?4:0;
        if(!choice)return;
        auto timer=DispatcherQueue().CreateTimer();
        mOwnedF05VisualGroupTimer=timer;
        timer.Interval(std::chrono::milliseconds(1200));
        timer.IsRepeating(true);
        auto weak=get_weak();
        timer.Tick([weak,choice,remaining=15](auto const& sender,
                                             auto const&) mutable{
            auto ui=weak.get();
            if(!ui){sender.Stop();return;}
            if(ui->mClosing||--remaining<=0){
                sender.Stop();
                ui->mOwnedF05VisualGroupTimer=nullptr;
                return;
            }
            // Wait for exactly the six test-owned names and their
            // complete resident metadata; never mutate a real folder.
            if(ui->mPopulatingFileLists)return;
            auto& tab=ui->ActiveWindowTab();
            if(tab.model.activePane!=0)return;
            const auto& pane=tab.model.panes[0];
            if(pane.tabs.empty()||pane.active>=pane.tabs.size())return;
            const auto& snapshot=pane.tabs[pane.active].snapshot();
            const auto& path=snapshot.parsingName;
            if(path.find(L"\\logs\\phase6-winui\\shell-owned-")==
                    std::wstring::npos ||
               path.size()<5||path.substr(path.size()-5)!=L"\\Left")
                return;
            if(snapshot.truncated||snapshot.baseOffset!=0||
               snapshot.children.size()!=6||
               snapshot.nextOffset!=snapshot.children.size())
                return;
            if(!tab.fileLists[0].metadataCurrent(
                    pane.routeIds[pane.active],pane.active,
                    snapshot.children.size()))return;
            bool alpha=false,mango=false,zebra=false,korean=false;
            for(const auto& item:snapshot.children){
                alpha|=item.label==L"Alpha-small.txt";
                mango|=item.label==L"Mango-medium.md";
                zebra|=item.label==L"Zebra-large.log";
                korean|=item.label==L"\uAC00\uB098\uB2E4-note.txt";
            }
            if(!(alpha&&mango&&zebra&&korean))return;
            // The opt-in visual fixture needs both independent panes ready.
            if(!tab.model.split)return;
            const auto& other=tab.model.panes[1];
            if(other.tabs.empty()||other.active>=other.tabs.size())return;
            const auto& right=other.tabs[other.active].snapshot();
            if(right.parsingName!=path||right.truncated||
               right.baseOffset!=0||right.children.size()!=6||
               right.nextOffset!=right.children.size()||
               !tab.fileLists[1].metadataCurrent(
                   other.routeIds[other.active],other.active,
                   right.children.size())||
               ui->RightFiles().Items().Size()==0)return;
            sender.Stop();
            ui->mOwnedF05VisualGroupTimer=nullptr;
            ui->ToggleGroupMode(choice);
        });
        timer.Start();
    }
    void MainWindow::ScheduleOwnedF05VisualCapture(std::wstring stage)
    {
        if(mOwnedF05VisualCaptureDirectory.empty()||stage.empty()||mClosing)
            return;
        auto timer=DispatcherQueue().CreateTimer();
        mOwnedF05VisualTimer=timer;
        timer.Interval(std::chrono::milliseconds(600));
        const auto weak=get_weak();
        timer.Tick([weak,stage=std::move(stage)](
            auto const& sender,auto const&){
            sender.Stop();
            if(auto ui=weak.get()){
                ui->mOwnedF05VisualTimer=nullptr;
                ui->CaptureOwnedRootVisualAsync(
                    ui->mOwnedF05VisualCaptureDirectory+L"\\"+stage+L".bmp");
            }
        });
        timer.Start();
    }

    void MainWindow::InitializeOwnedSearchVisualCaptureTest()
    {
        wchar_t value[32768]{};
        const DWORD used=::GetEnvironmentVariableW(
            L"FLY_CONTENT_REGEX_VISUAL_CAPTURE_PATH",
            value,static_cast<DWORD>(std::size(value)));
        if(!used||used>=std::size(value))return;
        std::wstring path(value,used);
        if(path.empty())return;

        WorkspacePanel().Visibility(Visibility::Collapsed);
        SearchPanel().Visibility(Visibility::Visible);
        EnsureExpandedPanelFits();

        auto timer=DispatcherQueue().CreateTimer();
        mOwnedSearchVisualTimer=timer;
        timer.Interval(std::chrono::milliseconds(500));
        auto weak=get_weak();
        timer.Tick([weak,path=std::move(path)](
            auto const& sender,auto const&) mutable {
            sender.Stop();
            if(auto ui=weak.get()){
                ui->mOwnedSearchVisualTimer=nullptr;
                ui->CaptureOwnedRootVisualAsync(std::move(path));
            }
        });
        timer.Start();
    }

    void MainWindow::InitializeOwnedNetworkVisualCaptureTest()
    {
        wchar_t value[32768]{};
        const DWORD used=::GetEnvironmentVariableW(
            L"FLY_NETWORK_VISUAL_CAPTURE_PATH",
            value,static_cast<DWORD>(std::size(value)));
        if(!used||used>=std::size(value))return;
        mOwnedNetworkVisualCapturePath.assign(value,used);
        wchar_t forced[8]{};
        mOwnedNetworkDetailForce=
            ::GetEnvironmentVariableW(
                L"FLY_NETWORK_DETAIL_FORCE_TEST",forced,8)==3&&
            !wcscmp(forced,L"YES");
        wchar_t removableForced[8]{};
        mOwnedRemovableDetailForce=
            ::GetEnvironmentVariableW(
                L"FLY_REMOVABLE_DETAIL_FORCE_TEST",removableForced,8)==3&&
            !wcscmp(removableForced,L"YES");
    }

    void MainWindow::InitializeOwnedShellProviderVisualCaptureTest()
    {
        wchar_t value[32768]{};
        const DWORD used=::GetEnvironmentVariableW(
            L"FLY_SHELL_PROVIDER_VISUAL_CAPTURE_PATH",
            value,static_cast<DWORD>(std::size(value)));
        if(!used||used>=std::size(value))return;
        mOwnedShellProviderVisualCapturePath.assign(value,used);
    }

    void MainWindow::ScheduleOwnedShellProviderVisualCaptureIfNeeded(int side)
    {
        if(mOwnedShellProviderVisualCapturePath.empty()||
           mOwnedShellProviderVisualTimer||side<0||side>1)return;
        auto const& pane=ActiveWindowTab().model.panes[side];
        if(pane.active>=pane.filesystemPaths.size()||
           !pane.filesystemPaths[pane.active].empty()||
           !pane.tabs[pane.active].snapshot().folder.valid())return;
        auto timer=DispatcherQueue().CreateTimer();
        mOwnedShellProviderVisualTimer=timer;
        timer.Interval(std::chrono::milliseconds(3200));
        auto weak=get_weak();
        timer.Tick([weak](auto const& sender,auto const&){
            sender.Stop();
            if(auto ui=weak.get()){
                ui->mOwnedShellProviderVisualTimer=nullptr;
                if(ui->mOwnedShellProviderVisualCapturePath.empty())return;
                auto path=std::move(ui->mOwnedShellProviderVisualCapturePath);
                ui->mOwnedShellProviderVisualCapturePath.clear();
                ui->CaptureOwnedRootVisualAsync(std::move(path));
            }
        });
        timer.Start();
    }

    void MainWindow::CaptureOwnedNetworkVisualIfReady()
    {
        if(mOwnedNetworkVisualCapturePath.empty())return;
        auto path=std::move(mOwnedNetworkVisualCapturePath);
        mOwnedNetworkVisualCapturePath.clear();
        CaptureOwnedRootVisualAsync(std::move(path));
    }

    winrt::fire_and_forget MainWindow::CaptureOwnedRootVisualAsync(
        std::wstring path)
    {
        auto lifetime=get_strong();
        try{
            Microsoft::UI::Xaml::Media::Imaging::RenderTargetBitmap rendered;
            co_await rendered.RenderAsync(RootShell());
            const int width=rendered.PixelWidth();
            const int height=rendered.PixelHeight();
            if(width<=0||height<=0)co_return;

            auto pixels=co_await rendered.GetPixelsAsync();
            winrt::com_ptr<::Windows::Storage::Streams::IBufferByteAccess>
                access;
            if(FAILED(reinterpret_cast<::IUnknown*>(
                winrt::get_abi(pixels))->QueryInterface(
                    __uuidof(::Windows::Storage::Streams::IBufferByteAccess),
                    access.put_void())))
                co_return;
            BYTE* data=nullptr;
            if(FAILED(access->Buffer(&data))||!data)co_return;

            const std::uint64_t bytes=
                static_cast<std::uint64_t>(width)*
                static_cast<std::uint64_t>(height)*4ull;
            if(bytes>static_cast<std::uint64_t>(
                (std::numeric_limits<DWORD>::max)()))
                co_return;

            BITMAPFILEHEADER fileHeader{};
            BITMAPINFOHEADER info{};
            fileHeader.bfType=0x4d42;
            fileHeader.bfOffBits=
                sizeof(BITMAPFILEHEADER)+sizeof(BITMAPINFOHEADER);
            fileHeader.bfSize=fileHeader.bfOffBits+
                static_cast<DWORD>(bytes);
            info.biSize=sizeof(BITMAPINFOHEADER);
            info.biWidth=width;
            info.biHeight=-height;
            info.biPlanes=1;
            info.biBitCount=32;
            info.biCompression=BI_RGB;
            info.biSizeImage=static_cast<DWORD>(bytes);

            HANDLE file=::CreateFileW(
                path.c_str(),GENERIC_WRITE,0,nullptr,CREATE_ALWAYS,
                FILE_ATTRIBUTE_NORMAL,nullptr);
            if(file==INVALID_HANDLE_VALUE)co_return;
            auto write=[file](void const* source,DWORD size){
                DWORD used=0;
                return ::WriteFile(file,source,size,&used,nullptr)!=FALSE&&
                       used==size;
            };
            const bool good=
                write(&fileHeader,sizeof(fileHeader))&&
                write(&info,sizeof(info))&&
                write(data,static_cast<DWORD>(bytes))&&
                ::FlushFileBuffers(file)!=FALSE;
            ::CloseHandle(file);
            if(!good)::DeleteFileW(path.c_str());
        }catch(...){
            ::DeleteFileW(path.c_str());
        }
    }

    void MainWindow::InitializeOwnedMetadataSortTest()
    {
        wchar_t flag[8]{};
        if(::GetEnvironmentVariableW(
             L"FLY_METADATA_SORT_OWNED_TEST",flag,8)!=3 ||
           wcscmp(flag,L"YES"))return;
        wchar_t isolated[8]{};
        mOwnedMetadataForceIsolated=
            ::GetEnvironmentVariableW(
                L"FLY_METADATA_SORT_FORCE_ISOLATED_TEST",isolated,8)==3&&
            !wcscmp(isolated,L"YES");
        int argc=0;
        auto argv=::CommandLineToArgvW(::GetCommandLineW(),&argc);
        if(!argv)return;
        for(int i=2;i+1<argc;++i){
            if(wcscmp(argv[i],L"--metadata-sort-owned-mode"))continue;
            wchar_t* end=nullptr;
            const long mode=wcstol(argv[i+1],&end,10);
            if(end&&*end==L'\0'&&(mode==2||mode==3||mode==4))
                mOwnedMetadataSortMode=static_cast<int>(mode);
            break;
        }
        ::LocalFree(argv);
    }
    void MainWindow::RunOwnedMetadataSortTestIfReady()
    {
        if(mOwnedMetadataSortConsumed||mOwnedMetadataSortMode<0)return;
        const int side=ActiveWindowTab().model.activePane;
        auto const& pane=ActiveWindowTab().model.panes[side];
        const auto tab=pane.active;
        if(pane.pending[tab]||pane.filesystemPaths[tab].empty())return;
        auto const& snapshot=pane.tabs[tab].snapshot();
        if(snapshot.children.empty())return;
        mOwnedMetadataSortConsumed=true;
        UpdateSort(mOwnedMetadataSortMode);
    }

    void MainWindow::PrepareXamlForClose() noexcept
    {
        TraceG01OwnedClose("PREPARE_XAML_ENTER");
        if(mClosing){
            TraceG01OwnedClose("PREPARE_XAML_ALREADY_CLOSING");
            return;
        }
        // Read focus only in the dedicated test fixture. A completed Focus()
        // call is not proof that the old TextBox actually lost focus.
        auto traceFocus=[this](bool after) noexcept{
            if(!G01OwnedCloseTraceEnabled())return;
            try{
                const auto focused=Microsoft::UI::Xaml::Input::FocusManager::
                    GetFocusedElement(RootShell().XamlRoot());
                const bool textInput=focused&&(
                    focused.try_as<Microsoft::UI::Xaml::Controls::TextBox>()||
                    focused.try_as<Microsoft::UI::Xaml::Controls::RichEditBox>()||
                    focused.try_as<Microsoft::UI::Xaml::Controls::PasswordBox>());
                TraceG01OwnedClose(
                    after?
                    (textInput?"FOCUS_AFTER_TEXT_INPUT":
                     focused?"FOCUS_AFTER_OTHER":"FOCUS_AFTER_NONE"):
                    (textInput?"FOCUS_BEFORE_TEXT_INPUT":
                     focused?"FOCUS_BEFORE_OTHER":"FOCUS_BEFORE_NONE"));
            }catch(...){
                TraceG01OwnedClose(
                    after?"FOCUS_AFTER_QUERY_EXCEPTION":
                          "FOCUS_BEFORE_QUERY_EXCEPTION");
            }
        };
        traceFocus(false);
        // The focus-transfer target carries a XAML ToolTip. Release that
        // attached tooltip while its ContentRoot is still alive; otherwise
        // its final release can run after the WinUI island is dismantled.
        // This is limited to the close path, not normal button behavior.
        try{
            ToolTipService::SetToolTip(
                NewTabButton(),winrt::Windows::Foundation::IInspectable{nullptr});
            TraceG01OwnedClose("FOCUS_TARGET_TOOLTIP_DETACHED");
        }catch(...){
            TraceG01OwnedClose("FOCUS_TARGET_TOOLTIP_DETACH_EXCEPTION");
        }
        // Other owned buttons and realized file labels also carry attached
        // ToolTips. The exact native shutdown fault happens inside
        // ToolTip::~ToolTip -> GetXamlIslandRootElement after ContentRoot
        // teardown. Release these attachments while RootShell is still
        // connected, without changing any live-session tooltip behavior.
        // Bounded to realized UI nodes; no user paths or content are logged.
        try{
            using Microsoft::UI::Xaml::Media::VisualTreeHelper;
            constexpr std::size_t kMaxCloseTooltipNodes=8192;
            std::vector<DependencyObject> nodes;
            nodes.push_back(RootShell());
            for(std::size_t index=0;
                index<nodes.size()&&nodes.size()<kMaxCloseTooltipNodes;
                ++index){
                try{
                    const auto count=VisualTreeHelper::GetChildrenCount(nodes[index]);
                    for(int child=0;child<count&&
                        nodes.size()<kMaxCloseTooltipNodes;++child){
                        auto node=VisualTreeHelper::GetChild(nodes[index],child);
                        if(node)nodes.push_back(node);
                    }
                }catch(...){}
            }
            if(nodes.size()==kMaxCloseTooltipNodes)
                TraceG01OwnedClose("VISUAL_TOOLTIP_SWEEP_LIMIT");
            bool released=false;
            // Child-first removes the attached ToolTip before parent visual
            // objects begin teardown. Holding these references temporarily
            // keeps the visual root intact until the final detach completes.
            for(auto node=nodes.rbegin();node!=nodes.rend();++node){
                try{
                    if(ToolTipService::GetToolTip(*node)){
                        ToolTipService::SetToolTip(
                            *node,winrt::Windows::Foundation::IInspectable{nullptr});
                        released=true;
                    }
                }catch(...){}
            }
            TraceG01OwnedClose(released?
                "VISUAL_TOOLTIP_SWEEP_RELEASED":"VISUAL_TOOLTIP_SWEEP_EMPTY");
        }catch(...){
            TraceG01OwnedClose("VISUAL_TOOLTIP_SWEEP_EXCEPTION");
        }
        // Move focus off a live TextBox before WinUI destroys input services.
        // The normal Close/Closed cleanup remains idempotent as a fallback.
        TraceG01OwnedClose("FOCUS_TRANSFER_BEGIN");
        try{
            const bool changed=NewTabButton().Focus(FocusState::Programmatic);
            TraceG01OwnedClose(changed?"FOCUS_TRANSFER_SUCCEEDED":
                                      "FOCUS_TRANSFER_REJECTED");
        }catch(...){
            TraceG01OwnedClose("FOCUS_TRANSFER_EXCEPTION");
        }
        TraceG01OwnedClose("FOCUS_TRANSFER_DONE");
        traceFocus(true);
        PrepareForClose();
        TraceG01OwnedClose("PREPARE_XAML_EXIT");
    }

    void MainWindow::PrepareForClose() noexcept
    {
        TraceG01OwnedClose("PREPARE_CLOSE_ENTER");
        if(mClosing){
            TraceG01OwnedClose("PREPARE_CLOSE_ALREADY_CLOSING");
            return;
        }
        mClosing=true;
        mFileFavorites.close();
        if(mDetachCompletion){
            auto completion=std::move(mDetachCompletion);
            mDetachCompletion={};
            mInboundDetach.reset();
            mDetachRequest=mDetachRoute=0;
            try{completion(false);}catch(...){}
        }
        // Invalidate asynchronous Share preparations and unlink window events
        // before dismantling the owned XAML tree. Do not touch any files.
        ++mShareRevision;
        try{
            if(mShareHandlerRegistered&&mShareManager)
                mShareManager.DataRequested(mShareRequestedToken);
        }catch(...){}
        mShareHandlerRegistered=false;
        mShareManager=nullptr;
        // Prevent detached sidebar workers from projecting into torn-down XAML.
        // Cancel by generation and clear window callbacks without touching UI.
        try{
            auto sidebar=SidebarView();
            if(sidebar)winrt::get_self<
                winrt::FlyExplorer::implementation::NavigationSidebar>(sidebar)
                    ->PrepareForClose();
        }catch(...){}
        // Tear down TabView's window callbacks before its selection events
        // can run during visual-tree shutdown.
        try{
            auto header=HeaderView();
            if(header)winrt::get_self<
                winrt::FlyExplorer::implementation::ShellHeader>(header)
                    ->PrepareForClose();
        }catch(...){}
        // A queued drag tick must not examine XAML or apply a new width once
        // close has started. Stop every outstanding window-owned timer before
        // the input site and XAML controls are released.
        mDetailColumnPointerDrag=false;
        mDetailColumnPointerSide=-1;
        mDetailColumnPointerColumn=-1;
        mDetailColumnPointerWindowIdentity=0;
        mDetailColumnPointerPaneTab=0;
        mDetailColumnPointerRoute=0;
        try{if(mDetailColumnDragTimer)mDetailColumnDragTimer.Stop();}catch(...){}
        try{if(mFileRowDragTimer)mFileRowDragTimer.Stop();}catch(...){}
        try{if(mOwnedSearchVisualTimer)mOwnedSearchVisualTimer.Stop();}catch(...){}
        try{if(mOwnedShellProviderVisualTimer)
                mOwnedShellProviderVisualTimer.Stop();}catch(...){}
        try{if(mOwnedF05VisualTimer)mOwnedF05VisualTimer.Stop();}catch(...){}
        try{if(mOwnedF05VisualGroupTimer)
                mOwnedF05VisualGroupTimer.Stop();}catch(...){}
        TraceG01OwnedClose("QUEUED_XAML_TIMERS_STOPPED");
        // Remove the owned child input-site callback before XAML teardown.
        try{UpdateDetailColumnInputSite(false);}catch(...){}
        try{
            if(mDetailColumnHoverSubclassInstalled&&mDetailColumnHoverHwnd&&
               ::IsWindow(mDetailColumnHoverHwnd))
                ::RemoveWindowSubclass(
                    mDetailColumnHoverHwnd,
                    &MainWindow::OnDetailColumnCursorMessage,
                    kDetailColumnCursorSubclassId);
        }catch(...){}
        mDetailColumnHoverSubclassInstalled=false;
        mDetailColumnHoverHwnd=nullptr;
        try{if(mDetailColumnHoverTimer)mDetailColumnHoverTimer.Stop();}catch(...){}
        TraceG01OwnedClose("CURSOR_HOOKS_STOPPED");
        // Release candidate controls before the XAML tree is dismantled.
        try{
            AddressSuggestionPanel().Visibility(Visibility::Collapsed);
            AddressSuggestionRows().Children().Clear();
        }catch(...){ }
        TraceG01OwnedClose("XAML_CONTROLS_RELEASED");
        mWorkspaceRestore.reset();
        mSessionCoordinator.prepareForClose();
        TraceG01OwnedClose("SESSION_CLOSE_PREPARED");
        mFileOperations.prepareForClose();
        mFileOpen.prepareForClose();
        mFileMetadata.prepareForClose();
        mFileDetails.prepareForClose();
        mTextPreviewController.prepareForClose();
        TraceG01OwnedClose("CONTROLLERS_CLOSE_PREPARED");
        for(std::size_t i=0;i<mWorkspace.count();++i)
            for(auto& files:mWorkspace.state(i).fileLists)files.invalidate();
        try{if(mTransferTimer)mTransferTimer.Stop();}catch(...){}
        try{if(mUserRenameRestoreTimer)mUserRenameRestoreTimer.Stop();}catch(...){}
        TraceG01OwnedClose("WORKSPACE_ROUTES_INVALIDATED");
        if(mShellNavigation)mShellNavigation->shutdown();
        TraceG01OwnedClose("SHELL_NAV_SHUTDOWN_DONE");
        mSearchController.prepareForClose();
        mRecentActivity.enable(false); // Clear opt-in memory on close.
        TraceG01OwnedClose("PREPARE_CLOSE_EXIT");
    }
    MainWindow::~MainWindow()
    {
        TraceG01OwnedClose("MAINWINDOW_DESTRUCTOR_ENTER");
        PrepareForClose();
        TraceG01OwnedClose("MAINWINDOW_DESTRUCTOR_EXIT");
    }
    int32_t MainWindow::MyProperty() {return 0;}
    void MainWindow::MyProperty(int32_t) {}
    fxfile::shellnav::Session& MainWindow::Current()
    {
        auto& pane=ActiveWindowTab().model.panes[static_cast<size_t>(ActiveWindowTab().model.activePane)];
        return pane.tabs.at(pane.active);
    }
    std::filesystem::path MainWindow::HomePath() const
    {
        wchar_t buffer[32768]={0};
        const auto len=::GetEnvironmentVariableW(L"USERPROFILE",buffer,32768);
        if (len && len<32768)
            return std::filesystem::path(buffer);
        return StartFolder();
    }
    std::uint64_t MainWindow::QueuePath(
        int side,std::wstring path,bool refreshSearchTarget)
    {
        if(side==0)TraceG01OwnedStartup("LEFT_SUBMIT_BEGIN");
        else if(side==1)TraceG01OwnedStartup("RIGHT_SUBMIT_BEGIN");
        auto& model=ActiveWindowTab().model;
        auto& pane=model.panes[side];
        std::uint64_t id=0;
        const auto* current=refreshSearchTarget&&
            pane.active<pane.tabs.size()&&pane.active<pane.filesystemPaths.size()?
            &pane.tabs[pane.active].snapshot():nullptr;
        const bool refreshCurrent=current&&current->folder.valid()&&
            (current->parsingName==path||pane.filesystemPaths[pane.active]==path);
        if(refreshCurrent){
            // A same-folder Open can be a no-op and keep old rows. Refresh
            // this known folder without changing its address or history.
            id=mShellNavigation->submitActive(
                model,side,fxfile::shellnav::Location(current->folder),
                fxfile::shellnav::NavigationAction::Refresh);
        }else{
#if defined(_DEBUG)
            if(mOwnedComExhaustOnVirtual && side==0 &&
               path==L"shell:MyComputerFolder")
                id=mShellNavigation->submitOwnedComDelay(
                    model,side,pane.active,std::move(path),true,true);
            else
#endif
                id=mShellNavigation->submitParsing(
                    model,side,pane.active,std::move(path),true);
        }
        if(id&&!refreshCurrent)mRecentActivity.trackFolderNavigation(side,id);
        if(side==0)TraceG01OwnedStartup(id?
            "LEFT_SUBMIT_ACCEPTED":"LEFT_SUBMIT_REJECTED");
        else if(side==1)TraceG01OwnedStartup(id?
            "RIGHT_SUBMIT_ACCEPTED":"RIGHT_SUBMIT_REJECTED");
        if(id&&side==model.activePane){
            if(!refreshCurrent&&mAddressSuggestionOwner.route)HideAddressSuggestions();
            mSessionCoordinator.invalidatePendingRestore();
        }
        // A search locate command closes its own panel after this call
        // accepts the request, including its same-folder refresh path.
        if(id&&!refreshSearchTarget&&side==ActiveWindowTab().model.activePane){
            mSearchController.invalidate();
            ResetInterruptedSearchPresentation(
                L"다른 위치로 이동해 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        }
        if(id&&side==ActiveWindowTab().model.activePane){
            SuspendTextPreviewForNavigation(id);
            UpdateNavigationChrome();
        }
        if(id)ActiveWindowTab().fileLists[side].fileCommandReveal.clear();
        if(id)mFileOperations.invalidateRenameOwnerOnNavigation();
        if(id)mFileFavorites.invalidateOpen();
        // Background submissions keep working without taking ownership of
        // the foreground loading notice, including an immediate refusal.
        if(side==ActiveWindowTab().model.activePane){
            mNavigationLoadingRequest=id;
            if(id)StatusText().Text(L"폴더를 불러오는 중입니다.");
            else StatusText().Text(L"이 위치로 이동할 수 없습니다.");
        }
        return id;
    }
    void MainWindow::QueuePidl(
        int side,fxfile::shellnav::Location target,
        fxfile::shellnav::NavigationAction action)
    {
        if(!target.valid()) {
            if(side==ActiveWindowTab().model.activePane)
                StatusText().Text(L"이 위치를 열 수 없습니다.");
            return;
        }
        const auto id=mShellNavigation->submitActive(
            ActiveWindowTab().model,side,std::move(target),action);
        if(id&&action!=fxfile::shellnav::NavigationAction::Refresh){
            mRecentActivity.trackFolderNavigation(side,id);
            mWorkspaceRestore.reset(side);
            mFileOperations.invalidateRenameOwnerOnNavigation();
            mFileFavorites.invalidateOpen();
        }
        if(id&&action!=fxfile::shellnav::NavigationAction::Refresh&&
           side==ActiveWindowTab().model.activePane){
            if(mAddressSuggestionOwner.route)HideAddressSuggestions();
            mSessionCoordinator.invalidatePendingRestore();
            mSearchController.invalidate();
            ResetInterruptedSearchPresentation(
                L"다른 위치로 이동해 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        }
        if(id&&side==ActiveWindowTab().model.activePane){
            SuspendTextPreviewForNavigation(id);
            UpdateNavigationChrome();
        }
        if(side==ActiveWindowTab().model.activePane){
            mNavigationLoadingRequest=id;
            if(id)StatusText().Text(L"폴더를 불러오는 중입니다.");
            else StatusText().Text(L"폴더를 불러올 수 없습니다.");
        }
    }
    bool MainWindow::QueueNextFolderPage(int side,bool completeFolder)
    {
        if(side<0||side>1)return false;
        auto& pane=ActiveWindowTab().model.panes[static_cast<std::size_t>(side)];
        if(pane.active>=pane.tabs.size()||
           pane.active>=pane.pending.size())return false;
        auto& state=ActiveWindowTab().fileLists[side];
        auto const& snapshot=pane.tabs[pane.active].snapshot();
        if(completeFolder){
            state.streamToComplete=true;
            state.fullModelLimitReached=false;
            const auto completeLimit=static_cast<std::size_t>(
                fxfile::isolation::kMaxCompleteModelEntries);
            const bool atCompleteLimit=
                snapshot.nextOffset>completeLimit||
                (snapshot.nextOffset==completeLimit&&snapshot.truncated);
            const bool nameIndexEligible=
                (state.sortMode<=1&&
                 (state.indexedNameSort||!state.filenameFilter.empty()))||
                state.indexedMetadataSort;
            if(!state.indexToComplete&&atCompleteLimit&&nameIndexEligible){
                state.indexToComplete=true;
                state.indexedNameProjection=true;
            }
            const auto limit=static_cast<std::size_t>(
                state.indexToComplete?
                    (state.indexedMetadataSort?
                        fxfile::previewmetadata::kMaxIndexedMetadataEntries:
                        fxfile::isolation::kMaxBrowseEntries):
                    fxfile::isolation::kMaxCompleteModelEntries);
            // At the exact metadata ceiling, a Shell page can report
            // truncated even if it contains the final entry. Probe one
            // additional item before accepting exactly 25,000, and reject
            // 25,001 without exposing a partial global sort.
            const bool metadataLookahead=
                state.indexToComplete&&state.indexedMetadataSort;
            if(snapshot.nextOffset>limit||
               (snapshot.nextOffset==limit&&snapshot.truncated&&
                !metadataLookahead)){
                state.streamToComplete=false;
                state.indexToComplete=false;
                state.fullModelLimitReached=true;
                if(state.indexedNameProjection){
                    state.indexedNameProjection=false;
                    state.indexedNameSort=false;
                    state.indexedMetadataSort=false;
                    state.sortMode=0;
                    if(!state.filenameFilter.empty()){
                        state.filenameFilter.clear();
                        auto filter=side==0?LeftNameFilterBox():RightNameFilterBox();
                        if(!filter.Text().empty())filter.Text(L"");
                    }
                    if(side==ActiveWindowTab().model.activePane)
                        fileBar()->SetSortIndex(0);
                    UpdateSortPresentation(side);
                    FillFiles(side);
                    UpdateSelectionChrome();
                    if(side==ActiveWindowTab().model.activePane)UpdateFooterSummary();
                    if(side==ActiveWindowTab().model.activePane)
                        StatusText().Text(
                            L"이름 인덱스는 100,000개, 로컬 메타데이터 인덱스는 "
                            L"25,000개까지 지원합니다. 순차 탐색은 유지됩니다.");
                }else{
                    state.sortMode=0;
                    if(!state.filenameFilter.empty()){
                        state.filenameFilter.clear();
                        auto filter=side==0?LeftNameFilterBox():RightNameFilterBox();
                        if(!filter.Text().empty())filter.Text(L"");
                    }
                    if(side==ActiveWindowTab().model.activePane)
                        fileBar()->SetSortIndex(0);
                    UpdateSortPresentation(side);
                    FillFiles(side);
                    UpdateSelectionChrome();
                    if(side==ActiveWindowTab().model.activePane)UpdateFooterSummary();
                    if(side==ActiveWindowTab().model.activePane)
                        StatusText().Text(
                            L"유형/크기/날짜 전역 정렬은 현재 최대 20,000개 항목까지 지원합니다. "
                            L"이름 정렬/필터는 인덱스 경로를 사용하세요.");
                }
                return false;
            }
        }
        if(pane.pending[pane.active])return false;
        if(completeFolder&&!state.indexToComplete&&snapshot.baseOffset){
            const auto id=mShellNavigation->submitPreviousPage(
                ActiveWindowTab().model,side);
            if(id){
                if(side==ActiveWindowTab().model.activePane)UpdateNavigationChrome();
                if(side==ActiveWindowTab().model.activePane)
                    StatusText().Text(
                        L"정확한 정렬을 위해 이전 폴더 항목을 다시 불러오는 중입니다.");
                return true;
            }
            state.streamToComplete=false;
            if(side==ActiveWindowTab().model.activePane)
                StatusText().Text(
                    L"전체 폴더 모델을 복원할 수 없습니다. 현재 항목은 유지됩니다.");
            return false;
        }
        const bool hasForward=
            snapshot.residentEndOffset()<snapshot.nextOffset||
            snapshot.truncated;
        if(!hasForward){
            state.streamToComplete=false;
            state.indexToComplete=false;
            return false;
        }
        // One extra Shell entry is an end-of-folder sentinel, never
        // part of the bounded sortable metadata projection.
        const auto ceiling=completeFolder?
            static_cast<std::size_t>(
                state.indexToComplete?
                    (state.indexedMetadataSort?
                        fxfile::previewmetadata::kMaxIndexedMetadataEntries+1:
                        fxfile::isolation::kMaxBrowseEntries):
                    fxfile::isolation::kMaxCompleteModelEntries):
            static_cast<std::size_t>(fxfile::isolation::kMaxBrowseEntries);
        const auto id=mShellNavigation->submitNextPage(
            ActiveWindowTab().model,side,ceiling);
        if(id){
            if(side==ActiveWindowTab().model.activePane){
                UpdateNavigationChrome();
                StatusText().Text(completeFolder?
                    (state.indexToComplete?
                        L"전체 이름 인덱스를 완성하는 중입니다.":
                        L"정확한 정렬을 위해 남은 폴더 항목을 불러오는 중입니다."):
                    L"폴더의 다음 항목 페이지를 불러오는 중입니다.");
            }
            return true;
        }
        const bool abandonedMetadata=completeFolder&&
            state.indexToComplete&&state.indexedMetadataSort;
        state.streamToComplete=false;
        state.indexToComplete=false;
        if(abandonedMetadata){
            state.indexedMetadataSort=false;
            state.indexedNameProjection=false;
            state.indexedNameSort=false;
            state.invalidateMetadata();
            state.sortMode=0;
            UpdateSortPresentation(side);
            FillFiles(side);
            if(side==ActiveWindowTab().model.activePane){
                fileBar()->SetSortIndex(0);
                UpdateSelectionChrome();
                UpdateFooterSummary();
                StatusText().Text(
                    L"추가 항목을 불러올 수 없어 전체 정렬을 취소했습니다. 이미 불러온 항목은 유지됩니다.");
            }
            return false;
        }
        if(side==ActiveWindowTab().model.activePane)
            StatusText().Text(
                L"이 폴더의 추가 항목을 더 불러올 수 없습니다. 현재 항목은 유지됩니다.");
        return false;
    }
    void MainWindow::UpdateWatch(int side,bool force)
    {
        mShellNavigation->updateWatch(
            ActiveWindowTab().model,side,force,mOwnedShellNotifyTest);
    }
    void MainWindow::OnNativeResult(fxfile::shellnav::IsolatedResult result)
    {
        if(mClosing)return;
        using Kind=fxfile::previewnav::ShellNavigationController::CompletionKind;
        using Action=fxfile::shellnav::NavigationAction;
        const bool detachResult=mDetachRequest&&result.request==mDetachRequest&&
            result.route==mDetachRoute;
        const auto completed=mShellNavigation->accept(
            ActiveWindowTab().model,std::move(result));
        if(detachResult&&(completed.kind!=Kind::Applied||completed.side!=0||
           completed.tab!=0||!completed.active||completed.action!=Action::Open)){
            FinishDetachedFolder(false);
            return;
        }
        if(completed.kind==Kind::Ignored){
            TraceG01OwnedStartup("RESULT_IGNORED");
            return;
        }
        const bool recordRecentFolder=mRecentActivity.takeFolderNavigation(
            completed.side,completed.request);
        const bool ownsLoadingNotice=mNavigationLoadingRequest!=0&&
            mNavigationLoadingRequest==completed.request;
        if(ownsLoadingNotice)mNavigationLoadingRequest=0;
#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)
        // accept() has settled this exact native request. Only a successful
        // same-tab Refresh may resume the test-owned rename restore; all
        // other settlements are consumed as a fail-closed rejection.
        const bool settledOwnedRefresh=
            completed.active&&completed.action==Action::Refresh&&
            (completed.kind==Kind::Applied||completed.kind==Kind::NoChange);
        ResumeOwnedR07CompletionAfterRefresh(
            completed.side,completed.tab,completed.request,settledOwnedRefresh);
        ResumeOwnedR07RestoreAfterRefresh(
            completed.side,completed.tab,completed.request,settledOwnedRefresh);
#endif
        if(completed.side==0){
            // The first retry belongs to this accepted request even when
            // its fresh helper succeeds. Never use the terminal exit as
            // the first failure's exit code.
            if(completed.recovered){
                if(completed.retryHr==HRESULT_FROM_WIN32(ERROR_BROKEN_PIPE)){
                    TraceG01OwnedStartup("LEFT_RETRY_BROKEN_PIPE");
                    TraceG01OwnedStartup(G01OwnedHelperExitPhase(true,
                        completed.retryHelperExitKnown,completed.retryHelperExitCode));
                }else if(completed.retryHr==HRESULT_FROM_WIN32(ERROR_TIMEOUT)){
                    TraceG01OwnedStartup("LEFT_RETRY_TIMEOUT");
                }
            }
            switch(completed.kind){
            case Kind::Applied:TraceG01OwnedStartup("LEFT_APPLIED");break;
            case Kind::Failed:{
                TraceG01OwnedStartup("LEFT_FAILED",completed.hr);
                // Only the test-owned PID mapping stores this classification.
                // Keep the original FAILED outcome and bounded retry policy.
                if(completed.hr==HRESULT_FROM_WIN32(ERROR_BROKEN_PIPE)){
                    TraceG01OwnedStartup(G01OwnedHelperExitPhase(false,
                        completed.helperExitKnown,completed.helperExitCode));
                }
                break;
            }
            case Kind::Rejected:TraceG01OwnedStartup("LEFT_REJECTED");break;
            case Kind::Extended:TraceG01OwnedStartup("LEFT_EXTENDED");break;
            case Kind::NoChange:TraceG01OwnedStartup("LEFT_NOCHANGE");break;
            default:break;
            }
        }else if(completed.side==1){
            switch(completed.kind){
            case Kind::Applied:TraceG01OwnedStartup("RIGHT_APPLIED");break;
            case Kind::Failed:TraceG01OwnedStartup("RIGHT_FAILED");break;
            case Kind::Rejected:TraceG01OwnedStartup("RIGHT_REJECTED");break;
            case Kind::Extended:TraceG01OwnedStartup("RIGHT_EXTENDED");break;
            case Kind::NoChange:TraceG01OwnedStartup("RIGHT_NOCHANGE");break;
            default:break;
            }
        }
        // A search locate needs its exact accepted navigation; create/rename
        // still needs its original refresh. Neither can select by an old index.
        bool staleSearchPresentation=false;
        bool acceptedSearchLocate=false;
        if(completed.active&&completed.side>=0&&completed.side<2){
            auto const& pane=ActiveWindowTab().model.panes[completed.side];
            auto& reveal=ActiveWindowTab().fileLists[completed.side]
                .fileCommandReveal;
            staleSearchPresentation=reveal.navigationRequest!=0&&
                reveal.navigationRequest==completed.request&&
                completed.side!=ActiveWindowTab().model.activePane;
            if(!reveal.target.empty()){
                if(reveal.navigationRequest){
                    const bool validTab=pane.active<pane.tabs.size()&&
                        pane.active<pane.routeIds.size();
                    const bool sameFolder=validTab&&
                        ::CompareStringOrdinal(reveal.folder.c_str(),-1,
                            pane.tabs[pane.active].snapshot().parsingName.c_str(),
                            -1,TRUE)==CSTR_EQUAL;
                    reveal.completeNavigation(completed.request,
                        validTab?pane.routeIds[pane.active]:0,pane.active,
                        !staleSearchPresentation&&
                        (completed.kind==Kind::Applied||
                         completed.kind==Kind::NoChange)&&
                            (completed.action==Action::Open||
                             completed.action==Action::Refresh),
                        sameFolder);
                    if(reveal.afterRefresh){
                        reveal.folder=pane.tabs[pane.active].snapshot().parsingName;
                        acceptedSearchLocate=true;
                    }
                }else if(completed.action==Action::Refresh){
                    if(completed.kind==Kind::Applied&&
                       pane.active<pane.tabs.size()&&
                       pane.active<pane.routeIds.size()&&
                       reveal.route==pane.routeIds[pane.active]&&
                       reveal.tab==pane.active&&
                       reveal.folder==
                           pane.tabs[pane.active].snapshot().parsingName)
                        reveal.afterRefresh=true;
                    else reveal.clear();
                }else if(completed.action!=Action::Continue)
                    reveal.clear();
            }
        }
        auto reportSearchTargetNotShown=[&]{
            if(!acceptedSearchLocate||
               completed.side!=ActiveWindowTab().model.activePane)return;
            auto view=completed.side==0?LeftFiles():RightFiles();
            if(view.SelectedItems().Size()==0)
                StatusText().Text(
                    L"현재 폴더 목록에서 검색 결과를 표시할 수 없습니다. "
                    L"필터를 확인하거나 다시 검색해 주세요.");
        };
        const bool continuation=completed.action==Action::Continue;
        if(completed.active&&continuation)UpdateNavigationChrome();
        // Private workspace restore owns its session view. Even if the last
        // restore request settles here, do not replace that view with an
        // unrelated in-memory folder override.
        const bool restoring=completed.side>=0&&completed.side<2&&
            mWorkspaceRestore.active(completed.side);
        const bool restoreSettled=continuation?false:mWorkspaceRestore.settle(
            completed.side,completed.request);
        auto continueRestore=[&]{
            if(restoreSettled)QueueNextWorkspaceTab(completed.side);
        };
        auto abandonIndexedMetadataPaging=[&](int side){
            auto& state=ActiveWindowTab().fileLists[side];
            if(!state.indexToComplete||!state.indexedMetadataSort)return;
            // No complete index is available. Stop advertising the pending
            // metadata sort and expose the resident rows again.
            state.indexedMetadataSort=false;
            state.indexedNameProjection=false;
            state.indexedNameSort=false;
            state.invalidateMetadata();
            state.sortMode=0;
            if(side==ActiveWindowTab().model.activePane)
                fileBar()->SetSortIndex(0);
            UpdateSortPresentation(side);
        };
        if(completed.kind==Kind::NoChange){
            if(completed.active&&ActiveWindowTab().fileLists[completed.side]
                    .fileCommandReveal.afterRefresh){
                // Opening the already current folder keeps its history and
                // snapshot, but a matching search locate can still select it.
                FillFiles(completed.side);
                UpdateSelectionChrome();
                UpdateFooterSummary();
                reportSearchTargetNotShown();
            }
            // Request completion can clear pending without changing the
            // folder snapshot. Keep history buttons in sync with that state.
            if(completed.active){
                UpdateNavigationChrome();
                if(!continuation){
                    ScheduleFileMetadata(completed.side);
                    ScheduleFileDetails(completed.side);
                }
                if(!continuation&&completed.side==ActiveWindowTab().model.activePane)
                    ResumeTextPreviewAfterNavigation(completed.request);
            }
            if(ownsLoadingNotice&&completed.active&&!continuation&&
               completed.side==ActiveWindowTab().model.activePane&&
               StatusText().Text()==L"폴더를 불러오는 중입니다."){
                // An unavailable result already replaced the loading text.
                // A successful same-folder reveal still owns that notice.
                auto const& prior=ActiveWindowTab().fileOperationNotice;
                StatusText().Text(prior.empty()?
                    hstring(acceptedSearchLocate?L"검색 결과를 선택했습니다.":
                        L"현재 폴더가 이미 열려 있습니다."):hstring(prior));
            }
            continueRestore();
            return;
        }
        // Completion.active refers to the folder tab within its own pane.
        // A background pane can still settle data, but not the shared status.
        const bool pageStatusOwner=completed.active&&
            completed.side==ActiveWindowTab().model.activePane;
        auto showNavigationFailure=[&](wchar_t const* message){
            auto const& prior=ActiveWindowTab().fileOperationNotice;
            // A failed navigation retains the folder and its operation warning.
            if(!prior.empty())
                StatusText().Text(hstring(prior+L" · "+message));
            else StatusText().Text(message);
        };
        if(completed.kind==Kind::Failed){
            if(completed.active&&continuation){
                auto& state=ActiveWindowTab().fileLists[completed.side];
                auto const& pane=ActiveWindowTab().model.panes[completed.side];
                abandonIndexedMetadataPaging(completed.side);
                state.streamToComplete=false;
                state.indexToComplete=false;
                auto const& session=pane.tabs[pane.active];
                auto const& snapshot=session.snapshot();
                const bool retainNameProjection=state.indexedNameProjection&&
                    state.sortMode<=1&&session.indexedFrontier()==snapshot.nextOffset;
                if(!retainNameProjection)
                    state.visibleCount=(std::min)(state.visibleCount,snapshot.children.size());
                FillFiles(completed.side);
                UpdateFooterSummary();
                if(pageStatusOwner)
                    StatusText().Text(
                        L"추가 폴더 항목을 불러오지 못했습니다. 이미 불러온 항목은 유지됩니다.");
                return;
            }
            if(pageStatusOwner&&!staleSearchPresentation){
                if(completed.timedOut)
                    showNavigationFailure(
                        L"Shell 폴더가 4.5초씩 두 번 응답하지 않았습니다. "
                        L"기존 폴더는 유지됩니다. 다시 시도하거나 다른 폴더를 선택하세요.");
                else if(completed.networkRequest)
                    showNavigationFailure(
                        L"네트워크 폴더에 접근할 수 없거나 권한이 없습니다. "
                        L"기존 폴더는 유지됩니다.");
                else
                    showNavigationFailure(
                        L"Shell 폴더를 열지 못했습니다. "
                        L"기존 폴더는 유지됩니다.");
            }
            if(completed.active&&!continuation){
                UpdateNavigationChrome();
                ScheduleFileMetadata(completed.side);
                ScheduleFileDetails(completed.side);
                if(pageStatusOwner)ResumeTextPreviewAfterNavigation(completed.request);
            }
            continueRestore();
            return;
        }
        if(completed.kind==Kind::Rejected){
            if(completed.active&&continuation){
                auto& state=ActiveWindowTab().fileLists[completed.side];
                abandonIndexedMetadataPaging(completed.side);
                state.streamToComplete=false;
                state.indexToComplete=false;
                FillFiles(completed.side);
                UpdateFooterSummary();
                if(pageStatusOwner)
                    StatusText().Text(
                        L"폴더 상태가 바뀌어 추가 페이지를 무시했습니다. 새로 고침 후 다시 시도하세요.");
                return;
            }
            if(continuation)return; // An inactive folder tab has no page status.
            if(pageStatusOwner&&!staleSearchPresentation)
                showNavigationFailure(completed.hr==E_INVALIDARG?
                    L"폴더 목록을 확인할 수 없어 기존 폴더를 유지합니다. 다시 시도하세요.":
                    L"이전 탐색 결과를 무시했습니다.");
            if(completed.active){
                UpdateNavigationChrome();
                // Metadata may have settled while this navigation was
                // pending. Restart it only for the retained active tab.
                ScheduleFileMetadata(completed.side);
                ScheduleFileDetails(completed.side);
            }
            if(pageStatusOwner)ResumeTextPreviewAfterNavigation(completed.request);
            continueRestore();
            return;
        }
        if(completed.kind==Kind::Extended){
            if(completed.active){
                using PageDirection=
                    fxfile::previewnav::ShellNavigationController::PageDirection;
                auto& state=ActiveWindowTab().fileLists[completed.side];
                auto& pane=ActiveWindowTab().model.panes[completed.side];
                auto& session=pane.tabs[pane.active];
                const bool boundedResident=
                    state.indexToComplete||
                    (!state.streamToComplete&&state.sortMode==0&&
                     state.filenameFilter.empty());
                if(boundedResident){
                    if(completed.pageDirection==PageDirection::Forward){
                        const auto evicted=session.trimResidentFront(
                            fxfile::shellnav::kResidentWindowEntries);
                        if(evicted&&!state.indexedNameProjection){
                            state.visibleCount=state.visibleCount>evicted?
                                state.visibleCount-evicted:
                                (std::min)(
                                    static_cast<std::size_t>(160),
                                    session.snapshot().children.size());
                        }
                    }else if(completed.pageDirection==PageDirection::Backward){
                        session.trimResidentBack(
                            fxfile::shellnav::kResidentWindowEntries);
                        if(!state.indexedNameProjection)
                            state.visibleCount=(std::min)(
                                state.visibleCount,
                                session.snapshot().children.size());
                    }
                }
                auto const& snapshot=session.snapshot();
                // The lookahead item can also be the final entry. Reject
                // its overflow before EOF latches this index as complete.
                if(state.streamToComplete&&state.indexToComplete&&
                   state.indexedMetadataSort&&snapshot.nextOffset>
                       fxfile::previewmetadata::kMaxIndexedMetadataEntries){
                    QueueNextFolderPage(completed.side,true);
                    return;
                }
                const bool incomplete=state.indexToComplete?
                    (snapshot.residentEndOffset()<snapshot.nextOffset||
                     snapshot.truncated):
                    (snapshot.baseOffset||
                     snapshot.residentEndOffset()<snapshot.nextOffset||
                     snapshot.truncated);
                if(state.streamToComplete&&!incomplete){
                    state.streamToComplete=false;
                    state.indexToComplete=false;
                }
                ClearFileDetails(completed.side);
                // A global sort/filter needs the complete model. Queue its
                // next page before rebuilding XAML rows: intermediate pages
                // cannot be the final ordering and only delay the next IPC.
                // Manual browsing still projects each accepted resident page.
                if(state.streamToComplete&&incomplete){
                    if(QueueNextFolderPage(completed.side,true))return;
                    if(state.fullModelLimitReached)return;
                    state.streamToComplete=false;
                    state.indexToComplete=false;
                }
                if(!incomplete){
                    ScheduleFileMetadata(completed.side);
                    ScheduleFileDetails(completed.side);
                }
                FillFiles(completed.side);
                UpdateSelectionChrome();
                UpdateFooterSummary();
                if(pageStatusOwner)
                    StatusText().Text(
                        completed.pageDirection==PageDirection::Backward?
                        L"폴더의 이전 항목 창을 불러왔습니다.":
                        snapshot.truncated?
                        L"폴더의 다음 항목 페이지를 불러왔습니다.":
                        L"폴더의 현재 스트리밍 항목을 불러왔습니다.");
            }
            return;
        }
        if(completed.kind==Kind::Applied&&completed.active&&
           !continuation&&completed.action!=Action::Refresh){
            const auto& pane=ActiveWindowTab().model.panes[completed.side];
            if(pane.active<pane.filesystemPaths.size()){
                const auto& path=pane.filesystemPaths[pane.active];
                // Applied native navigation only. Refresh, delayed tabs,
                // failed results and session restoration cannot overwrite
                // another pane's view or the saved private session.
                int remembered=0;
                if(!restoring&&mFolderViews.lookup(path,remembered)){
                    auto& state=ActiveWindowTab().fileLists[completed.side];
                    if(state.viewMode!=static_cast<FileViewMode>(remembered)){
                        state.viewMode=static_cast<FileViewMode>(remembered);
                        if(ActiveWindowTab().model.activePane==completed.side)
                            fileBar()->SetViewIndex(remembered);
                    }
                }
                if(recordRecentFolder)mRecentActivity.recordFolder(path);
            }
            if(RecentActivityPanel().Visibility()==Visibility::Visible)
                RefreshRecentActivityPanel(true);
            if(HomeOverviewPanel().Visibility()==Visibility::Visible)
                RefreshHomeOverview();
        }
        if(completed.active){
            if(completed.kind==Kind::Applied){
                auto const& pane=ActiveWindowTab().model.panes[completed.side];
                auto& files=ActiveWindowTab().fileLists[completed.side];
                if(files.visibleTab==pane.active&&
                   files.visibleRoute==pane.routeIds[pane.active]&&
                   !files.renderedFolder.empty()){
                    auto const& folder=pane.tabs[pane.active].snapshot().parsingName;
                    if(completed.action==Action::Refresh&&
                       folder==files.renderedFolder&&
                       files.groupTabCache.pauseForRefresh()){
                        files.groupByType=false;
                    }else if(folder!=files.renderedFolder&&
                             files.groupTabCache.pending()){
                        // A different folder on the same route must not
                        // restore disclosure retained for the old folder.
                        files.groupTabCache.disable();
                    }
                }
            }
            ClearFileDetails(completed.side);
            // PaneTab activity is not the active pane. An inactive right
            // result must not replace the left pane's real failure with a
            // misleading global "folder loaded" message (G01 evidence).
            hstring activeStatus=StatusText().Text();
            const bool ownsAddress=completed.side==ActiveWindowTab().model.activePane;
            if(ownsAddress){
                if(completed.kind==Kind::Applied&&!continuation&&!restoring&&
                   completed.action!=Action::Refresh)
                    ActiveWindowTab().fileOperationNotice.clear();
                // Recovery is shared by a bounded timeout retry and the
                // G01 broken-pipe retry: do not describe both as a delay.
                activeStatus=completed.recovered?
                    L"일시적인 오류 후 재시도하여 폴더를 불러왔습니다.":
                    completed.action==Action::Refresh?
                    L"폴더 변경 알림을 반영했습니다.":
                    L"폴더를 불러왔습니다.";
            }
            // A newer address edit may begin while this navigation is pending.
            Refresh(activeStatus,true);
            reportSearchTargetNotShown();
            // Navigation refresh is asynchronous and can replace the
            // file-operation warning. Reassert it after presenting the
            // touched folder; do not mistake a partial transfer for success.
            if(ownsAddress&&completed.action==Action::Refresh&&
               !ActiveWindowTab().fileOperationNotice.empty())
                StatusText().Text(hstring(ActiveWindowTab().fileOperationNotice));
            // Refresh already synchronized the watcher against the committed
            // route and path. Retain a local subscription (and its token)
            // when those did not change, so queued changes are not discarded.
            auto const& watchPane=ActiveWindowTab().model.panes[completed.side];
            const bool keepDirectoryWatch=completed.action==Action::Refresh&&
                !(mOwnedShellNotifyTest&&completed.side==0)&&
                watchPane.active<watchPane.filesystemPaths.size()&&
                !watchPane.filesystemPaths[watchPane.active].empty();
            UpdateWatch(completed.side,!keepDirectoryWatch);
            ScheduleOwnedShellProviderVisualCaptureIfNeeded(completed.side);
        }else RefreshTabs(completed.side);
        continueRestore();
        if(detachResult)FinishDetachedFolder(true);
    }
    void MainWindow::OnNativeChange(std::uint64_t route,std::uint64_t token)
    {
        if(mClosing)return;
        using Change=fxfile::previewnav::ShellNavigationController::ChangeDisposition;
        auto& model=ActiveWindowTab().model;
        const auto changed=mShellNavigation->handleChange(model,route,token);
        // A visible background pane can refresh, but the shared status text
        // belongs only to the current pane's active route.
        const auto side=model.activePane;
        if(side<0||side>1)return;
        auto const& pane=model.panes[side];
        if(pane.active>=pane.routeIds.size()||pane.routeIds[pane.active]!=route)
            return;
        if(changed==Change::Queued){
            mNavigationLoadingRequest=pane.pending[pane.active];
            UpdateNavigationChrome();
            StatusText().Text(L"폴더를 불러오는 중입니다.");
        }
        else if(changed==Change::InvalidTarget)
            StatusText().Text(L"이 위치를 열 수 없습니다.");
        else if(changed==Change::SubmitFailed)
            StatusText().Text(L"폴더를 불러올 수 없습니다.");
    }
    void MainWindow::RefreshTabs(int side)
    {
        auto view=side==0?LeftTabs():RightTabs();
        const auto& pane=ActiveWindowTab().model.panes[static_cast<size_t>(side)];
        mPopulatingTabs=true;
        // Keep surviving TabViewItems so selecting a folder tab does not
        // destroy its keyboard focus and send the next Enter to a sort button.
        const auto count=static_cast<uint32_t>(pane.tabs.size());
        while(view.TabItems().Size()>count)view.TabItems().RemoveAtEnd();
        while(view.TabItems().Size()<count){
            TabViewItem item;
            item.IsClosable(true); // native close affordance; final PaneTab is guarded
            item.Tag(winrt::box_value(pane.routeIds[view.TabItems().Size()]));
            view.TabItems().Append(item);
        }
        for(uint32_t i=0;i<count;++i){
            auto item=view.TabItems().GetAt(i).as<TabViewItem>();
            const auto route=pane.routeIds[i];
            if(winrt::unbox_value_or<std::uint64_t>(item.Tag(),0)!=route){
                // Do not retarget a close event waiting on a recycled header.
                TabViewItem replacement;
                replacement.IsClosable(true);
                replacement.Tag(winrt::box_value(route));
                view.TabItems().SetAt(i,replacement);
                item=replacement;
            }
            // Explorer-like readable width without consuming the whole pane.
            item.MinWidth(176);
            item.MaxWidth(240);
            const auto& folder=pane.tabs[i].snapshot();
            const auto label=hstring(!folder.displayName.empty()?folder.displayName:
                !folder.parsingName.empty()?folder.parsingName:L"새 폴더 탭");
            // A redundant Header rebind can tear down the keyboard-focused
            // inner header during an async Shell/chrome refresh.
            const auto previousHeader=item.Header();
            if(!previousHeader||
               winrt::unbox_value_or<hstring>(previousHeader,hstring{})!=label)
                item.Header(winrt::box_value(label));
            const auto accessibleName=
                (side==0?L"왼쪽 폴더 탭 ":L"오른쪽 폴더 탭 ")+label;
            if(Microsoft::UI::Xaml::Automation::AutomationProperties::
                    GetName(item)!=accessibleName)
                Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
                    item,accessibleName);
        }
        const auto selected=static_cast<int32_t>(pane.active);
        if(view.SelectedIndex()!=selected)view.SelectedIndex(selected);
        mPopulatingTabs=false;
    }
    void MainWindow::ClearFileDetails(int side){
        if(side==ActiveWindowTab().model.activePane)CancelTextPreview();
        mFileMetadata.cancel(side);
        mFileDetails.cancel(side);
        ActiveWindowTab().fileLists[side].invalidate();
    }
    void MainWindow::ScheduleFileMetadata(int side,bool force){
        auto const& pane=ActiveWindowTab().model.panes[side];
        if(pane.pending[pane.active])return;
        const auto route=pane.routeIds[pane.active];
        const auto tab=pane.active;
        auto const& snapshot=pane.tabs[tab].snapshot();
        auto const& items=snapshot.children;
        auto& listState=ActiveWindowTab().fileLists[side];
        const bool indexedMetadata=
            listState.indexedMetadataSort&&listState.indexedNameProjection&&
            !listState.indexToComplete&&!snapshot.truncated&&
            snapshot.nextOffset>fxfile::isolation::kMaxCompleteModelEntries&&
            snapshot.nextOffset==pane.tabs[tab].indexedFrontier()&&
            pane.tabs[tab].nameIndex().size()<=
                fxfile::previewmetadata::kMaxIndexedMetadataEntries;
        if(!indexedMetadata&&
           (snapshot.baseOffset||snapshot.truncated||
            snapshot.residentEndOffset()!=snapshot.nextOffset||
            items.size()>fxfile::isolation::kMaxCompleteModelEntries))return;
        auto const& folder=pane.filesystemPaths[tab];
        std::wstring root;
        if(!fxfile::shelltransfer::transferDriveRoot(folder,root))return;
        const auto driveType=::GetDriveTypeW(root.c_str());
        if(!SupportsSortableMetadataDrive(driveType))return;
        if(indexedMetadata&&
           (root.size()!=3||root[1]!=L':'||root[2]!=L'\\'||
            driveType!=DRIVE_FIXED))return;
        const bool isolatedNetwork=
            driveType==DRIVE_REMOTE||mOwnedMetadataForceIsolated;
        const auto expectedCount=indexedMetadata?
            pane.tabs[tab].nameIndex().size():items.size();
        if(!force&&((listState.metadataPublished&&
                     listState.metadataCurrent(route,tab,expectedCount))||
                    mFileMetadata.inFlight(side,listState.metadataEpoch,route,tab)))
            return;
        std::vector<std::wstring> paths{};
        paths.reserve(expectedCount);
        if(indexedMetadata){
            for(auto const& item:pane.tabs[tab].nameIndex())
                paths.push_back(
                    item.isFileSystem()?item.parsingName:std::wstring{});
        }else{
            for(auto const& item:items)
                paths.push_back(
                    item.isFileSystem()?item.parsingName:std::wstring{});
        }
        const bool requestedForMetadataSort=listState.sortMode>1;
        const auto ticket=listState.beginMetadata(route,tab);
        fxfile::previewmetadata::FileMetadataController::Request request{};
        request.side=side;request.tab=tab;request.route=route;request.ticket=ticket;
        request.isolatedNetwork=isolatedNetwork;
        request.requireCompleteIndex=indexedMetadata;
        request.paths=std::move(paths);
        auto dispatch=DispatcherQueue();
        auto weak=get_weak();
        const bool started=mFileMetadata.start(
            std::move(request),
            [dispatch](fxfile::previewmetadata::FileMetadataController::UiTask task){
                try{return dispatch.TryEnqueue(
                    [task=std::move(task)]() mutable {task();});}
                catch(...){return false;}
            },
            [weak,requestedForMetadataSort](fxfile::previewmetadata::FileMetadataController::Completion completed){
                if(auto ui=weak.get()){
                    const int side=completed.side;
                    const auto tab=completed.tab;
                    const auto route=completed.route;
                    const auto ticket=completed.ticket;
                    const auto count=completed.metadata.size();
                    if(ui->mClosing||side<0||side>1)return;
                    auto const& pane=ui->ActiveWindowTab().model.panes[side];
                    if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||
                       tab>=pane.pending.size()||pane.active!=tab||
                       pane.routeIds[tab]!=route)return;
                    auto& current=ui->ActiveWindowTab().fileLists[side];
                    if(!current.acceptsMetadata(ticket,route,tab))return;
                    if(pane.pending[tab]){
                        // The worker settled even though this view is busy.
                        // Release only this ticket so a retained folder can
                        // request metadata when its navigation settles.
                        current.invalidateMetadata();
                        return;
                    }
                    auto const& snapshot=pane.tabs[tab].snapshot();
                    auto const& session=pane.tabs[tab];
                    const bool indexedComplete=
                        current.indexedMetadataSort&&
                        current.indexedNameProjection&&!current.indexToComplete&&
                        !snapshot.truncated&&
                        session.indexedFrontier()==snapshot.nextOffset&&
                        count==session.nameIndex().size()&&
                        count>fxfile::isolation::kMaxCompleteModelEntries;
                    const bool residentComplete=
                        !snapshot.baseOffset&&!snapshot.truncated&&
                        snapshot.residentEndOffset()==snapshot.nextOffset&&
                        snapshot.children.size()==count;
                    if(!indexedComplete&&!residentComplete){
                        current.invalidateMetadata();
                        return;
                    }
                    auto& state=ui->ActiveWindowTab().fileLists[side];
                    const bool ownsInfoPane=side==ui->ActiveWindowTab().model.activePane;
                    if(completed.error!=ERROR_SUCCESS){
                        state.invalidateMetadata();
                        if(indexedComplete){
                            state.indexedMetadataSort=false;
                            state.indexedNameProjection=false;
                            state.sortMode=0;
                            if(ownsInfoPane)ui->fileBar()->SetSortIndex(0);
                        }
                        ui->FillFiles(side);
                        if(!ownsInfoPane)return;
                        ui->UpdateFooterSummary();
                        // This read can still settle after the user returns to name sort.
                        if(requestedForMetadataSort&&!indexedComplete&&state.sortMode<=1)return;
                        ui->StatusText().Text(indexedComplete?
                            L"전체 메타데이터를 확인할 수 없어 정렬을 취소했습니다.":
                            completed.error==ERROR_TIMEOUT?
                            L"네트워크 파일 메타데이터 응답 시간이 초과되었습니다.":
                            L"파일 메타데이터를 가져오지 못했습니다.");
                        return;
                    }
                    state.metadata=std::move(completed.metadata);
                    state.metadataPublished=true;
                    ui->FillFiles(side);
                    // FillFiles suppresses SelectionChanged while it restores
                    // the same row. Refresh count and cache-only details.
                    if(!ownsInfoPane)return;
                    ui->UpdateFooterSummary();
                    if(state.sortMode>1)
                        ui->StatusText().Text(
                            L"파일 메타데이터 정렬을 적용했습니다.");
                }
            });
        if(!started){
            listState.invalidateMetadata();
            if(indexedMetadata){
                listState.indexedMetadataSort=false;
                listState.indexedNameProjection=false;
                listState.sortMode=0;
                if(side==ActiveWindowTab().model.activePane)
                    fileBar()->SetSortIndex(0);
                FillFiles(side);
                // The failed sort belongs to this list, not the active pane.
                if(side!=ActiveWindowTab().model.activePane)return;
                StatusText().Text(
                    L"전체 메타데이터를 준비할 수 없어 정렬을 취소했습니다.");
            }
        }
    }
    void MainWindow::ScheduleFileDetails(int side,bool force){
        auto const& pane=ActiveWindowTab().model.panes[side];
        if(pane.pending[pane.active])return;
        auto const route=pane.routeIds[pane.active];
        auto const tab=pane.active;
        auto const& snapshot=pane.tabs[tab].snapshot();
        auto const& items=snapshot.children;
        const auto requestedView=ActiveWindowTab().fileLists[side].viewMode;
        double raster=1.0;
        try{if(auto xr=RootShell().XamlRoot())raster=xr.RasterizationScale();}
        catch(...){raster=1.0;}
        const std::uint32_t baseVisual=requestedView==FileViewMode::Content?32:
            requestedView==FileViewMode::Tiles?48:
            requestedView==FileViewMode::ExtraLargeIcons?64:
            requestedView==FileViewMode::LargeIcons?64:
            requestedView==FileViewMode::MediumIcons?32:
            requestedView==FileViewMode::SmallIcons?20:16;
        const auto visualPixels=static_cast<std::uint32_t>((std::min)(64.0,
            (std::max)(16.0,baseVisual*raster+0.5)));
        const double thumbnailBase=requestedView==FileViewMode::ExtraLargeIcons?128.0:
            requestedView==FileViewMode::LargeIcons?96.0:48.0;
        const auto thumbnailPixels=static_cast<std::uint32_t>((std::min)(128.0,
            (std::max)(32.0,thumbnailBase*raster+0.5)));
        auto& listState=ActiveWindowTab().fileLists[side];
        if(!force&&listState.visualPixels==visualPixels&&
           listState.detailThumbnailPixels==thumbnailPixels&&
           listState.detailViewMode==requestedView&&
           (listState.isCurrent(route,tab,items.size())||
            mFileDetails.inFlight(side,listState.epoch,route,tab,items.size())))
            return;
        auto const& folder=pane.filesystemPaths[tab];
        if(snapshot.truncated||items.size()>1200)return;
        const bool shellProviderRoot=
            folder.empty()&&snapshot.folder.valid();
        bool isolatedPathAccess=false;
        if(!shellProviderRoot){
            std::wstring root;
            if(!fxfile::shelltransfer::transferDriveRoot(folder,root))return;
            const bool directUnc=
                root.size()>=2&&root[0]==L'\\'&&root[1]==L'\\';
            const auto driveType=directUnc?
                static_cast<UINT>(DRIVE_REMOTE):
                ::GetDriveTypeW(root.c_str());
            isolatedPathAccess=
                driveType==DRIVE_REMOVABLE||driveType==DRIVE_REMOTE||
                mOwnedNetworkDetailForce||mOwnedRemovableDetailForce;
            if(driveType!=DRIVE_FIXED&&!isolatedPathAccess)return;
        }
        std::vector<std::wstring> paths{};
        std::vector<std::wstring> shellParsingNames{};
        std::vector<std::uint8_t> folderHints{};
        paths.reserve(items.size());
        shellParsingNames.reserve(items.size());
        folderHints.reserve(items.size());
        for(auto const& item:items){
            paths.push_back(!shellProviderRoot&&item.isFileSystem()?
                item.parsingName:std::wstring{});
            shellParsingNames.push_back(shellProviderRoot?
                item.parsingName:std::wstring{});
            folderHints.push_back(item.isFolder()?1u:0u);
        }
        const auto ticket=listState.begin(route,tab);
        listState.visualPixels=visualPixels;
        listState.detailThumbnailPixels=thumbnailPixels;
        listState.detailViewMode=requestedView;
        fxfile::previewdetail::FileDetailController::Request request{};
        request.side=side;request.tab=tab;request.route=route;request.ticket=ticket;
        request.viewMode=requestedView;request.visualPixels=visualPixels;
        request.thumbnailPixels=thumbnailPixels;
        request.isolatedPathAccess=isolatedPathAccess;
        request.shellProviderRoot=shellProviderRoot;
        request.paths=std::move(paths);
        request.shellParsingNames=std::move(shellParsingNames);
        request.folderHints=std::move(folderHints);
        auto dispatch=DispatcherQueue();
        auto weak=get_weak();
        const bool started=mFileDetails.start(
            std::move(request),
            [dispatch](fxfile::previewdetail::FileDetailController::UiTask task){
                try{return dispatch.TryEnqueue(
                    [task=std::move(task)]() mutable {task();});}
                catch(...){return false;}
            },
            [weak,requestedView](fxfile::previewdetail::FileDetailController::Completion completed){
                if(auto ui=weak.get()){
                    const int side=completed.side;
                    const auto tab=completed.tab;
                    const auto route=completed.route;
                    const auto ticket=completed.ticket;
                    auto const count=completed.details.size();
                    if(ui->mClosing||side<0||side>1)return;
                    auto const& pane=ui->ActiveWindowTab().model.panes[side];
                    if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||
                       tab>=pane.pending.size()||pane.active!=tab||
                       pane.routeIds[tab]!=route||pane.pending[tab])return;
                    if(ui->ActiveWindowTab().fileLists[side].viewMode!=requestedView||
                       !ui->ActiveWindowTab().fileLists[side].accepts(
                           ticket,route,tab)||
                       pane.tabs[tab].snapshot().children.size()!=count)return;
                    ui->ActiveWindowTab().fileLists[side].details=
                        std::move(completed.details);
                    ui->FillFiles(side);
                    if(side==ui->ActiveWindowTab().model.activePane)
                        ui->UpdateFileInfoPane();
                    ui->CaptureOwnedNetworkVisualIfReady();
                }
            });
        if(!started)listState.invalidateDetails();
    }
    void MainWindow::OnNameColumnWidthChanged(
        IInspectable const& sender,
        Microsoft::UI::Xaml::Controls::Primitives::RangeBaseValueChangedEventArgs const&){
        auto slider=sender.try_as<Slider>();
        if(!slider)return;
        const auto name=slider.Name();
        int side=name==L"LeftNameWidthSlider"?0:
                 name==L"RightNameWidthSlider"?1:-1;
        if(side<0)return;
        auto width=slider.Value();
        if(width<120||width>360)return;
        ActiveWindowTab().fileLists[side].nameColumnWidth=width;
        if(mColumnControlsReady)ApplyDetailColumnLayout(side);
    }
    void MainWindow::OnDetailColumnResizePointerPressed(
        IInspectable const&,
        Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
        const auto point=args.GetCurrentPoint(RootShell());
        // A secondary mouse press must not take over the resize handle.
        if(point.PointerDeviceType()==winrt::Microsoft::UI::Input::PointerDeviceType::Mouse&&
           point.Properties().PointerUpdateKind()!=
               winrt::Microsoft::UI::Input::PointerUpdateKind::LeftButtonPressed)return;
        const auto position=point.Position();
        const bool diagnostic=
            ::GetEnvironmentVariableW(
                L"FLYEXPLORER_COLUMN_RESIZE_DIAGNOSTIC",nullptr,0)>0;
        if(diagnostic)StatusText().Text(L"RESIZE_PRESS");
        int side=-1;
        int column=-1;
        auto hitThumb=[&](
            int candidateSide,
            int candidateColumn,
            Microsoft::UI::Xaml::FrameworkElement const& thumb){
            if(thumb.Visibility()!=Visibility::Visible||
               thumb.ActualWidth()<=0.0||thumb.ActualHeight()<=0.0)return false;
            const auto origin=thumb.TransformToVisual(RootShell()).TransformPoint(
                Windows::Foundation::Point{0.0f,0.0f});
            // Match the visible Thumb's hit rectangle and its fixed cursor.
            constexpr double pad=0.0;
            if(position.X<origin.X-pad||
               position.X>origin.X+thumb.ActualWidth()+pad||
               position.Y<origin.Y-pad||
               position.Y>origin.Y+thumb.ActualHeight()+pad)return false;
            side=candidateSide;
            column=candidateColumn;
            return true;
        };
        if(!hitThumb(0,0,LeftNameColumnResizeThumb())&&
           !hitThumb(0,1,LeftTypeColumnResizeThumb())&&
           !hitThumb(0,2,LeftSizeColumnResizeThumb())&&
           !hitThumb(1,0,RightNameColumnResizeThumb())&&
           !hitThumb(1,1,RightTypeColumnResizeThumb())&&
           !hitThumb(1,2,RightSizeColumnResizeThumb())){
            if(diagnostic)StatusText().Text(L"RESIZE_MISS");
            return;
        }
        if(diagnostic)StatusText().Text(
            hstring(L"RESIZE_HIT "+std::to_wstring(side)+L","+
                std::to_wstring(column)));
        // Input may already be queued through release when this event runs.
        // Anchor the drag to the press event, not the OS cursor's later position.
        HWND window{};
        if(FAILED(get_strong().as<::IWindowNative>()->get_WindowHandle(&window)))return;
        POINT clientOrigin{};
        if(!::ClientToScreen(window,&clientOrigin))return;
        double raster=1.0;
        if(auto xr=RootShell().XamlRoot())raster=xr.RasterizationScale();
        if(raster<=0.0)raster=1.0;
        const auto rootOrigin=RootShell().TransformToVisual(
            Content().as<UIElement>()).TransformPoint({0.0f,0.0f});
        if(ActiveWindowTab().model.activePane!=side)ActivatePane(side);
        // The timer must never resize whichever workspace happens to be
        // active after a later WindowTab/PaneTab/pane transition.
        auto const& pane=ActiveWindowTab().model.panes[side];
        if(pane.active>=pane.routeIds.size())return;
        mDetailColumnPointerWindowIdentity=ActiveWindowTab().identity;
        mDetailColumnPointerPaneTab=pane.active;
        mDetailColumnPointerRoute=pane.routeIds[pane.active];
        mDetailColumnPointerId=args.Pointer().PointerId();
        mDetailColumnPointerDrag=true;
        mDetailColumnPointerSide=side;
        mDetailColumnPointerColumn=column;
        mDetailColumnPointerLastScreenX=clientOrigin.x+static_cast<LONG>(
            std::lround((rootOrigin.X+position.X)*raster));
        if(mDetailColumnDragTimer)mDetailColumnDragTimer.Stop();
        auto timer=DispatcherQueue().CreateTimer();
        mDetailColumnDragTimer=timer;
        timer.Interval(std::chrono::milliseconds(16));
        auto weak=get_weak();
        timer.Tick([weak](auto const& sender,auto const&){
            auto ui=weak.get();
            if(!ui||sender!=ui->mDetailColumnDragTimer)return;
            if(!ui->mDetailColumnPointerDrag){
                if(ui->mDetailColumnDragTimer)ui->mDetailColumnDragTimer.Stop();
                return;
            }
            if((::GetAsyncKeyState(VK_LBUTTON)&0x8000)==0){
                ui->ApplyDetailColumnPointerPosition();
                ui->mDetailColumnPointerDrag=false;
                ui->mDetailColumnPointerSide=-1;
                ui->mDetailColumnPointerColumn=-1;
                if(ui->mDetailColumnDragTimer)ui->mDetailColumnDragTimer.Stop();
                return;
            }
            ui->ApplyDetailColumnPointerPosition();
        });
        timer.Start();
        args.Handled(true);
    }
    void MainWindow::ApplyDetailColumnPointerPosition()
    {
        if(!mDetailColumnPointerDrag)return;
        // PX10: queued ticks and release callbacks may outlive the initiating
        // workspace, pane or folder tab. Reject them before any width write.
        if(mClosing||
           mDetailColumnPointerSide<0||mDetailColumnPointerSide>1||
           mDetailColumnPointerColumn<0||mDetailColumnPointerColumn>2||
           ActiveWindowTab().identity!=mDetailColumnPointerWindowIdentity||
           ActiveWindowTab().model.activePane!=mDetailColumnPointerSide||
           ActiveWindowTab().model.panes[mDetailColumnPointerSide].active!=
               mDetailColumnPointerPaneTab||
           mDetailColumnPointerPaneTab>=
               ActiveWindowTab().model.panes[mDetailColumnPointerSide].routeIds.size()||
           ActiveWindowTab().model.panes[mDetailColumnPointerSide].
               routeIds[mDetailColumnPointerPaneTab]!=mDetailColumnPointerRoute||
           ActiveWindowTab().fileLists[mDetailColumnPointerSide].viewMode!=
               FileViewMode::Details||
           DetailLayoutProfile(mDetailColumnPointerSide)<
               (mDetailColumnPointerColumn==0?2:
                mDetailColumnPointerColumn==1?3:1)){
            mDetailColumnPointerDrag=false;
            mDetailColumnPointerSide=-1;
            mDetailColumnPointerColumn=-1;
            if(mDetailColumnDragTimer)mDetailColumnDragTimer.Stop();
            return;
        }
        POINT next{};
        if(!::GetCursorPos(&next))return;
        double raster=1.0;
        try{
            if(auto xr=RootShell().XamlRoot())
                raster=xr.RasterizationScale();
        }catch(...){raster=1.0;}
        if(raster<=0.0)raster=1.0;
        const auto delta=
            static_cast<double>(next.x-mDetailColumnPointerLastScreenX)/
            raster;
        if(std::abs(delta)<0.25)return;
        mDetailColumnPointerLastScreenX=next.x;
        auto& state=ActiveWindowTab().fileLists[
            mDetailColumnPointerSide];
        if(mDetailColumnPointerColumn==0)
            state.nameColumnWidth=(std::clamp)(
                state.nameColumnWidth+delta,120.0,360.0);
        else if(mDetailColumnPointerColumn==1)
            state.typeColumnWidth=(std::clamp)(
                state.typeColumnWidth+delta,96.0,320.0);
        else if(mDetailColumnPointerColumn==2)
            state.sizeColumnWidth=(std::clamp)(
                state.sizeColumnWidth+delta,64.0,180.0);
        ApplyDetailColumnLayout(mDetailColumnPointerSide);
        if(::GetEnvironmentVariableW(
               L"FLYEXPLORER_COLUMN_RESIZE_DIAGNOSTIC",nullptr,0)>0)
            StatusText().Text(
                hstring(L"RESIZE_MOVE "+std::to_wstring(delta)));
    }
    LRESULT CALLBACK MainWindow::OnDetailColumnCursorMessage(
        HWND hwnd,UINT message,WPARAM wParam,LPARAM lParam,
        UINT_PTR subclassId,DWORD_PTR refData){
        auto ui=reinterpret_cast<MainWindow*>(refData);
        if(message==WM_NCDESTROY){
            // The HWND may be destroyed before Closed runs. Drop the native
            // callback while the WinUI implementation still exists.
            ::RemoveWindowSubclass(
                hwnd,&MainWindow::OnDetailColumnCursorMessage,subclassId);
            if(ui){
                ui->mDetailColumnHoverSubclassInstalled=false;
                ui->mDetailColumnHoverHwnd=nullptr;
            }
        }else if(message==WM_SETCURSOR&&ui){
            ++ui->mL08HoverCursorMessages;
            if(LOWORD(lParam)==HTCLIENT&&
               ui->ApplyDetailColumnHoverCursor()){
                // Only a positive owned Thumb hit may consume the message.
                return TRUE;
            }
        }
        return ::DefSubclassProc(hwnd,message,wParam,lParam);
    }
    LRESULT CALLBACK MainWindow::OnDetailColumnInputCursorMessage(
        HWND hwnd,UINT message,WPARAM wParam,LPARAM lParam,
        UINT_PTR subclassId,DWORD_PTR refData){
        auto ui=reinterpret_cast<MainWindow*>(refData);
        if(message==WM_NCDESTROY){
            // WinUI can replace its child input HWND during its lifetime.
            ::RemoveWindowSubclass(
                hwnd,&MainWindow::OnDetailColumnInputCursorMessage,subclassId);
            if(ui&&ui->mDetailColumnInputHwnd==hwnd){
                ui->mDetailColumnInputHwnd=nullptr;
                ui->mDetailColumnInputSubclassInstalled=false;
            }
        }else if(message==WM_SETCURSOR&&ui){
            ++ui->mL08HoverCursorMessages;
            if(LOWORD(lParam)==HTCLIENT&&
               ui->ApplyDetailColumnHoverCursor()){
                // The real input child, not AppWindow, owns this cursor update.
                return TRUE;
            }
        }
        return ::DefSubclassProc(hwnd,message,wParam,lParam);
    }
    void MainWindow::UpdateDetailColumnInputSite(bool gripHovered){
        HWND candidate{};
        if(gripHovered&&mDetailColumnHoverHwnd){
            POINT screen{};
            if(::GetCursorPos(&screen)){
                auto hit=::WindowFromPoint(screen);
                if(hit&&hit!=mDetailColumnHoverHwnd&&
                   ::IsChild(mDetailColumnHoverHwnd,hit)){
                    DWORD pid{};
                    const auto thread=::GetWindowThreadProcessId(hit,&pid);
                    // Never subclass arbitrary processes or another UI thread.
                    if(pid==::GetCurrentProcessId()&&
                       thread==::GetCurrentThreadId())candidate=hit;
                }
            }
        }
        if(candidate!=mDetailColumnInputHwnd){
            if(mDetailColumnInputSubclassInstalled&&mDetailColumnInputHwnd&&
               ::IsWindow(mDetailColumnInputHwnd))
                ::RemoveWindowSubclass(
                    mDetailColumnInputHwnd,
                    &MainWindow::OnDetailColumnInputCursorMessage,
                    kDetailColumnInputSubclassId);
            mDetailColumnInputHwnd=nullptr;
            mDetailColumnInputSubclassInstalled=false;
            if(candidate&&::SetWindowSubclass(
                    candidate,&MainWindow::OnDetailColumnInputCursorMessage,
                    kDetailColumnInputSubclassId,
                    reinterpret_cast<DWORD_PTR>(this))){
                mDetailColumnInputHwnd=candidate;
                mDetailColumnInputSubclassInstalled=true;
            }
        }
        if(candidate&&mDetailColumnInputSubclassInstalled){
            // A stationary hover produces no further WM_SETCURSOR.
            // Ask only our own same-thread input child to refresh it if the
            // independently observed system cursor is still the class arrow.
            CURSORINFO info{};
            info.cbSize=sizeof(info);
            auto sizewe=::LoadCursorW(nullptr,IDC_SIZEWE);
            if(sizewe&&::GetCursorInfo(&info)&&info.hCursor!=sizewe)
                ::SendMessageW(
                    candidate,WM_SETCURSOR,
                    reinterpret_cast<WPARAM>(candidate),
                    MAKELPARAM(HTCLIENT,WM_MOUSEMOVE));
        }
    }
    bool MainWindow::ApplyDetailColumnHoverCursor(){
        mL08HoverLastReason=L"not-ready";
        if(mClosing||!mColumnControlsReady||mDetailColumnPointerDrag||
           !mDetailColumnHoverHwnd)return false;
        mL08HoverLastReason=L"not-foreground";
        if(::GetForegroundWindow()!=mDetailColumnHoverHwnd)return false;
        POINT physical{};
        mL08HoverLastReason=L"cursor-to-client";
        if(!::GetCursorPos(&physical)||
           !::ScreenToClient(mDetailColumnHoverHwnd,&physical))return false;
        try{
            mL08HoverLastReason=L"no-xaml-root";
            const auto root=RootShell();
            const auto xr=root.XamlRoot();
            if(!xr)return false;
            mL08HoverLastReason=L"invalid-raster";
            const auto raster=xr.RasterizationScale();
            if(raster<=0.0)return false;
            mL08HoverLastReason=L"geometry";
            const auto rootOrigin=root.TransformToVisual(
                Content().as<UIElement>()).TransformPoint({0.0f,0.0f});
            const double x=physical.x/raster-rootOrigin.X;
            const double y=physical.y/raster-rootOrigin.Y;
            mL08HoverLastX=static_cast<LONG>(std::lround(x));
            mL08HoverLastY=static_cast<LONG>(std::lround(y));
            const auto nameGrip=LeftNameColumnResizeThumb();
            const auto nameOrigin=nameGrip.TransformToVisual(root).TransformPoint(
                Windows::Foundation::Point{0.0f,0.0f});
            mL08HoverLeftNameX=static_cast<LONG>(std::lround(nameOrigin.X));
            mL08HoverLeftNameY=static_cast<LONG>(std::lround(nameOrigin.Y));
            mL08HoverLeftNameW=static_cast<LONG>(std::lround(nameGrip.ActualWidth()));
            mL08HoverLeftNameH=static_cast<LONG>(std::lround(nameGrip.ActualHeight()));
            const auto inside=[&](Microsoft::UI::Xaml::FrameworkElement const& thumb){
                if(thumb.Visibility()!=Visibility::Visible||
                   thumb.ActualWidth()<=0.0||thumb.ActualHeight()<=0.0)return false;
                const auto origin=thumb.TransformToVisual(root).TransformPoint(
                    Windows::Foundation::Point{0.0f,0.0f});
                return x>=origin.X&&x<=origin.X+thumb.ActualWidth()&&
                       y>=origin.Y&&y<=origin.Y+thumb.ActualHeight();
            };
            mL08HoverLastReason=L"outside-grips";
            if(inside(LeftNameColumnResizeThumb())||
               inside(LeftTypeColumnResizeThumb())||
               inside(LeftSizeColumnResizeThumb())||
               inside(RightNameColumnResizeThumb())||
               inside(RightTypeColumnResizeThumb())||
               inside(RightSizeColumnResizeThumb())){
                auto cursor=::LoadCursorW(nullptr,IDC_SIZEWE);
                if(cursor){
                    ++mL08HoverMatches;
                    if(::GetCursor()!=cursor)::SetCursor(cursor);
                    mL08HoverLastReason=L"sizewe-set";
                    return true;
                }
            }
        }catch(...){
            mL08HoverLastReason=L"geometry-exception";
            // Cursor appearance must not affect file operations or teardown.
        }
        return false;
    }
    void MainWindow::OnDetailColumnResizePointerMoved(
        IInspectable const&,
        Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&){
        // Drag movement remains driven by mDetailColumnDragTimer.
    }
    void MainWindow::OnDetailColumnResizePointerReleased(
        IInspectable const&,
        Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
        if(!mDetailColumnPointerDrag||
           args.Pointer().PointerId()!=mDetailColumnPointerId)return;
        // Flush movement shorter than one timer tick, including the final tail.
        ApplyDetailColumnPointerPosition();
        mDetailColumnPointerDrag=false;
        mDetailColumnPointerSide=-1;
        mDetailColumnPointerColumn=-1;
        if(mDetailColumnDragTimer)mDetailColumnDragTimer.Stop();
        args.Handled(true);
    }
    void MainWindow::OnDetailColumnResizePointerCaptureLost(
        IInspectable const&,
        Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&){
        if(!mDetailColumnPointerDrag&&mDetailColumnDragTimer)
            mDetailColumnDragTimer.Stop();
    }
    void MainWindow::OnNameFilterChanged(
        IInspectable const& sender,
        Microsoft::UI::Xaml::Controls::TextChangedEventArgs const&){
        if(mClosing||!mColumnControlsReady)return;
        const auto input=sender.try_as<TextBox>();
        if(!input)return;
        const auto name=input.Name();
        const int side=name==L"LeftNameFilterBox"?0:
                       name==L"RightNameFilterBox"?1:-1;
        if(side<0)return;
        ApplyNameFilter(side,std::wstring(input.Text().c_str()));
    }
    void MainWindow::ApplyNameFilter(int side,std::wstring text)
    {
        if(text.size()>fxfile::filterrules::Store::kMaxMasks)return;
        auto& state=ActiveWindowTab().fileLists[side];
        auto const& pane=ActiveWindowTab().model.panes[side];
        auto const& session=pane.tabs[pane.active];
        auto const& snapshot=session.snapshot();
        if(state.filenameFilter==text)return;
        const auto completeLimit=static_cast<std::size_t>(
            fxfile::isolation::kMaxCompleteModelEntries);
        const bool beyondComplete=
            snapshot.nextOffset>completeLimit||
            (snapshot.nextOffset==completeLimit&&snapshot.truncated);
        // The resident page can be behind a complete name index after
        // navigating backward. Reuse that index without rereading pages.
        const bool indexNeedsPage=snapshot.truncated||
            session.indexedFrontier()!=snapshot.nextOffset||
            (state.indexedMetadataSort&&
             snapshot.nextOffset>fxfile::previewmetadata::kMaxIndexedMetadataEntries);
        state.filenameFilter=std::move(text);
        state.visibleCount=160;
        if(beyondComplete&&!state.filenameFilter.empty()){
            state.indexedNameProjection=true;
            state.indexToComplete=indexNeedsPage;
        }else if(state.filenameFilter.empty()){
            state.indexedNameProjection=
                beyondComplete&&(state.indexedNameSort||state.indexedMetadataSort);
            state.indexToComplete=state.indexedNameProjection&&indexNeedsPage;
        }else{
            state.indexedNameProjection=false;
            state.indexToComplete=false;
        }
        FillFiles(side);
        UpdateSelectionChrome();
        if(side==ActiveWindowTab().model.activePane)UpdateFooterSummary();
        if(state.indexedNameProjection){
            if(state.indexToComplete)
                QueueNextFolderPage(side,true);
            else if(side==ActiveWindowTab().model.activePane)
                StatusText().Text(L"전체 이름 인덱스에 필터를 적용했습니다.");
        }else if(!state.filenameFilter.empty()&&
                (snapshot.baseOffset||
                 snapshot.residentEndOffset()<snapshot.nextOffset||
                 snapshot.truncated)){
            QueueNextFolderPage(side,true);
        }else if(state.filenameFilter.empty()&&state.sortMode==0){
            state.streamToComplete=false;
            state.indexToComplete=false;
        }
    }
    void MainWindow::OnLoadMoreFiles(
        IInspectable const& sender,Microsoft::UI::Xaml::RoutedEventArgs const&){
        if(mClosing)return;
        auto const button=sender.try_as<Button>();
        if(!button)return;
        const auto label=button.Name();
        const int side=label==L"LeftLoadMoreButton"?0:
                       label==L"RightLoadMoreButton"?1:-1;
        if(side<0||(side==1&&!ActiveWindowTab().model.split))return;
        auto const& pane=ActiveWindowTab().model.panes[side];
        if(pane.pending[pane.active])return;
        auto& state=ActiveWindowTab().fileLists[side];
        if(state.visibleRoute!=pane.routeIds[pane.active]||
           state.visibleTab!=pane.active)return;
        const auto available=state.displayableCount;
        auto const& session=pane.tabs[pane.active];
        auto const& snapshot=session.snapshot();
        // An active full-index projection can display entries outside the
        // resident Shell page. Showing those rows must not re-enumerate it.
        const bool indexedProjection=state.indexedNameProjection&&
            !state.indexToComplete&&session.indexedFrontier()==snapshot.nextOffset&&
            (state.sortMode<=1||(state.indexedMetadataSort&&!snapshot.truncated&&
             state.metadataCurrent(pane.routeIds[pane.active],pane.active,
                                   session.nameIndex().size())));
        const bool resumeNameIndex=indexedProjection&&snapshot.truncated&&
            !state.fullModelLimitReached;
        const bool hasForward=resumeNameIndex||(!indexedProjection&&
            (snapshot.residentEndOffset()<snapshot.nextOffset||snapshot.truncated));
        if(state.visibleCount<available){
            state.visibleCount=(std::min)(available,state.visibleCount+160);
            FillFiles(side); // Selection is restored using real parsing paths.
            if(state.visibleCount>=available&&hasForward)
                QueueNextFolderPage(side,state.indexToComplete||resumeNameIndex);
            return;
        }
        if(resumeNameIndex){
            // A retry must not keep inflating the budget if the async
            // request repeatedly fails before any new rows are available.
            const auto previousVisibleCount=state.visibleCount;
            state.visibleCount=(std::max)(previousVisibleCount,available+160);
            if(!QueueNextFolderPage(side,true))
                state.visibleCount=previousVisibleCount;
            return;
        }
        if(hasForward){
            const auto previousVisibleCount=state.visibleCount;
            state.visibleCount+=160;
            if(!QueueNextFolderPage(side,state.indexToComplete))
                state.visibleCount=previousVisibleCount;
        }
    }
    void MainWindow::OnLoadPreviousFiles(
        IInspectable const& sender,Microsoft::UI::Xaml::RoutedEventArgs const&){
        if(mClosing)return;
        auto const button=sender.try_as<Button>();
        if(!button)return;
        const auto label=button.Name();
        const int side=label==L"LeftLoadPreviousButton"?0:
                       label==L"RightLoadPreviousButton"?1:-1;
        if(side<0||(side==1&&!ActiveWindowTab().model.split))return;
        auto& pane=ActiveWindowTab().model.panes[side];
        if(pane.pending[pane.active])return;
        auto& state=ActiveWindowTab().fileLists[side];
        if(state.visibleRoute!=pane.routeIds[pane.active]||
           state.visibleTab!=pane.active)return;
        auto const& snapshot=pane.tabs[pane.active].snapshot();
        if(!snapshot.baseOffset)return;
        state.streamToComplete=false;
        const auto id=mShellNavigation->submitPreviousPage(
            ActiveWindowTab().model,side);
        if(side!=ActiveWindowTab().model.activePane)return;
        if(id){
            UpdateNavigationChrome();
            StatusText().Text(L"폴더의 이전 항목 창을 불러오는 중입니다.");
        }else
            StatusText().Text(L"이전 항목 창을 불러올 수 없습니다.");
    }
    double MainWindow::DetailPaneWidth(int side) const
    {
        const double nav=mShellWidth<1040.0?156.0:188.0;
        // The opt-in Details pane consumes real width inside this shell grid.
        // Without subtracting it, two narrow file panes retain extra columns
        // and render filenames and sizes into the same visible pixels.
        const double details=ActiveWindowTab().fileInfoPaneVisible?260.0:0.0;
        // Grid padding (8 + 8) and the fixed divider column (1).
        const double content=(std::max)(0.0,mShellWidth-nav-17.0-details);
        auto const& workspace=ActiveWindowTab();
        if(!workspace.model.split)return side==0?content:0.0;
        const double ratio=static_cast<double>((std::clamp)(
            workspace.splitPermille,300u,700u))/1000.0;
        return content*(side==0?ratio:1.0-ratio);
    }
    int MainWindow::DetailLayoutProfile(int side) const
    {
        const double pane=DetailPaneWidth(side);
        if(pane<250.0)return 0;
        if(pane<340.0)return 1;
        if(pane<500.0)return 2;
        return 3;
    }
    std::array<GridLength,4> MainWindow::DetailColumnWidths(int side) const
    {
        const int profile=DetailLayoutProfile(side);
        auto const& state=ActiveWindowTab().fileLists[side];
        constexpr double nameMin=120.0,typeMin=96.0,sizeMin=64.0,dateMin=112.0;
        // The header has horizontal margins and the list can have a scroll
        // gutter. Keep preferences intact; only displayed widths are fitted.
        const double available=(std::max)(0.0,DetailPaneWidth(side)-16.0);
        const auto name=(std::clamp)(state.nameColumnWidth,nameMin,360.0);
        const auto type=(std::clamp)(state.typeColumnWidth,typeMin,320.0);
        const auto size=(std::clamp)(state.sizeColumnWidth,sizeMin,180.0);
        auto px=[](double width){return GridLength{width,GridUnitType::Pixel};};
        const GridLength star{1.0,GridUnitType::Star};
        if(profile==0)return {star,px(0.0),px(0.0),px(0.0)};
        if(profile==1)return {star,px(0.0),px((std::min)(size,available-nameMin)),px(0.0)};

        // Share only the surplus beyond each visible column's minimum. In
        // profile 2 the type column receives the rest; in 3 the date does.
        auto fit=[&](double requested,double minimum,double totalMinimum,
                     double requestedSurplus){
            if(requestedSurplus<=0.0)return minimum;
            const double scale=(std::clamp)((available-totalMinimum)/requestedSurplus,0.0,1.0);
            return minimum+(requested-minimum)*scale;
        };
        if(profile==2){
            const double wantedName=(std::min)(name,220.0);
            const double surplus=(wantedName-nameMin)+(size-sizeMin);
            const double minimum=nameMin+typeMin+sizeMin;
            return {px(fit(wantedName,nameMin,minimum,surplus)),star,
                    px(fit(size,sizeMin,minimum,surplus)),px(0.0)};
        }
        const double surplus=(name-nameMin)+(type-typeMin)+(size-sizeMin);
        const double minimum=nameMin+typeMin+sizeMin+dateMin;
        return {px(fit(name,nameMin,minimum,surplus)),
                px(fit(type,typeMin,minimum,surplus)),
                px(fit(size,sizeMin,minimum,surplus)),star};
    }
    void MainWindow::ApplyDetailColumnLayout(int side)
    {
        const auto widths=DetailColumnWidths(side);
        auto name=side==0?LeftNameHeaderColumn():RightNameHeaderColumn();
        auto type=side==0?LeftTypeHeaderColumn():RightTypeHeaderColumn();
        auto size=side==0?LeftSizeHeaderColumn():RightSizeHeaderColumn();
        auto date=side==0?LeftDateHeaderColumn():RightDateHeaderColumn();
        name.Width(widths[0]);type.Width(widths[1]);size.Width(widths[2]);date.Width(widths[3]);

        const auto profile=DetailLayoutProfile(side);
        auto setThumbVisibility=[&](
            auto const& nameThumb,auto const& typeThumb,auto const& sizeThumb){
            nameThumb.Visibility(
                profile>=2?Visibility::Visible:Visibility::Collapsed);
            typeThumb.Visibility(
                profile>=3?Visibility::Visible:Visibility::Collapsed);
            sizeThumb.Visibility(
                profile>=1?Visibility::Visible:Visibility::Collapsed);
        };
        if(side==0)setThumbVisibility(
            LeftNameColumnResizeThumb(),LeftTypeColumnResizeThumb(),
            LeftSizeColumnResizeThumb());
        else setThumbVisibility(
            RightNameColumnResizeThumb(),RightTypeColumnResizeThumb(),
            RightSizeColumnResizeThumb());

        auto view=side==0?LeftFiles():RightFiles();
        for(auto const& item:view.Items()){
            auto row=item.try_as<ListViewItem>();
            if(!row)continue;
            auto grid=row.Content().try_as<Grid>();
            if(!grid||grid.ColumnDefinitions().Size()!=4)continue;
            for(std::uint32_t column=0;column<4;++column)
                grid.ColumnDefinitions().GetAt(column).Width(widths[column]);
        }
    }

    void MainWindow::ToggleListDisplay(int option)
    {
        if(option<0||option>3)return;
        const int side=ActiveWindowTab().model.activePane;
        auto& state=ActiveWindowTab().fileLists[side];
        if(option==0)state.showSelectionCheckboxes=!state.showSelectionCheckboxes;
        else if(option==1)state.compactRows=!state.compactRows;
        else if(option==2)state.showFileExtensions=!state.showFileExtensions;
        else state.showHiddenItems=!state.showHiddenItems;
        fileBar()->SetListDisplayState(
            state.showSelectionCheckboxes,state.compactRows,
            state.showFileExtensions,state.showHiddenItems);
        // FillFiles restores real selections by Shell parsing identity.
        FillFiles(side);
        UpdateSelectionChrome();
        UpdateFooterSummary();
        StatusText().Text(option==0?
            L"현재 창의 선택 확인란 표시를 변경했습니다.":
            option==1?L"현재 창의 목록 간격을 변경했습니다.":
            option==2?(state.showFileExtensions?
                L"현재 창의 파일 확장명을 표시합니다.":
                L"현재 창의 파일 확장명을 숨깁니다."):
            state.showHiddenItems?L"현재 창의 숨김 항목을 표시합니다.":
                                  L"현재 창의 숨김 항목을 숨깁니다.");
    }
    void MainWindow::ToggleGroupByType(){ToggleGroupMode(1);}
    void MainWindow::ToggleGroupMode(int choice)
    {
        if(choice<1||choice>4)return;
        const int side=ActiveWindowTab().model.activePane;
        if(side<0||side>1)return;
        auto& state=ActiveWindowTab().fileLists[side];
        if(state.viewMode!=FileViewMode::Details){
            StatusText().Text(L"그룹화는 자세히 보기에서만 사용할 수 있습니다.");
            fileBar()->SetGroupState(0);
            return;
        }
        const auto mode=static_cast<fxfile::filegroup::Mode>(choice-1);
        const bool off=state.groupByType&&state.groupMode==mode;
        if(off){
            state.groupTabCache.disable();
            state.groupByType=false;
            state.groupCollapse.resetFor(0,0,side);
        }else{
            state.groupTabCache.choose(mode);
            state.groupMode=mode;
            state.groupByType=state.groupTabCache.enabled();
            state.groupCollapse=state.groupTabCache.collapse();
        }
        FillFiles(side);
        fileBar()->SetGroupState(state.groupByType?
            static_cast<int>(state.groupMode)+1:0);
        UpdateSelectionChrome();
        UpdateFooterSummary();
        if(state.groupByType)
            StatusText().Text(L"현재 창의 파일을 선택한 기준으로 그룹화했습니다.");
        ScheduleOwnedF05VisualCapture(off?L"off":
            choice==1?L"type":choice==2?L"name":
            choice==3?L"size":L"month");
    }
    void MainWindow::UpdateViewPresentation(int side)
    {
        auto view=side==0?LeftFiles():RightFiles();
        auto header=side==0?LeftDetailsHeader():RightDetailsHeader();
        auto const& display=ActiveWindowTab().fileLists[side];
        view.IsMultiSelectCheckBoxEnabled(display.showSelectionCheckboxes);
        const auto viewMode=display.viewMode;
        const bool details=viewMode==FileViewMode::Details;
        header.Height(details?24.0:0.0);
        const auto visibility=details?Visibility::Visible:Visibility::Collapsed;
        if(side==0){
            LeftNameSortButton().Visibility(visibility);LeftTypeSortButton().Visibility(visibility);
            LeftSizeSortButton().Visibility(visibility);LeftDateSortButton().Visibility(visibility);
        }else{
            RightNameSortButton().Visibility(visibility);RightTypeSortButton().Visibility(visibility);
            RightSizeSortButton().Visibility(visibility);RightDateSortButton().Visibility(visibility);
        }
        const int panel=viewMode==FileViewMode::SmallIcons?1:
                        viewMode==FileViewMode::MediumIcons?2:
                        viewMode==FileViewMode::LargeIcons?3:
                        viewMode==FileViewMode::ExtraLargeIcons?4:
                        viewMode==FileViewMode::Tiles?5:0;
        // The two XAML lists are reused when switching window tabs. Cache
        // what each physical list actually owns, not what a tab last saw.
        if(mAppliedItemsPanels[side]!=panel){
            const wchar_t* key=panel==1?L"ExplorerSmallIconsItemsPanel":
                               panel==2?L"ExplorerMediumIconsItemsPanel":
                               panel==3?L"ExplorerLargeIconsItemsPanel":
                               panel==4?L"ExplorerExtraLargeIconsItemsPanel":
                               panel==5?L"ExplorerTilesItemsPanel":
                                        L"ExplorerVerticalItemsPanel";
            try{
                view.ItemsPanel(RootShell().Resources().Lookup(
                    winrt::box_value(key)).as<ItemsPanelTemplate>());
                mAppliedItemsPanels[side]=panel;
            }catch(...){ }
        }
        if(details)ApplyDetailColumnLayout(side);
    }
    void MainWindow::UpdateSortPresentation(int side)
    {
        const int sort=ActiveWindowTab().fileLists[side].sortMode;
        auto decorate=[&](Button const& button,std::wstring label,int asc,int desc){
            if(sort==asc)label+=L" \u2191";else if(sort==desc)label+=L" \u2193";
            button.Content(winrt::box_value(hstring(label)));
            Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(button,hstring(label+L" \uC815\uB82C"));
        };
        if(side==0){
            decorate(LeftNameSortButton(),L"\uC774\uB984",0,1);decorate(LeftTypeSortButton(),L"\uC720\uD615",4,5);
            decorate(LeftSizeSortButton(),L"\uD06C\uAE30",6,2);decorate(LeftDateSortButton(),L"\uC218\uC815 \uB0A0\uC9DC",7,3);
        }else{
            decorate(RightNameSortButton(),L"\uC774\uB984",0,1);decorate(RightTypeSortButton(),L"\uC720\uD615",4,5);
            decorate(RightSizeSortButton(),L"\uD06C\uAE30",6,2);decorate(RightDateSortButton(),L"\uC218\uC815 \uB0A0\uC9DC",7,3);
        }
    }
    void MainWindow::OnHeaderSortClicked(IInspectable const& sender,RoutedEventArgs const&)
    {
        auto button=sender.try_as<Button>();if(mClosing||!button||!button.Tag())return;
        const auto tag=std::wstring(winrt::unbox_value<hstring>(button.Tag()).c_str());
        if(tag.size()!=3||tag[1]!=L','||tag[0]<L'0'||tag[0]>L'1'||tag[2]<L'0'||tag[2]>L'3')return;
        const int side=tag[0]-L'0',column=tag[2]-L'0';
        // A queued header click can outlive the split or Details view.
        // UpdateSort targets the active pane, so a rejected activation
        // must not apply the hidden pane's column to the visible pane.
        const auto& tab=ActiveWindowTab();
        if((side==1&&!tab.model.split)||
           tab.fileLists[side].viewMode!=FileViewMode::Details)return;
        if(tab.model.activePane!=side)ActivatePane(side);
        if(ActiveWindowTab().model.activePane!=side)return;
        const int current=ActiveWindowTab().fileLists[side].sortMode;int next=0;
        if(column==0)next=current==0?1:0;
        else if(column==1)next=current==4?5:4;
        else if(column==2)next=current==6?2:6;
        else next=current==7?3:7;
        UpdateSort(next);
    }

    void MainWindow::FillFiles(int side)
    {
        // An explicit RGB foreground overrides Windows contrast-theme text.
        // Respect the user's system colors, including foreground and
        // selection colors, instead of applying a decorative accent in HC.
        HIGHCONTRASTW contrast{};
        contrast.cbSize=sizeof(contrast);
        const bool allowDecorativeColor=
            ::SystemParametersInfoW(SPI_GETHIGHCONTRAST,contrast.cbSize,
                &contrast,0)!=FALSE &&
            (contrast.dwFlags&HCF_HIGHCONTRASTON)==0;
        mPopulatingFileLists=true;
        UpdateViewPresentation(side);
        UpdateSortPresentation(side);
        auto view=side==0?LeftFiles():RightFiles();
        const auto previousSelectionCount=view.SelectedItems().Size();
        const auto& pane=ActiveWindowTab().model.panes[static_cast<size_t>(side)];
        const auto& session=pane.tabs[pane.active];
        const auto& snapshot=session.snapshot();
        const auto& items=snapshot.children;
        const auto& nameIndex=session.nameIndex();
        auto& state=ActiveWindowTab().fileLists[side];
        const auto nextRoute=pane.routeIds[pane.active];
        const auto groupRenderGeneration=++state.groupRenderGeneration;
        if(!state.fileCommandReveal.target.empty()&&
           (state.fileCommandReveal.route!=nextRoute||
            state.fileCommandReveal.tab!=pane.active))
            state.fileCommandReveal.clear();
        // Route identity stays stable through navigation on one PaneTab;
        // distinguish a same-folder refresh from a different folder.
        bool sameWindowTab=false;
        try{
            if(view.Tag())
                sameWindowTab=winrt::unbox_value<std::uint64_t>(view.Tag())==
                    ActiveWindowTab().identity;
        }catch(...){}
        const bool sameRenderedFolder=sameWindowTab&&
            state.visibleRoute==nextRoute&&state.visibleTab==pane.active&&
            !state.renderedFolder.empty()&&
            state.renderedFolder==snapshot.parsingName;
        const bool changedRoute=state.visibleRoute!=nextRoute||
                                state.visibleTab!=pane.active;
        const bool changedFolder=!state.renderedFolder.empty()&&
                                 state.renderedFolder!=snapshot.parsingName;
        if(state.metadataRoute&&(changedFolder||
           (changedRoute&&(state.metadataRoute!=nextRoute||
                          state.metadataTab!=pane.active))))
            state.invalidateMetadata();
        if(changedRoute){
            state.groupTabCache.switchTo(nextRoute,pane.active,side);
            state.groupByType=state.groupTabCache.enabled();
            state.groupMode=state.groupTabCache.mode();
            state.groupCollapse=state.groupTabCache.collapse();
            state.visibleRoute=nextRoute;
            state.visibleTab=pane.active;
        }
        // History and normal navigation can change folders without changing
        // route. Only the selected sort mode belongs to the whole PaneTab.
        if(changedRoute||changedFolder){
            state.visibleCount=160;
            state.streamToComplete=false;
            state.indexToComplete=false;
            state.indexedNameSort=state.sortMode<=1;
            state.indexedMetadataSort=false;
            state.indexedNameProjection=false;
            state.fullModelLimitReached=false;
        }
        auto previous=side==0?LeftLoadPreviousButton():RightLoadPreviousButton();
        auto button=side==0?LeftLoadMoreButton():RightLoadMoreButton();
        std::vector<std::wstring> selected;
        std::wstring focusedPath;
        hstring focusedGroup;
        if(sameRenderedFolder&&side==ActiveWindowTab().model.activePane){
            for(auto const& old:view.Items()){
                auto row=old.try_as<ListViewItem>();
                if(!row)continue;
                if(!row.Tag()){
                    auto disclosure=row.Content().try_as<Button>();
                    if(disclosure&&disclosure.FocusState()==FocusState::Keyboard&&
                       disclosure.Tag()){
                        focusedGroup=winrt::unbox_value<hstring>(disclosure.Tag());
                        break;
                    }
                    continue;
                }
                if(row.FocusState()==FocusState::Unfocused)continue;
                std::uint64_t logical{};
                try{logical=winrt::unbox_value<std::uint64_t>(row.Tag());}
                catch(...){continue;}
                auto found=std::find(state.renderedLogical.begin(),
                                     state.renderedLogical.end(),logical);
                if(found==state.renderedLogical.end())continue;
                const auto position=static_cast<std::size_t>(
                    std::distance(state.renderedLogical.begin(),found));
                if(position<state.renderedPaths.size())
                    focusedPath=state.renderedPaths[position];
                break;
            }
        }
        const bool revealAfterRefresh=state.fileCommandReveal.afterRefresh&&
            state.fileCommandReveal.route==nextRoute&&
            state.fileCommandReveal.tab==pane.active&&
            state.fileCommandReveal.folder==snapshot.parsingName&&
            !state.fileCommandReveal.target.empty();
        if(state.fileCommandReveal.afterRefresh&&!revealAfterRefresh)
            state.fileCommandReveal.clear();
        if(revealAfterRefresh){
            // The command's new target takes priority over the old name.
            // Do not restore a focused or selected row that was renamed.
            selected.clear();
            focusedPath.clear();
            focusedGroup=hstring{};
        }
        if(sameRenderedFolder&&!revealAfterRefresh)
        for(auto const& old:view.SelectedItems()){
            auto row=old.try_as<ListViewItem>();
            if(!row||!row.Tag())continue;
            // A selection event can retain a row the current list discarded.
            std::uint32_t currentIndex{};
            if(!view.Items().IndexOf(old,currentIndex))continue;
            std::uint64_t logical{};
            try{logical=winrt::unbox_value<std::uint64_t>(row.Tag());}
            catch(...){continue;}
            auto const& renderedState=ActiveWindowTab().fileLists[side];
            auto found=std::find(
                renderedState.renderedLogical.begin(),
                renderedState.renderedLogical.end(),logical);
            if(found!=renderedState.renderedLogical.end()){
                const auto position=static_cast<std::size_t>(
                    std::distance(renderedState.renderedLogical.begin(),found));
                if(position<renderedState.renderedPaths.size())
                    selected.push_back(renderedState.renderedPaths[position]);
            }
        }
        view.Items().Clear();
        state.renderedLogical.clear();
        state.renderedPaths.clear();
        state.renderedFolder=snapshot.parsingName;
        state.renderedBaseOffset=snapshot.baseOffset;
        ListViewItem focusRow{nullptr};
        Button focusDisclosure{nullptr};
        const bool residentMetadataReady=state.metadataCurrent(
            pane.routeIds[pane.active],pane.active,items.size());
        const bool indexedMetadataReady=
            state.indexedMetadataSort&&state.indexedNameProjection&&
            !state.indexToComplete&&!snapshot.truncated&&
            session.indexedFrontier()==snapshot.nextOffset&&
            state.metadataCurrent(
                pane.routeIds[pane.active],pane.active,nameIndex.size());
        const bool detailReady=state.isCurrent(
             pane.routeIds[pane.active],pane.active,items.size());
        const int mode=state.sortMode;
        const bool indexedProjection=
            state.indexedNameProjection&&!state.indexToComplete&&
            (mode<=1||indexedMetadataReady)&&
            session.indexedFrontier()==snapshot.nextOffset;
        const bool metadataReady=indexedProjection?
            indexedMetadataReady:residentMetadataReady;
        // Never project a partially loaded suffix as a global metadata sort.
        const bool preparingIndex=
            state.indexedMetadataSort&&state.indexedNameProjection&&
            !indexedMetadataReady;
        const auto sourceCount=preparingIndex?std::size_t{0}:
            indexedProjection?nameIndex.size():items.size();
        std::vector<size_t> order(sourceCount);
        std::iota(order.begin(),order.end(),size_t{0});
        auto labelAt=[&](size_t index)->std::wstring const&{
            return indexedProjection?nameIndex[index].label:items[index].label;
        };
        auto parsingAt=[&](size_t index)->std::wstring const&{
            return indexedProjection?nameIndex[index].parsingName:
                                     items[index].parsingName;
        };
        auto folderAt=[&](size_t index)->bool{
            return indexedProjection?nameIndex[index].isFolder():
                                     items[index].isFolder();
        };
        auto filesystemAt=[&](size_t index)->bool{
            return indexedProjection?nameIndex[index].isFileSystem():
                                     items[index].isFileSystem();
        };
        auto logicalAt=[&](size_t index)->std::uint64_t{
            return indexedProjection?static_cast<std::uint64_t>(index):
                snapshot.logicalIndex(index);
        };
        auto residentAt=[&](size_t index,std::size_t& resident)->bool{
            if(!indexedProjection){resident=index;return true;}
            return snapshot.residentIndex(
                static_cast<std::uint64_t>(index),resident);
        };
        auto lessName=[&](size_t lhs,size_t rhs){
            const auto& a=labelAt(lhs);
            const auto& b=labelAt(rhs);
            const auto labelOrder=::CompareStringOrdinal(
                a.c_str(),-1,b.c_str(),-1,TRUE);
            if(labelOrder!=CSTR_EQUAL)return labelOrder==CSTR_LESS_THAN;
            // Equal display labels can name different Shell items. Order
            // those by their exact parsing paths, not enumeration order.
            // The path comparison stays case-sensitive for case-sensitive folders.
            return ::CompareStringOrdinal(parsingAt(lhs).c_str(),-1,
                parsingAt(rhs).c_str(),-1,FALSE)==CSTR_LESS_THAN;
        };
        // Removing hidden and nonmatching rows is a stable subsequence.
        // Filter before sorting to compare only survivors; the final relative
        // order, logical IDs and metadata ownership remain unchanged.
        if(!state.showHiddenItems){
            order.erase(std::remove_if(order.begin(),order.end(),
                [&](size_t index){
                    const auto flags=indexedProjection?
                        nameIndex[index].attributes:items[index].attributes;
                    return (flags&SFGAO_HIDDEN)!=0;
                }),order.end());
        }
        if(!state.filenameFilter.empty()){
            order.erase(std::remove_if(order.begin(),order.end(),
                [&](size_t index){
                    return !fxfile::filterrules::Store::matches(
                        labelAt(index),state.filenameFilter);
                }),order.end());
        }
        if(mode<=1||metadataReady)
            std::stable_sort(order.begin(),order.end(),[&](size_t lhs,size_t rhs){
                if(folderAt(lhs)!=folderAt(rhs))return folderAt(lhs);
                if(metadataReady&&(mode==4||mode==5)){
                    const auto& a=state.metadata[lhs].typeKey;
                    const auto& b=state.metadata[rhs].typeKey;
                    const auto cmp=::CompareStringOrdinal(
                        a.c_str(),-1,b.c_str(),-1,TRUE);
                    if(cmp!=CSTR_EQUAL)
                        return mode==5?cmp==CSTR_GREATER_THAN:cmp==CSTR_LESS_THAN;
                }else if(metadataReady&&(mode==2||mode==6)){
                    const auto& x=state.metadata[lhs];
                    const auto& y=state.metadata[rhs];
                    if(x.sizeKnown!=y.sizeKnown)return x.sizeKnown;
                    if(x.sizeKnown&&x.bytes!=y.bytes)
                        return mode==2?x.bytes>y.bytes:x.bytes<y.bytes;
                }else if(metadataReady&&(mode==3||mode==7)){
                    const auto& x=state.metadata[lhs];
                    const auto& y=state.metadata[rhs];
                    if(x.dateKnown!=y.dateKnown)return x.dateKnown;
                    if(x.dateKnown&&x.modified!=y.modified)
                        return mode==3?x.modified>y.modified:x.modified<y.modified;
                }
                return mode==1?lessName(rhs,lhs):lessName(lhs,rhs);
            });
        // F05 is an opt-in complete-model presentation only. A resident
        // suffix, partial index, stale metadata, or provider item must NEVER
        // masquerade as global grouping. Native Shell identities are kept
        // unchanged and only real file rows enter transfer/selection state.
        bool grouped=false;
        fxfile::filegroup::Page groupPage{};
        std::unordered_map<std::uint64_t,std::size_t> groupIndices;
        // A different tab's metadata must not activate stale headings.
        if(state.groupTabCache.pending()){
            const bool complete=indexedProjection?
                !snapshot.truncated&&!state.indexToComplete:
                snapshot.baseOffset==0&&!snapshot.truncated&&
                snapshot.residentEndOffset()==snapshot.nextOffset&&
                snapshot.nextOffset==items.size();
            if(state.groupTabCache.onCompleteModel(metadataReady,complete)){
                state.groupByType=true;
                state.groupMode=state.groupTabCache.mode();
                state.groupCollapse=state.groupTabCache.collapse();
                if(ActiveWindowTab().model.activePane==side)
                    fileBar()->SetGroupState(static_cast<int>(state.groupMode)+1);
                ScheduleOwnedF05VisualCapture(L"tab-restored");
            }
        }
        if(state.groupByType){
            const bool fullyEnumerated=indexedProjection?
                !snapshot.truncated&&!state.indexToComplete:
                snapshot.baseOffset==0&&!snapshot.truncated&&
                snapshot.residentEndOffset()==snapshot.nextOffset&&
                snapshot.nextOffset==items.size();
            const bool eligible=state.viewMode==FileViewMode::Details&&
                fullyEnumerated&&metadataReady&&!state.fullModelLimitReached&&
                order.size()<=fxfile::filegroup::kMaximumIndexedItems;
            if(eligible){
                fxfile::filegroup::Request request{
                    nextRoute,state.visibleRoute,pane.active,state.visibleTab,
                    order.size(),true,state.fullModelLimitReached,side};
                std::vector<fxfile::filegroup::Row> groupRows;
                groupRows.reserve(order.size());
                groupIndices.reserve(order.size());
                for(auto index:order){
                    const auto logical=logicalAt(index);
                    groupRows.push_back({logical,filesystemAt(index),
                        folderAt(index),true,state.metadata[index].typeKey});
                    groupIndices.emplace(logical,index);
                }
                fxfile::filegroup::Result projection{};
                if(state.groupMode==fxfile::filegroup::Mode::Type){
                    projection=fxfile::filegroup::projectByType(request,groupRows);
                }else{
                    std::vector<fxfile::filegroup::ClassifiedRow> extended;
                    extended.reserve(groupRows.size());
                    for(std::size_t n=0;n<groupRows.size();++n){
                        const auto index=order[n];
                        const auto& meta=state.metadata[index];
                        extended.push_back({groupRows[n],labelAt(index),meta.bytes,
                            meta.sizeKnown,meta.dateLabel,meta.dateKnown});
                    }
                    projection=fxfile::filegroup::projectBy(
                        state.groupMode,request,extended);
                }
                if(projection.ready()){
                    state.groupCollapse.resetFor(nextRoute,pane.active,side);
                    groupPage=fxfile::filegroup::present(
                        request,projection,state.groupCollapse,
                        state.visibleCount);
                    grouped=groupPage.ready();
                }
            }
            if(!grouped){
                state.groupTabCache.disable();
                state.groupByType=false;
                state.groupCollapse.resetFor(0,0,side);
                if(ActiveWindowTab().model.activePane==side){
                    fileBar()->SetGroupState(0);
                    StatusText().Text(
                        L"전체 목록과 그룹화에 필요한 파일 정보가 준비된 로컬 폴더에서만 그룹화할 수 있습니다.");
                }
            }
        }
        state.matchedFilterCount=order.size();
        state.displayableCount=grouped?groupPage.totalFileRows:state.matchedFilterCount;
        const bool hasPrevious=
            !indexedProjection&&snapshot.baseOffset!=0&&!state.streamToComplete;
        const bool hasForward=indexedProjection?
            (snapshot.truncated&&!state.fullModelLimitReached):
            (snapshot.residentEndOffset()<snapshot.nextOffset||
             snapshot.truncated);
        const bool hasMore=grouped?groupPage.hasMore:
            order.size()>state.visibleCount||hasForward;
        previous.Visibility(hasPrevious?Visibility::Visible:Visibility::Collapsed);
        button.Visibility(hasMore?Visibility::Visible:Visibility::Collapsed);
        auto detailsHeader=side==0?LeftDetailsHeader():RightDetailsHeader();
        if(state.viewMode!=FileViewMode::Details)
            detailsHeader.Height((hasPrevious||hasMore)?24.0:0.0);
        const bool sequential=
            !indexedProjection&&state.filenameFilter.empty()&&mode==0;
        const auto shown=grouped?groupPage.visibleFileRows:
            sequential?snapshot.baseOffset+
                (std::min)(order.size(),state.visibleCount):
                (std::min)(order.size(),state.visibleCount);
        const auto total=grouped?groupPage.totalFileRows:
            sequential?snapshot.nextOffset:order.size();
        // A failed index continuation can stop collecting without reaching EOF.
        const bool incomplete=grouped?false:indexedProjection?
            (state.indexToComplete||snapshot.truncated):
            (snapshot.baseOffset||
             snapshot.residentEndOffset()<snapshot.nextOffset||
             snapshot.truncated);
        const auto progress=std::to_wstring(shown)+
            L"/"+std::to_wstring(total)+(incomplete?L"+":L"");
        button.Content(winrt::box_value(hstring(progress)));
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            previous,hstring(std::wstring(
               side==0?L"\uC67C\uCABD \uC774\uC804 \uD56D\uBAA9 \uCC3D, \uD604\uC7AC \uC2DC\uC791 ":
                       L"\uC624\uB978\uCABD \uC774\uC804 \uD56D\uBAA9 \uCC3D, \uD604\uC7AC \uC2DC\uC791 ")+
               std::to_wstring(snapshot.baseOffset+1)));
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            button,hstring(std::wstring(
               side==0?L"\uC67C\uCABD \uB354 \uD45C\uC2DC ":L"\uC624\uB978\uCABD \uB354 \uD45C\uC2DC ")+progress));
        const auto renderCount=grouped?groupPage.entries.size():
            (std::min)(order.size(),state.visibleCount);
        for(size_t visible=0;visible<renderCount;++visible){
            if(grouped&&groupPage.entries[visible].kind==
                         fxfile::filegroup::EntryKind::Heading){
                auto const& entry=groupPage.entries[visible];
                ListViewItem heading;
                heading.IsTabStop(false);
                heading.CanDrag(false);
                heading.MinHeight(32);
                const auto title=entry.title;
                Button disclosure;
                const hstring groupKey(
                    std::to_wstring(static_cast<int>(state.groupMode))+L"|"+title);
                // Keep the identity on the button, never the non-file row.
                disclosure.Tag(box_value(groupKey));
                if(groupKey==focusedGroup)focusDisclosure=disclosure;
                disclosure.Content(box_value(hstring(
                    (entry.collapsed?L"▸ ":L"▾ ")+title+L" ("+
                    std::to_wstring(entry.groupCount)+L")")));
                disclosure.HorizontalAlignment(HorizontalAlignment::Stretch);
                disclosure.HorizontalContentAlignment(HorizontalAlignment::Left);
                Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
                    disclosure,hstring(title+
                        (entry.collapsed?L" 그룹 펼치기":L" 그룹 접기")));
                const auto weak=get_weak();
                const auto windowIndex=mWorkspace.activeIndex();
                const auto route=nextRoute;
                const auto tab=pane.active;
                const auto windowIdentity=ActiveWindowTab().identity;
                disclosure.Click([weak,side,windowIndex,windowIdentity,route,tab,
                                  groupRenderGeneration,title](
                    IInspectable const&,RoutedEventArgs const&){
                    if(auto ui=weak.get()){
                        if(ui->mClosing||
                           ui->mWorkspace.activeIndex()!=windowIndex)return;
                        auto& active=ui->ActiveWindowTab();
                        if(active.identity!=windowIdentity||
                           (side==1&&!active.model.split))return;
                        const auto& pane=active.model.panes[side];
                        if(pane.active!=tab||tab>=pane.routeIds.size()||
                           pane.routeIds[tab]!=route)return;
                        auto& files=active.fileLists[side];
                        // Routes can survive address changes and the same
                        // folder can swap heading buttons on every rebuild.
                        if(files.groupRenderGeneration!=groupRenderGeneration||
                           !files.groupByType||
                           !files.groupTabCache.toggle(title))
                            return;
                        files.groupCollapse=files.groupTabCache.collapse();
                        ui->FillFiles(side);
                        ui->UpdateSelectionChrome();
                        ui->UpdateFooterSummary();
                        ui->ScheduleOwnedF05VisualCapture(L"collapsed");
                    }
                });
                heading.Content(disclosure);
                Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
                    heading,hstring(L"선택할 수 없는 파일 그룹: "+title));
                view.Items().Append(heading);
                continue;
            }
            const auto index=grouped?
                groupIndices.at(groupPage.entries[visible].logical):order[visible];
            const auto logical=logicalAt(index);
            std::size_t resident=0;
            const bool residentReady=residentAt(index,resident);
            const auto& itemLabel=labelAt(index);
            const auto& itemParsing=parsingAt(index);
            const bool hiddenItem=(indexedProjection?
                nameIndex[index].attributes:items[index].attributes)&SFGAO_HIDDEN;
            const bool itemFolder=folderAt(index);
            const auto fullFileLabel=fxfile::previewlist::fileLabelForDisplay(
                itemLabel,itemParsing,itemFolder,filesystemAt(index));
            const auto displayName=fxfile::previewlist::visibleFileName(
                fullFileLabel,itemFolder,filesystemAt(index),state.showFileExtensions);
            auto const* metadata=metadataReady&&
                (indexedProjection||residentReady)?
                &state.metadata[indexedProjection?index:resident]:nullptr;
            auto const* detail=residentReady&&detailReady?
                &state.details[resident]:nullptr;
            std::wstring typeLabel;
            if(detail&&!detail->typeLabel.empty())typeLabel=detail->typeLabel;
            else if(itemFolder)typeLabel=L"폴더";
            else if(metadata){
                typeLabel=metadata->typeKey;
                if(!typeLabel.empty()&&typeLabel.front()==L'.')
                    typeLabel.erase(typeLabel.begin());
                typeLabel=typeLabel.empty()?L"파일":typeLabel+L" 파일";
            }
            fxfile::filterrules::Rule const* decoratedRule=nullptr;
            for(auto const& rule:mFilterRules.items()){
                if((rule.color||rule.icon)&&
                   fxfile::filterrules::Store::matches(itemLabel,rule.masks)){
                    decoratedRule=&rule;break; // first matching styled preset wins
                }
            }
            Microsoft::UI::Xaml::Media::Brush accent{nullptr};
            if(allowDecorativeColor&&decoratedRule&&decoratedRule->color){
                Windows::UI::Color value{};
                const bool light=RootShell().ActualTheme()==ElementTheme::Light;
                switch(decoratedRule->color){
                case 1:value=light?Windows::UI::Color{255,0,82,166}:Windows::UI::Color{255,89,174,255};break;
                case 2:value=light?Windows::UI::Color{255,0,99,57}:Windows::UI::Color{255,81,204,131};break;
                case 3:value=light?Windows::UI::Color{255,148,69,0}:Windows::UI::Color{255,255,182,79};break;
                case 4:value=light?Windows::UI::Color{255,164,25,38}:Windows::UI::Color{255,255,117,117};break;
                default:break;
                }
                accent=Microsoft::UI::Xaml::Media::SolidColorBrush(value);
            }
            static wchar_t const* const kFilterColors[]{
                L"기본",L"파랑",L"초록",L"주황",L"빨강"};
            static wchar_t const* const kFilterIcons[]{
                L"없음",L"별",L"핀",L"깃발",L"태그"};
            auto addFilterBadge=[&](StackPanel const& cell){
                if(!decoratedRule||!decoratedRule->icon)return;
                FontIcon badge;
                badge.FontFamily(Microsoft::UI::Xaml::Media::FontFamily{
                    L"Segoe Fluent Icons"});
                switch(decoratedRule->icon){
                case 1:badge.Glyph(L"\uE734");break;
                case 2:badge.Glyph(L"\uE718");break;
                case 3:badge.Glyph(L"\uE7C1");break;
                case 4:badge.Glyph(L"\uE8EC");break;
                default:return;
                }
                badge.FontSize(13);
                if(accent)badge.Foreground(accent);
                const auto badgeName=std::wstring(L"필터 분류 아이콘: ")+
                    kFilterIcons[decoratedRule->icon];
                Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
                    badge,hstring(badgeName));
                cell.Children().Append(badge);
            };
            ListViewItem row;
            auto label=std::wstring(itemFolder?L"[폴더]  ":L"[파일]  ")+
                       std::wstring(displayName);
            if(hiddenItem)label+=L" | 숨김 항목";
            if(displayName!=fullFileLabel)
                label+=L" | 실제 파일 이름: "+std::wstring(fullFileLabel);
            if(!typeLabel.empty())label+=L"   |   "+typeLabel;
            if(metadata&&metadata->sizeKnown)
                label+=L"   |   "+metadata->bytesLabel;
            if(metadata&&metadata->dateKnown)
                label+=L"   |   "+metadata->dateLabel;
            if(state.viewMode==FileViewMode::Details){
            Grid columns;
            const auto widths=DetailColumnWidths(side);
            const int detailProfile=DetailLayoutProfile(side);
            const auto displayNameWidth=detailProfile>=2?
                (detailProfile==2?(std::min)(ActiveWindowTab().fileLists[side].nameColumnWidth,168.0):ActiveWindowTab().fileLists[side].nameColumnWidth):168.0;
            auto addColumn=[&](GridLength const& width){
                ColumnDefinition def;def.Width(width);columns.ColumnDefinitions().Append(def);
            };
            for(auto const& width:widths)addColumn(width);
            // A horizontal StackPanel measures text with unbounded width and
            // defeats ellipsis. Give icons Auto and the filename the remaining
            // finite column width, including while the header is resized.
            Grid nameCell;
            nameCell.ColumnSpacing(7);
            nameCell.Margin(Thickness{0,0,6,0});
            ColumnDefinition iconColumn;
            iconColumn.Width(GridLength{1.0,GridUnitType::Auto});
            ColumnDefinition textColumn;
            textColumn.Width(GridLength{1.0,GridUnitType::Star});
            nameCell.ColumnDefinitions().Append(iconColumn);
            nameCell.ColumnDefinitions().Append(textColumn);
            StackPanel nameIcons;
            nameIcons.Orientation(Orientation::Horizontal);
            nameIcons.Spacing(7);
            nameIcons.VerticalAlignment(VerticalAlignment::Center);
            nameCell.Children().Append(nameIcons);
            nameCell.VerticalAlignment(VerticalAlignment::Center);
            bool localDrive=false;
            ULARGE_INTEGER freeBytes{},totalBytes{},freeTotal{};
            const auto& parsing=itemParsing;
            if(parsing.size()==3&&parsing[1]==L':'&&
               (parsing[2]==L'\\'||parsing[2]==L'/')){
                const auto driveType=::GetDriveTypeW(parsing.c_str());
                if((driveType==DRIVE_FIXED||driveType==DRIVE_REMOVABLE)&&
                   ::GetDiskFreeSpaceExW(parsing.c_str(),&freeBytes,
                                         &totalBytes,&freeTotal)&&
                   totalBytes.QuadPart>0)
                    localDrive=true;
            }
            auto const* iconMeta=detail;
            bool actualVisual=false;
            if(iconMeta&&state.detailViewMode==state.viewMode){
                const auto& data=iconMeta->iconBgra;
                const int width=static_cast<int>(iconMeta->iconWidth);
                const int height=static_cast<int>(iconMeta->iconHeight);
                if(width>=16&&height>=16&&
                   data.size()==static_cast<size_t>(width)*height*4){
                    try{
                        Microsoft::UI::Xaml::Media::Imaging::WriteableBitmap pixels(
                            width,height);
                        auto backing=pixels.PixelBuffer();
                        winrt::com_ptr<::Windows::Storage::Streams::IBufferByteAccess>
                            access;
                        if(SUCCEEDED(reinterpret_cast<::IUnknown*>(
                            winrt::get_abi(backing))->QueryInterface(
                                __uuidof(::Windows::Storage::Streams::IBufferByteAccess),
                                access.put_void()))){
                            BYTE* target=nullptr;
                            if(SUCCEEDED(access->Buffer(&target))&&target){
                                std::memcpy(target,data.data(),data.size());
                                pixels.Invalidate();
                                Image image;
                                image.Source(pixels);
                                image.Width(16);image.Height(16);
                                Microsoft::UI::Xaml::Automation::AutomationProperties::
                                    SetName(image,itemFolder?
                                        (iconMeta->knownFolderVisual?
                                            L"Windows Known Folder artwork":
                                            L"Windows Shell folder icon"):
                                        L"Windows system registered file icon");
                                nameIcons.Children().Append(image);
                                actualVisual=true;
                            }
                        }
                    }catch(...){actualVisual=false;}
                }
            }
            if(!actualVisual){
                FontIcon glyph;
                glyph.FontFamily(Microsoft::UI::Xaml::Media::FontFamily{
                    L"Segoe Fluent Icons"});
                glyph.Glyph(hstring(localDrive?L"\uEDA2":
                    itemFolder?L"\uE8B7":L"\uE8A5"));
                glyph.FontSize(localDrive?20.0:16.0);
                nameIcons.Children().Append(glyph);
            }
            addFilterBadge(nameIcons);
            TextBlock filename;
            filename.Text(hstring(displayName));
            if(accent)filename.Foreground(accent);
            filename.TextTrimming(TextTrimming::CharacterEllipsis);
            Grid::SetColumn(filename,1);
            ToolTipService::SetToolTip(filename,winrt::box_value(hstring(displayName)));
            if(localDrive){
                StackPanel drive;
                drive.Spacing(2);
                drive.Children().Append(filename);
                ProgressBar usage;
                usage.MaxWidth((std::max)(115.0,
                    displayNameWidth-42.0));
                usage.HorizontalAlignment(HorizontalAlignment::Stretch);
                usage.Height(3);
                usage.Minimum(0);usage.Maximum(100);
                const auto used=totalBytes.QuadPart-freeBytes.QuadPart;
                usage.Value(static_cast<double>(used)*100.0/
                            static_cast<double>(totalBytes.QuadPart));
                drive.Children().Append(usage);
                TextBlock capacity;
                capacity.FontSize(10.0);
                capacity.Opacity(0.62);
                capacity.TextTrimming(TextTrimming::CharacterEllipsis);
                const auto gib=1024ull*1024ull*1024ull;
                capacity.Text(hstring(std::to_wstring(
                    freeBytes.QuadPart/gib)+L" GB 사용 가능 / "+
                    std::to_wstring(totalBytes.QuadPart/gib)+L" GB"));
                drive.Children().Append(capacity);
                Grid::SetColumn(drive,1);
                nameCell.Children().Append(drive);
                row.MinHeight(58);
            }else nameCell.Children().Append(filename);
            Grid::SetColumn(nameCell,0);
            columns.Children().Append(nameCell);
            auto addText=[&](std::wstring const& text,int col){
                TextBlock field;
                field.Text(hstring(text));
                field.TextTrimming(TextTrimming::CharacterEllipsis);
                Grid::SetColumn(field,col);
                columns.Children().Append(field);
            };
            addText(typeLabel,1);
            addText(metadata&&metadata->sizeKnown?metadata->bytesLabel:L"",2);
            addText(metadata&&metadata->dateKnown?metadata->dateLabel:L"",3);
            row.Content(columns);
            }else{
                const bool medium=state.viewMode==FileViewMode::MediumIcons;
                const bool large=state.viewMode==FileViewMode::LargeIcons;
                const bool extraLarge=state.viewMode==FileViewMode::ExtraLargeIcons;
                const bool iconGrid=medium||large||extraLarge;
                const bool smallIcons=state.viewMode==FileViewMode::SmallIcons;
                const bool tiles=state.viewMode==FileViewMode::Tiles;
                const bool contentMode=state.viewMode==FileViewMode::Content;
                StackPanel cell;cell.Orientation(iconGrid?Orientation::Vertical:Orientation::Horizontal);
                cell.Spacing(tiles?10.0:(extraLarge?9.0:(large?7.0:(medium?5.0:7.0))));cell.VerticalAlignment(VerticalAlignment::Center);
                if(iconGrid)cell.HorizontalAlignment(HorizontalAlignment::Center);
                auto const* iconMeta=detail;
                bool actualVisual=false;bool realThumb=false;
                if(iconMeta&&state.detailViewMode==state.viewMode){
                    const auto& thumb=iconMeta->thumbnailBgra;
                    realThumb=iconMeta->thumbnailWidth>=16&&iconMeta->thumbnailWidth<=128&&iconMeta->thumbnailHeight>=16&&iconMeta->thumbnailHeight<=128&&thumb.size()==static_cast<size_t>(iconMeta->thumbnailWidth)*iconMeta->thumbnailHeight*4;
                    const auto& data=iconGrid&&realThumb?thumb:iconMeta->iconBgra;
                    const int width=iconGrid&&realThumb?static_cast<int>(iconMeta->thumbnailWidth):
                        static_cast<int>(iconMeta->iconWidth);
                    const int height=iconGrid&&realThumb?static_cast<int>(iconMeta->thumbnailHeight):
                        static_cast<int>(iconMeta->iconHeight);
                    if(data.size()==static_cast<size_t>(width)*height*4){
                        try{
                            Microsoft::UI::Xaml::Media::Imaging::WriteableBitmap pixels(width,height);auto backing=pixels.PixelBuffer();
                            winrt::com_ptr<::Windows::Storage::Streams::IBufferByteAccess> access;
                            if(SUCCEEDED(reinterpret_cast<::IUnknown*>(winrt::get_abi(backing))->QueryInterface(__uuidof(::Windows::Storage::Streams::IBufferByteAccess),access.put_void()))){
                                BYTE* target=nullptr;if(SUCCEEDED(access->Buffer(&target))&&target){
                                    std::memcpy(target,data.data(),data.size());pixels.Invalidate();Image image;image.Source(pixels);
                                    const double targetSize=tiles?48.0:(contentMode?32.0:(extraLarge?112.0:(large?64.0:(medium?(realThumb?40.0:32.0):(smallIcons?20.0:16.0)))));image.Width(targetSize);image.Height(targetSize);
                                    Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(image,realThumb?L"Windows Shell image thumbnail":
                                        itemFolder?(iconMeta->knownFolderVisual?L"Windows Known Folder artwork":
                                            L"Windows Shell folder icon"):L"Windows system registered file icon");
                                    cell.Children().Append(image);actualVisual=true;
                                }
                            }
                        }catch(...){actualVisual=false;}
                    }
                }
                if(!actualVisual){
                    FontIcon glyph;glyph.FontFamily(Microsoft::UI::Xaml::Media::FontFamily{L"Segoe Fluent Icons"});
                    glyph.Glyph(hstring(itemFolder?L"\uE8B7":L"\uE8A5"));glyph.FontSize(contentMode?30.0:(tiles?44.0:(extraLarge?104.0:(large?60.0:(medium?36.0:(smallIcons?20.0:16.0))))));cell.Children().Append(glyph);
                }
                addFilterBadge(cell);
                TextBlock filename;filename.Text(hstring(displayName));
                if(accent)filename.Foreground(accent);
                if(iconGrid){filename.FontSize(12.0);filename.Width(extraLarge?152.0:(large?104.0:84.0));filename.TextAlignment(TextAlignment::Center);filename.TextWrapping(TextWrapping::WrapWholeWords);filename.MaxLines(2);filename.TextTrimming(TextTrimming::CharacterEllipsis);}
                else{
                    filename.TextTrimming(TextTrimming::CharacterEllipsis);
                    if(smallIcons){filename.FontSize(12.0);filename.Width(120);}
                    if(tiles){filename.FontSize(13.0);filename.Width(176.0);}
                }
                if(contentMode){
                    // Content uses one full-width row, not a narrow horizontal
                    // icon strip. A star column constrains long names at pane resize.
                    Grid contentRow;
                    contentRow.ColumnSpacing(10.0);
                    ColumnDefinition iconColumn;
                    iconColumn.Width(GridLength{44.0,GridUnitType::Pixel});
                    ColumnDefinition summaryColumn;
                    summaryColumn.Width(GridLength{1.0,GridUnitType::Star});
                    contentRow.ColumnDefinitions().Append(iconColumn);
                    contentRow.ColumnDefinitions().Append(summaryColumn);
                    cell.HorizontalAlignment(HorizontalAlignment::Center);
                    Grid::SetColumn(cell,0);
                    contentRow.Children().Append(cell);
                    StackPanel fields;
                    fields.Orientation(Orientation::Vertical);
                    fields.Spacing(3.0);
                    filename.FontSize(13.0);
                    ToolTipService::SetToolTip(filename,
                        winrt::box_value(hstring(displayName)));
                    fields.Children().Append(filename);
                    auto addContentDetail=[&fields](std::wstring const& value){
                        if(value.empty())return;
                        TextBlock line;
                        line.Text(hstring(value));
                        line.FontSize(11.5);
                        line.Opacity(0.74);
                        line.TextTrimming(TextTrimming::CharacterEllipsis);
                        fields.Children().Append(line);
                    };
                    std::wstring typeAndSize=typeLabel.empty()?
                        std::wstring(itemFolder?L"폴더":L"파일"):typeLabel;
                    if(!itemFolder&&metadata&&metadata->sizeKnown)
                        typeAndSize+=L"   ·   "+metadata->bytesLabel;
                    addContentDetail(typeAndSize);
                    if(metadata&&metadata->dateKnown)
                        addContentDetail(std::wstring(L"수정: ")+metadata->dateLabel);
                    Grid::SetColumn(fields,1);
                    contentRow.Children().Append(fields);
                    row.Content(contentRow);
                }else if(tiles){
                    StackPanel fields;
                    fields.Orientation(Orientation::Vertical);
                    fields.Spacing(2.0);
                    fields.Children().Append(filename);
                    auto addTileDetail=[&fields](std::wstring const& value){
                        if(value.empty())return;
                        TextBlock line;
                        line.Text(hstring(value));
                        line.Width(176.0);
                        line.FontSize(11.5);
                        line.Opacity(0.75);
                        line.TextTrimming(TextTrimming::CharacterEllipsis);
                        fields.Children().Append(line);
                    };
                    addTileDetail(typeLabel.empty()?
                        std::wstring(itemFolder?L"폴더":L"파일"):typeLabel);
                    if(!itemFolder&&metadata&&metadata->sizeKnown)
                        addTileDetail(metadata->bytesLabel);
                    cell.Children().Append(fields);
                }else cell.Children().Append(filename);
                // Content owns cell inside its own grid; do not reparent it.
                if(!contentMode)row.Content(cell);
                if(state.viewMode==FileViewMode::List){row.MinHeight(32);row.Padding(Thickness{5.0,0.0,5.0,0.0});}
                else if(smallIcons){row.Width(160);row.Height(32);row.Padding(Thickness{5.0,0.0,5.0,0.0});}
                else if(contentMode){row.MinHeight(82);row.Padding(Thickness{8.0,4.0,8.0,4.0});row.HorizontalContentAlignment(HorizontalAlignment::Stretch);}
                else if(tiles){row.Width(256);row.Height(80);row.Padding(Thickness{5.0,2.0,5.0,2.0});row.HorizontalContentAlignment(HorizontalAlignment::Left);}
                else if(extraLarge){row.Width(168);row.Height(190);row.Padding(Thickness{2.0});row.HorizontalContentAlignment(HorizontalAlignment::Center);}
                else if(large){row.Width(112);row.Height(128);row.Padding(Thickness{2.0});row.HorizontalContentAlignment(HorizontalAlignment::Center);}
                else{row.Width(92);row.Height(92);row.Padding(Thickness{2.0});row.HorizontalContentAlignment(HorizontalAlignment::Center);}
            }
            if(state.compactRows &&
               (state.viewMode==FileViewMode::Details||
                state.viewMode==FileViewMode::List)){
                row.MinHeight(26);
                row.Padding(Thickness{4.0,0.0,4.0,0.0});
            }
            if(decoratedRule){
                label+=L" | 필터 프리셋: "+decoratedRule->name;
                if(decoratedRule->color)
                    label+=std::wstring(L" | 분류 색상: ")+
                        kFilterColors[decoratedRule->color];
                if(decoratedRule->icon)
                    label+=std::wstring(L" | 분류 아이콘: ")+
                        kFilterIcons[decoratedRule->icon];
            }
            Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
                row,hstring(label));
            row.Tag(winrt::box_value(logical));
            const auto weak=get_weak();
            row.Tapped([weak,side](IInspectable const& sender,
                Microsoft::UI::Xaml::Input::TappedRoutedEventArgs const&){
                if(auto ui=weak.get()){
                    if(ui->mClosing||ui->mPopulatingFileLists||side<0||side>1)return;
                    const auto& window=ui->ActiveWindowTab();
                    if(side==1&&!window.model.split)return;
                    const auto& pane=window.model.panes[side];
                    const auto& shown=window.fileLists[side];
                    const auto tab=pane.active;
                    if(tab>=pane.tabs.size()||tab>=pane.pending.size()||
                       tab>=pane.routeIds.size()||pane.pending[tab]||
                       !pane.routeIds[tab]||shown.visibleRoute!=pane.routeIds[tab]||
                       shown.visibleTab!=tab||
                       shown.renderedFolder!=pane.tabs[tab].snapshot().parsingName)return;
                    // A replaced row can keep a queued Tapped callback.
                    // Match the actual list item, not its reused logical index.
                    const auto view=side==0?ui->LeftFiles():ui->RightFiles();
                    const auto item=sender.try_as<ListViewItem>();
                    if(!item||!item.Tag())return;
                    try{
                        const auto owner=view.Tag();
                        std::uint32_t index{};
                        if(!owner||winrt::unbox_value<std::uint64_t>(owner)!=window.identity||
                           !view.Items().IndexOf(sender,index))return;
                    }catch(...){return;}
                    if(window.model.activePane!=side)ui->ActivatePane(side);
                    if(ui->ActiveWindowTab().model.activePane==side)
                        ui->QueueSelectionPresentationUpdate();
                }
            });
            row.KeyDown([weak,side](IInspectable const& sender,
                Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const& args){
                if(args.Key()!=Windows::System::VirtualKey::Enter)return;
                const bool control=(::GetKeyState(VK_CONTROL)&0x8000)!=0;
                const bool shift=(::GetKeyState(VK_SHIFT)&0x8000)!=0;
                const bool alt=(::GetKeyState(VK_MENU)&0x8000)!=0;
                if(control||shift)return;
                const auto ui=weak.get();
                if(!ui||ui->mClosing)return;
                auto view=side==0?ui->LeftFiles():ui->RightFiles();
                // Leave foreign or editor input to its owner. For events
                // still owned by this list, consume even a discarded row's
                // Enter so it cannot open the list's new selection.
                if(!ui->FileListOwnsShortcutInput(view,args))return;
                args.Handled(true);
                std::uint32_t currentIndex=0;
                if(!view.Items().IndexOf(sender,currentIndex))return;
                if(alt){
                    // Properties keeps a genuine multi-selection, but a
                    // delayed key from outside that selection owns nothing.
                    std::uint32_t selectedIndex=0;
                    if(!view.SelectedItems().IndexOf(sender,selectedIndex))return;
                    ui->ShowExternalWindowsContextMenu(side,true);
                }else{
                    if(view.SelectedItem()!=sender)return;
                    ui->OpenSelectedFolder(side);
                }
            });
            row.CanDrag(true);
            using Microsoft::UI::Xaml::Input::PointerEventHandler;
            row.AddHandler(UIElement::PointerPressedEvent(),
                box_value(PointerEventHandler{[weak,side](
                    IInspectable const& sender,
                    Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
                    if(auto ui=weak.get())
                        ui->OnFileRowPointerPressed(side,sender,args);
                }}),true);
            row.AddHandler(UIElement::PointerReleasedEvent(),
                box_value(PointerEventHandler{[weak,side](
                    IInspectable const& sender,
                    Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
                    if(auto ui=weak.get())
                        ui->OnFileRowPointerReleased(side,sender,args);
                }}),true);
            row.AddHandler(UIElement::PointerCanceledEvent(),
                box_value(PointerEventHandler{[weak,side](
                    IInspectable const& sender,
                    Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
                    if(auto ui=weak.get())
                        ui->OnFileRowPointerReleased(side,sender,args);
                }}),true);
            row.DragStarting([weak,side](
                Microsoft::UI::Xaml::UIElement const& sender,
                Microsoft::UI::Xaml::DragStartingEventArgs const& args){
                if(auto ui=weak.get())ui->OnFileRowDragStarting(side,sender,args);
            });
            view.Items().Append(row);
            state.renderedLogical.push_back(logical);
            state.renderedPaths.push_back(itemParsing);
            if(!focusedPath.empty()&&itemParsing==focusedPath)
                focusRow=row;
            if(revealAfterRefresh&&!itemParsing.empty()&&
               (state.fileCommandReveal.exactTarget?
                   itemParsing==state.fileCommandReveal.target:
                   ::CompareStringOrdinal(itemParsing.c_str(),-1,
                       state.fileCommandReveal.target.c_str(),-1,TRUE)==CSTR_EQUAL)){
                view.SelectedItems().Append(row);
                if(side==ActiveWindowTab().model.activePane)focusRow=row;
            }
            if(!itemParsing.empty()&&
               std::find(selected.begin(),selected.end(),itemParsing)
                  !=selected.end()){
                // Restore selection by native parsing path, never stale
                // pre-sort row index (including real multiple selection).
                if(allowDecorativeColor&&side!=ActiveWindowTab().model.activePane)
                    row.Opacity(0.78);
                view.SelectedItems().Append(row);
            }
        }
        // Exactly one successful refresh may consume the file-command
        // target. A hidden, filtered or not-yet-rendered row is never
        // replaced with an arbitrary selected file.
        if(revealAfterRefresh)state.fileCommandReveal.clear();
        // Restore keyboard focus only when a matching row is rendered.
        if(focusRow){
            if(revealAfterRefresh)view.ScrollIntoView(focusRow);
            // Keep revealing the created/renamed item, but don't take focus
            // from a newer address edit or its suggestion rows.
            if(!revealAfterRefresh||AddressBox().Opacity()<0.5||
               AddressDisplayButton().Visibility()!=Visibility::Collapsed)
                focusRow.Focus(FocusState::Programmatic);
        }else if(focusDisclosure){
            focusDisclosure.Focus(FocusState::Keyboard);
        }
        // The on-screen ListView is shared while WindowTabs are switched.
        // Its owner is a presentation identity, never a Shell file identity.
        view.Tag(winrt::box_value(ActiveWindowTab().identity));
        mPopulatingFileLists=false;
        // Rebuilding the ListView suppresses its SelectionChanged callback.
        // Keep the summary, command state and details in sync even if
        // only part of the active selection was lost during the rebuild.
        const auto retainedSelectionCount=view.SelectedItems().Size();
        if(!mClosing&&side==ActiveWindowTab().model.activePane&&
           retainedSelectionCount<previousSelectionCount){
            UpdateFooterSummary();
            if(retainedSelectionCount<=1)QueueTextPreview();
        }
    }
    std::wstring MainWindow::WindowTabLabel(
        fxfile::previewtabs::WindowTabState const& state) const
    {
        const int side=state.model.activePane;
        auto const& pane=state.model.panes[side];
        if(pane.active<pane.tabs.size()){
            auto const& snap=pane.tabs[pane.active].snapshot();
            if(!snap.displayName.empty())return snap.displayName;
            if(!snap.parsingName.empty()){
                auto const name=FriendlyAddress(snap.parsingName);
                if(name!=snap.parsingName)return name;
                // Shell parsing names can keep a closing separator. Preserve
                // a drive root (C:\\) rather than displaying it as C:.
                const auto last=name.find_last_not_of(L"\\/");
                if(last==std::wstring::npos||
                   (last==1&&name[1]==L':'&&name.size()>2))return name;
                const auto separator=name.find_last_of(L"\\/",last);
                const auto start=separator==std::wstring::npos?0:separator+1;
                return name.substr(start,last-start+1);
            }
        }
        return L"새 창 탭";
    }
    void MainWindow::OnApplyShortcuts(
        IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing)return;
        const int address=AddressShortcutBox().SelectedIndex();
        const int search=SearchShortcutBox().SelectedIndex();
        if(!mPreferencesCoordinator.setFocusShortcuts(address,search)){
            StatusText().Text(
                L"주소창과 검색창은 서로 다른 Ctrl 단축키를 사용해야 합니다.");
            return;
        }
        StatusText().Text(L"주소창·검색창 단축키를 적용했습니다.");
        PersistPreferences();
    }
    void MainWindow::OnResetShortcuts(
        IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing)return;
        AddressShortcutBox().SelectedIndex(0);
        SearchShortcutBox().SelectedIndex(2);
        mPreferencesCoordinator.setFocusShortcuts(0,2);
        StatusText().Text(L"주소창 Ctrl+L, 검색창 Ctrl+F 기본값을 복원했습니다.");
        PersistPreferences();
    }
    void MainWindow::RefreshWindowTabs()
    {
        if(mSuppressWindowTabRefresh)return;
        using Header=winrt::FlyExplorer::implementation::ShellHeader;
        std::vector<Header::WindowTabEntry> entries;entries.reserve(mWorkspace.count());
        for(auto const& state:mWorkspace.states())
            entries.push_back({WindowTabLabel(state),state.identity});
        winrt::get_self<Header>(HeaderView())
            ->SetWindowTabs(entries,static_cast<int>(mWorkspace.activeIndex()));
    }
    void MainWindow::ReleaseWindowTabRoutes(
        fxfile::previewtabs::WindowTabState& state)
    {
        mShellNavigation->release(state.model);
        for(int side=0;side<2;++side)state.fileLists[side].invalidate();
    }
    void MainWindow::SuspendActiveWindowTab()
    {
        // Cancel the shared drag before its original tab can become active again.
        if(mDetailColumnPointerDrag){
            mDetailColumnPointerDrag=false;
            mDetailColumnPointerSide=-1;
            mDetailColumnPointerColumn=-1;
            if(mDetailColumnDragTimer)mDetailColumnDragTimer.Stop();
        }
        // A shared name editor cannot stay armed across a tab round trip.
        if(mPendingNameEdit){
            mPendingNameEdit.reset();
            fileBar()->EndNameEdit();
        }
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        CancelTextPreview();
        mSearchController.invalidate();
        ResetInterruptedSearchPresentation(
            L"창 탭이 바뀌어 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        auto& state=ActiveWindowTab();
        mShellNavigation->suspend(state.model);
        for(int side=0;side<2;++side){
            mFileDetails.cancel(side);
            state.fileLists[side].fileCommandReveal.clear();
            state.fileLists[side].invalidate();
            mWorkspaceRestore.reset(side);
        }
        // The tab owns its split ratio; shared grid measurements can still
        // belong to the previous layout pass or a different tab.
    }
    void MainWindow::ApplyPaneSplitLayout()
    {
        const auto& workspace=ActiveWindowTab();
        const bool split=workspace.model.split;
        SecondaryPane().Visibility(split?Visibility::Visible:Visibility::Collapsed);
        PaneDivider().Visibility(split?Visibility::Visible:Visibility::Collapsed);
        const auto ratio=static_cast<double>((std::clamp)(workspace.splitPermille,300u,700u));
        PrimaryColumn().Width(GridLength{split?ratio:1000.0,GridUnitType::Star});
        SecondaryColumn().Width(split?GridLength{1000.0-ratio,GridUnitType::Star}:
            GridLength{0.0,GridUnitType::Pixel});
    }
    void MainWindow::ApplyActiveWindowTab(hstring const& status)
    {
        auto& state=ActiveWindowTab();
        const bool split=state.model.split;
        ApplyPaneSplitLayout();
        const auto splitLabel=hstring(split?L"\uB2E8\uC77C \uCC3D":L"\uBD84\uD560 \uCC3D");
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(SplitButton(),splitLabel);
        ToolTipService::SetToolTip(SplitButton(),winrt::box_value(splitLabel));
        mDetailLayoutProfiles={{-1,-1}};
        // These controls are shared, but each WindowTab owns its filter.
        for(int side=0;side<2;++side){
            auto box=side==0?LeftNameFilterBox():RightNameFilterBox();
            const auto filter=hstring(state.fileLists[side].filenameFilter);
            if(box.Text()!=filter)box.Text(filter);
            SetNameFilterEditorVisible(box,state.fileLists[side].nameFilterEditorOpen);
        }
        Refresh(status);
        if(!state.fileOperationNotice.empty())
            StatusText().Text(hstring(state.fileOperationNotice));
        for(int side=0;side<2;++side){
            if(side==1&&!split)continue;
            auto& pane=state.model.panes[side];
            auto const& current=pane.tabs[pane.active].snapshot();
            if(current.folder.valid()){
                QueuePidl(side,fxfile::shellnav::Location(current.folder),
                    fxfile::shellnav::NavigationAction::Refresh);
            }
        }
    }
    bool MainWindow::CreateWindowTab(std::wstring const& startPath)
    {
        if(!mWorkspace.canCreate())return false;
        SuspendActiveWindowTab();
        if(!mWorkspace.create())return false;
        mSessionCoordinator.invalidatePendingRestore();
        const auto defaultView=static_cast<FileViewMode>(
            (std::clamp)(mPreferencesCoordinator.current().defaultViewMode,0,7));
        for(auto& list:ActiveWindowTab().fileLists)list.viewMode=defaultView;
        ApplyActiveWindowTab(L"새 창 탭을 준비하는 중입니다.");
        const auto seed=startPath.empty()?HomePath().native():startPath;
        QueuePath(0,seed);
        QueuePath(1,seed);
        return true;
    }
    bool MainWindow::ActivateWindowTab(std::size_t index)
    {
        if(index>=mWorkspace.count())return false;
        if(mWorkspace.isActive(index))return true;
        SuspendActiveWindowTab();
        if(!mWorkspace.activate(index))return false;
        mSessionCoordinator.invalidatePendingRestore();
        ApplyActiveWindowTab(L"창 탭을 전환했습니다.");
        return true;
    }
    bool MainWindow::CloseWindowTab(std::size_t index)
    {
        if(mWorkspace.count()<=1||index>=mWorkspace.count())return false;
        const bool closingActive=mWorkspace.isActive(index);
        if(closingActive)SuspendActiveWindowTab();
        ReleaseWindowTabRoutes(mWorkspace.state(index));
        if(!mWorkspace.close(index))return false;
        mSessionCoordinator.invalidatePendingRestore();
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        if(closingActive)ApplyActiveWindowTab(L"창 탭을 닫았습니다.");
        else RefreshWindowTabs();
        return true;
    }
    void MainWindow::UpdateNavigationChrome()
    {
        auto const& model=ActiveWindowTab().model;
        auto const side=static_cast<std::size_t>(model.activePane);
        auto const& pane=model.panes[side];
        const bool pending=pane.pending[pane.active]!=0;
        auto const& nav=pane.tabs[pane.active];
        BackButton().IsEnabled(nav.canBack()&&!pending);
        ForwardButton().IsEnabled(nav.canForward()&&!pending);
        UpButton().IsEnabled(!pending&&nav.snapshot().folder.valid()&&
                             !ILIsEmpty(nav.snapshot().folder.get()));
        // The card uses the same pending navigation state as the buttons.
        // Clear the old display on submit and re-evaluate on completion.
        UpdateFileInfoPane();
    }

    void MainWindow::Refresh(hstring const& status,bool preserveAddressDraft)
    {
        CancelTextPreview();
        ApplyFileInfoPaneLayout();
        RefreshTabs(0);
        RefreshTabs(1);
        FillFiles(0);
        FillFiles(1);
        auto& nav=Current();
        const auto address=nav.snapshot().parsingName;
        auto editor=AddressBox();
        // Same-folder refresh and background navigation rebuild lists
        // without superseding an address edit in the active pane.
        if(AddressSuggestionPanel().Visibility()==Visibility::Visible&&
           !AddressSuggestionsMatchEdit())HideAddressSuggestions();
        const bool keepDraft=preserveAddressDraft&&editor.Opacity()>0.5&&
            (editor.FocusState()!=FocusState::Unfocused||
             (AddressSuggestionPanel().Visibility()==Visibility::Visible&&
              AddressSuggestionsMatchEdit()));
        if(!keepDraft)editor.Text(hstring(FriendlyAddress(address)));
        UpdateBreadcrumb(address);
        UpdateNavigationChrome();
        winrt::get_self<winrt::FlyExplorer::implementation::NavigationSidebar>(
            SidebarView())->SyncTreeContext();
        ActivePaneText().Text(ActiveWindowTab().model.activePane==0?L"활성: 왼쪽":L"활성: 오른쪽");
        PrimaryPaneTitle().Content(winrt::box_value(
            hstring(ActiveWindowTab().model.activePane==0?L"왼쪽 창 (활성)":L"왼쪽 창")));
        SecondaryPaneTitle().Content(winrt::box_value(
            hstring(ActiveWindowTab().model.activePane==1?L"오른쪽 창 (활성)":L"오른쪽 창")));
        UpdateActivePaneChrome();
        UpdateSelectionChrome();
        UpdateFooterSummary();
        fileBar()->SetSortIndex(ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane].sortMode);
        fileBar()->SetViewIndex(static_cast<int>(ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane].viewMode));
        fileBar()->SetListDisplayState(
            ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane].showSelectionCheckboxes,
            ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane].compactRows,
            ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane].showFileExtensions,
            ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane].showHiddenItems);
        {auto const& group=ActiveWindowTab().fileLists[ActiveWindowTab().model.activePane];
         fileBar()->SetGroupState(group.groupByType?static_cast<int>(group.groupMode)+1:0);}
        UpdateSortPresentation(ActiveWindowTab().model.activePane);
        StatusText().Text(status);
        Title(L"flyExplorer · "+hstring(WindowTabLabel(ActiveWindowTab())));
        RefreshWindowTabs();
        UpdateWatch(0);
        UpdateWatch(1);
        ScheduleFileMetadata(0);
        ScheduleFileMetadata(1);
        ScheduleFileDetails(0);
        ScheduleFileDetails(1);
        RunOwnedMetadataSortTestIfReady();
        QueueTextPreview();
    }
    bool MainWindow::OpenFolder(std::wstring const& path)
    {
        if(mClosing||path.empty())return false;
        const int side=ActiveWindowTab().model.activePane;
        if(!QueuePath(side,path))return false;
        // An explicitly accepted navigation replaces the Home surface and
        // the saved-session requests for this pane, not an immediate refusal.
        HomeOverviewPanel().Visibility(Visibility::Collapsed);
        mWorkspaceRestore.reset(side);
        return true;
    }
    void MainWindow::ActivatePane(int side)
    {
        const bool changed=side!=ActiveWindowTab().model.activePane;
        if(!mWorkspace.dispatch(fxfile::explorerui::Command::ActivatePane,side)
                    .accepted)return;
        CancelTextPreview();
        if(changed)mFileOperations.invalidateRenameOwnerOnNavigation();
        if(changed)mFileFavorites.invalidateOpen();
        if(changed){
            HideAddressSuggestions();
            mSearchController.invalidate();
            ResetInterruptedSearchPresentation(
                L"활성 창이 바뀌어 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        }
        const auto& nav=Current();
        const auto address=nav.snapshot().parsingName;
        AddressBox().Text(hstring(FriendlyAddress(address)));
        UpdateBreadcrumb(address);
        BackButton().IsEnabled(nav.canBack() && !ActiveWindowTab().model.panes[ActiveWindowTab().model.activePane].pending[ActiveWindowTab().model.panes[ActiveWindowTab().model.activePane].active]);
        ForwardButton().IsEnabled(nav.canForward() && !ActiveWindowTab().model.panes[ActiveWindowTab().model.activePane].pending[ActiveWindowTab().model.panes[ActiveWindowTab().model.activePane].active]);
        const auto& activePane=ActiveWindowTab().model.panes[side];
        const bool navigationPending=activePane.active<activePane.pending.size()&&
                                     activePane.pending[activePane.active]!=0;
        UpButton().IsEnabled(!navigationPending&&nav.snapshot().folder.valid() &&
                             !ILIsEmpty(nav.snapshot().folder.get()));
        ActivePaneText().Text(side==0?L"활성: 왼쪽":L"활성: 오른쪽");
        PrimaryPaneTitle().Content(winrt::box_value(
            hstring(side==0?L"왼쪽 창 (활성)":L"왼쪽 창")));
        SecondaryPaneTitle().Content(winrt::box_value(
            hstring(side==1?L"오른쪽 창 (활성)":L"오른쪽 창")));
        UpdateActivePaneChrome();
        winrt::get_self<winrt::FlyExplorer::implementation::NavigationSidebar>(
            SidebarView())->SyncTreeContext();
        fileBar()->SetSortIndex(ActiveWindowTab().fileLists[side].sortMode);
        fileBar()->SetViewIndex(static_cast<int>(ActiveWindowTab().fileLists[side].viewMode));
        fileBar()->SetListDisplayState(
            ActiveWindowTab().fileLists[side].showSelectionCheckboxes,
            ActiveWindowTab().fileLists[side].compactRows,
            ActiveWindowTab().fileLists[side].showFileExtensions,
            ActiveWindowTab().fileLists[side].showHiddenItems);
        {auto const& group=ActiveWindowTab().fileLists[side];
         fileBar()->SetGroupState(group.groupByType?static_cast<int>(group.groupMode)+1:0);}
        UpdateSortPresentation(side);
        UpdateSelectionChrome();
        UpdateFooterSummary();
        Title(L"flyExplorer · "+hstring(WindowTabLabel(ActiveWindowTab())));
        if(changed)RefreshWindowTabs();
        QueueTextPreview();
    }
    void MainWindow::UpdateActivePaneChrome()
    {
        const auto& active=ActiveWindowTab();
        // Replace bookmark objects only when their navigation owner changes.
        if(mBookmarkButtonsWindow!=active.identity||
           mBookmarkButtonsPane!=active.model.activePane)
            RefreshBookmarks();
        UpdateSearchLocateAvailability();
        const bool left=active.model.activePane==0;
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            NewTabButton(),left?L"왼쪽 패널에 새 폴더 탭 만들기":
                                L"오른쪽 패널에 새 폴더 탭 만들기");
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            CloseTabButton(),left?L"왼쪽 패널의 현재 폴더 탭 닫기":
                                  L"오른쪽 패널의 현재 폴더 탭 닫기");
        PrimaryPane().BorderThickness(Thickness{0.0,2.0,0.0,0.0});
        SecondaryPane().BorderThickness(Thickness{0.0,2.0,0.0,0.0});
        PrimaryPane().Opacity(1.0);
        SecondaryPane().Opacity(1.0);
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            PrimaryPane(),left?L"왼쪽 창 (활성)":L"왼쪽 창");
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            SecondaryPane(),left?L"오른쪽 창":L"오른쪽 창 (활성)");
        try{
            auto resources=Application::Current().Resources();
            auto accent=resources.Lookup(winrt::box_value(
                L"SystemControlHighlightAccentBrush")).try_as<
                    Microsoft::UI::Xaml::Media::Brush>();
            auto normal=resources.Lookup(winrt::box_value(
                L"SystemControlForegroundBaseLowBrush")).try_as<
                    Microsoft::UI::Xaml::Media::Brush>();
            if(normal){
                PrimaryPane().BorderBrush(left&&accent?accent:normal);
                SecondaryPane().BorderBrush(!left&&accent?accent:normal);
            }
        }catch(...){ }
    }
    void MainWindow::UpdateSelectionChrome()
    {
        // Do not dilute Windows' high-contrast selection colors. A failed
        // query also keeps the selection at full opacity.
        HIGHCONTRASTW contrast{};
        contrast.cbSize=sizeof(contrast);
        const bool dimInactive=
            ::SystemParametersInfoW(SPI_GETHIGHCONTRAST,contrast.cbSize,
                &contrast,0)!=FALSE &&
            (contrast.dwFlags&HCF_HIGHCONTRASTON)==0;
        for(int side=0;side<2;++side){
            auto view=side==0?LeftFiles():RightFiles();
            for(auto const& item:view.Items()){
                if(auto row=item.try_as<ListViewItem>())row.Opacity(1.0);
            }
            if(dimInactive&&side!=ActiveWindowTab().model.activePane){
                for(auto const& item:view.SelectedItems()){
                    if(auto row=item.try_as<ListViewItem>())row.Opacity(0.78);
                }
            }
        }
    }
    void MainWindow::UpdateCommandAvailability()
    {
        // Match the app-owned file menu and the transfer controller using
        // only current snapshot identities. Do no Shell or filesystem I/O.
        const auto& state=ActiveWindowTab();
        const int side=state.model.activePane;
        const auto& pane=state.model.panes[side];
        auto view=side==0?LeftFiles():RightFiles();
        // Pending collision confirmation remains an unfinished operation
        // even if the worker is idle; match the owned file-context menu.
        const bool idle=!mFileOperations.busy()&&
            !mFileOperations.pendingConfirmationToken();
        const bool ready=idle&&pane.active<pane.tabs.size()&&
            pane.active<pane.pending.size()&&
            pane.active<pane.routeIds.size()&&
            pane.active<pane.filesystemPaths.size()&&
            !pane.pending[pane.active]&&
            state.fileLists[side].visibleTab==pane.active&&
            state.fileLists[side].visibleRoute==pane.routeIds[pane.active];
        const bool localFolder=ready&&!pane.filesystemPaths[pane.active].empty();
        const auto count=view.SelectedItems().Size();
        bool validSelection=ready&&count>0&&
            count<=fxfile::shelltransfer::kMaxItems;
        bool allFilesystem=validSelection;
        std::uint64_t singleLogical=0;
        std::size_t sourceUnits=0;
        if(validSelection){
            for(auto const& selected:view.SelectedItems()){
                auto row=selected.try_as<ListViewItem>();
                if(!row||!row.Tag()){validSelection=false;break;}
                std::uint64_t logical{};
                try{logical=winrt::unbox_value<std::uint64_t>(row.Tag());}
                catch(...){validSelection=false;break;}
                auto const* indexed=pane.tabs[pane.active].indexedItem(
                    static_cast<std::size_t>(logical));
                if(!indexed||indexed->parsingName.empty()){
                    validSelection=false;break;
                }
                const auto units=indexed->parsingName.size()+1;
                if(units>fxfile::shelltransfer::kMaxSourcePathUnits-sourceUnits){
                    validSelection=false;break;
                }
                sourceUnits+=units;
                allFilesystem=allFilesystem&&indexed->isFileSystem();
                if(count==1)singleLogical=logical;
            }
        }
        bool canProviderSource=false;
        if(validSelection&&!localFolder){
            const auto& folder=pane.tabs[pane.active].snapshot();
            canProviderSource=folder.folder.valid()&&
                !folder.parsingName.empty()&&
                folder.parsingName.size()<=
                    fxfile::shelltransfer::kMaxProviderParsingUnits;
        }
        const bool localSelection=validSelection&&localFolder&&allFilesystem;
        const bool sourceAllowed=validSelection&&
            (localSelection||canProviderSource);
        bool destinationFilesystem=false;
        bool destinationProvider=false;
        if(sourceAllowed&&state.model.split){
            const auto& opposite=state.model.panes[1-side];
            if(opposite.active<opposite.tabs.size()&&
               opposite.active<opposite.pending.size()&&
               opposite.active<opposite.routeIds.size()&&
               opposite.active<opposite.filesystemPaths.size()&&
               !opposite.pending[opposite.active]){
                destinationFilesystem=
                    !opposite.filesystemPaths[opposite.active].empty();
                if(!destinationFilesystem){
                    const auto& target=opposite.tabs[opposite.active].snapshot();
                    destinationProvider=target.folder.valid()&&
                        !target.parsingName.empty()&&
                        target.parsingName.size()<=
                            fxfile::shelltransfer::kMaxProviderParsingUnits;
                }
            }
        }
        const bool canCopyToOpposite=sourceAllowed&&
            (destinationFilesystem||(localSelection&&destinationProvider));
        const bool canMoveToOpposite=localSelection&&destinationFilesystem;
        CreateFolderButton().IsEnabled(localFolder);
        fileBar()->WindowsPasteButton().IsEnabled(localFolder);
        fileBar()->WindowsCutButton().IsEnabled(localSelection);
        fileBar()->WindowsCopyButton().IsEnabled(localSelection);
        bool canRename=false;
        if(localSelection&&count==1){
            const auto* indexed=pane.tabs[pane.active].indexedItem(
                static_cast<std::size_t>(singleLogical));
            canRename=indexed&&indexed->isFileSystem();
        }
        RenameButton().IsEnabled(canRename);
        fileBar()->RecycleButton().IsEnabled(localSelection);
        fileBar()->CopyButton().IsEnabled(canCopyToOpposite);
        fileBar()->MoveButton().IsEnabled(canMoveToOpposite);
    }
    void MainWindow::OnToggleFileInfoPane(IInspectable const&,RoutedEventArgs const&)
    {
        auto& state=ActiveWindowTab();
        state.fileInfoPaneVisible=!state.fileInfoPaneVisible;
        if(!state.fileInfoPaneVisible){
            state.textPreviewEnabled=false;
            CancelTextPreview();
        }
        ApplyFileInfoPaneLayout();
        // The host Width is unchanged when the Details column expands.
        // Re-evaluate each file list as if its viewport had been resized.
        for(int side=0;side<2;++side){
            const int profile=DetailLayoutProfile(side);
            if(mDetailLayoutProfiles[side]!=profile){
                mDetailLayoutProfiles[side]=profile;
                if(mColumnControlsReady&&
                   !ActiveWindowTab().model.panes[side].tabs.empty())
                    FillFiles(side);
            }else ApplyDetailColumnLayout(side);
        }
        UpdateFileInfoPane();
        QueueTextPreview();
    }
    void MainWindow::ApplyFileInfoPaneLayout()
    {
        const bool visible=ActiveWindowTab().fileInfoPaneVisible;
        FileInfoPane().Visibility(visible?Visibility::Visible:Visibility::Collapsed);
        FileInfoColumn().Width(GridLength{visible?260.0:0.0,GridUnitType::Pixel});
        fileBar()->SetFileInfoPaneState(visible);
        SyncTextPreviewToggle();
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            FileInfoToggleButton(),visible?
                L"선택 항목 상세 정보 닫기":L"선택 항목 상세 정보 열기");
    }
    void MainWindow::UpdateFileInfoPane()
    {
        if(!ActiveWindowTab().fileInfoPaneVisible)return;
        // Every field defaults to empty until the current pane, tab, route,
        // rendering identity and selected row are all verified.
        FileInfoHint().Text(L"항목 하나를 선택하세요.");
        FileInfoName().Text(L"");
        FileInfoType().Text(L"");
        FileInfoLocation().Text(L"");
        FileInfoSize().Text(L"");
        FileInfoModified().Text(L"");
        auto const& window=ActiveWindowTab();
        const int side=window.model.activePane;
        auto const& pane=window.model.panes[side];
        if(side==1&&!window.model.split)return;
        if(pane.active>=pane.tabs.size()||pane.active>=pane.routeIds.size()||
           pane.active>=pane.pending.size()||pane.pending[pane.active])return;
        auto view=side==0?LeftFiles():RightFiles();
        if(view.SelectedItems().Size()!=1){
            if(view.SelectedItems().Size()>1)
                FileInfoHint().Text(L"항목 하나만 선택하면 상세 정보를 표시합니다.");
            return;
        }
        const auto picked=view.SelectedItems().GetAt(0);
        if(!IsCurrentFileListSelection(side,view,picked))return;
        auto selected=picked.try_as<ListViewItem>();
        if(!selected||!selected.Tag())return;
        const auto logical=unbox_value<std::uint64_t>(selected.Tag());
        auto const& state=window.fileLists[side];
        const auto route=pane.routeIds[pane.active];
        if(state.visibleRoute!=route||state.visibleTab!=pane.active)return;
        auto const found=std::find(state.renderedLogical.begin(),
                                  state.renderedLogical.end(),logical);
        if(found==state.renderedLogical.end())return;
        const auto rendered=static_cast<std::size_t>(
            std::distance(state.renderedLogical.begin(),found));
        if(rendered>=state.renderedPaths.size())return;
        auto const& session=pane.tabs[pane.active];
        auto const& snapshot=session.snapshot();
        std::size_t resident=0;
        const bool residentReady=snapshot.residentIndex(logical,resident);
        const auto* indexed=session.indexedItem(static_cast<std::size_t>(logical));
        const auto* item=residentReady?
            &snapshot.children[resident]:nullptr;
        if(!item&&!indexed)return;
        const std::wstring name=item?item->label:indexed->label;
        const std::wstring path=item?item->parsingName:indexed->parsingName;
        const bool folder=item?item->isFolder():indexed->isFolder();
        const bool filesystem=item?item->isFileSystem():indexed->isFileSystem();
        if(path!=state.renderedPaths[rendered])return;
        FileInfoHint().Text(side==0?L"왼쪽 창 선택 항목":L"오른쪽 창 선택 항목");
        FileInfoName().Text(hstring(name));
        FileInfoType().Text(folder?L"폴더":L"파일");
        FileInfoLocation().Text(filesystem?
            hstring(std::filesystem::path(path).parent_path().native()):
            hstring(L"가상 Shell 항목"));
        FileInfoSize().Text(folder?L"폴더":L"정보 없음");
        FileInfoModified().Text(L"정보 없음");
        // Cache-only presentation: no filesystem, provider, Shell or COM
        // query can run on the UI thread on a selection change.
        const bool indexedProjection=
            state.indexedNameProjection&&!state.indexToComplete&&
            session.indexedFrontier()==snapshot.nextOffset&&
            (state.sortMode<=1||
             (state.indexedMetadataSort&&
              !snapshot.truncated&&
              state.metadataCurrent(route,pane.active,session.nameIndex().size())));
        const std::size_t metadataIndex=indexedProjection?
            static_cast<std::size_t>(logical):resident;
        const bool metadataReady=(indexedProjection||residentReady)&&
            state.metadataCurrent(route,pane.active,
                indexedProjection?session.nameIndex().size():snapshot.children.size())&&
            metadataIndex<state.metadata.size();
        if(metadataReady){
            auto const& meta=state.metadata[metadataIndex];
            if(!folder&&meta.sizeKnown)FileInfoSize().Text(hstring(meta.bytesLabel));
            // The raw time can sort even when local display conversion failed.
            if(meta.dateKnown&&!meta.dateLabel.empty())
                FileInfoModified().Text(hstring(meta.dateLabel));
        }
        if(residentReady&&state.isCurrent(route,pane.active,snapshot.children.size())&&
           resident<state.details.size()&&!state.details[resident].typeLabel.empty())
            FileInfoType().Text(hstring(state.details[resident].typeLabel));
    }
    void MainWindow::UpdateFooterSummary()
    {
        const int side=ActiveWindowTab().model.activePane;
        auto view=side==0?LeftFiles():RightFiles();
        const auto& pane=ActiveWindowTab().model.panes[side];
        const auto& state=ActiveWindowTab().fileLists[side];
        auto const& snapshot=pane.tabs[pane.active].snapshot();
        std::size_t count=snapshot.children.size();
        bool incomplete=snapshot.truncated;
        const bool currentRoute=state.visibleRoute==pane.routeIds[pane.active]&&
            state.visibleTab==pane.active;
        if(currentRoute){
            const auto& session=pane.tabs[pane.active];
            // The index can cover every loaded entry without covering the folder.
            const bool indexedComplete=
                !snapshot.truncated&&state.indexedNameProjection&&
                !state.indexToComplete&&session.indexedFrontier()==snapshot.nextOffset;
            const bool preparingFilteredIndex=
                state.indexedMetadataSort&&state.indexedNameProjection&&
                (!indexedComplete||!state.metadataCurrent(
                    pane.routeIds[pane.active],pane.active,session.nameIndex().size()));
            if(state.filenameFilter.empty()){
                count=snapshot.nextOffset;
            }else{
                count=state.matchedFilterCount;
                incomplete=preparingFilteredIndex||
                    (!indexedComplete&&(incomplete||snapshot.baseOffset||
                     snapshot.residentEndOffset()<snapshot.nextOffset));
            }
        }
        std::size_t selected=0;
        bool ownsSelection=false;
        if(!mPopulatingFileLists&&currentRoute&&state.renderedFolder==snapshot.parsingName){
            try{
                const auto owner=view.Tag();
                ownsSelection=owner&&winrt::unbox_value<std::uint64_t>(owner)==
                    ActiveWindowTab().identity;
            }catch(...){}
        }
        if(ownsSelection){
            const auto selection=view.SelectedItems();
            const auto rows=view.Items();
            // Avoid repeated linear IndexOf scans on large multi-selections.
            const bool many=selection.Size()>8;
            std::unordered_set<void*> visibleRows;
            if(many){
                visibleRows.reserve(rows.Size());
                for(auto const& item:rows)visibleRows.insert(winrt::get_abi(item));
            }
            for(auto const& item:selection){
                const auto row=item.try_as<ListViewItem>();
                if(!row||!row.Tag())continue; // Group headings are not file items.
                std::uint32_t index=0;
                if(many?visibleRows.contains(winrt::get_abi(item)):rows.IndexOf(item,index))
                    ++selected;
            }
        }
        ItemCountText().Text(hstring(
            std::to_wstring(count)+(incomplete?L"+\uAC1C \uD56D\uBAA9":L"\uAC1C \uD56D\uBAA9")));
        SelectionCountText().Text(selected?
            hstring(std::to_wstring(selected)+L"\uAC1C \uC120\uD0DD\uB428"):hstring{});
        UpdateCommandAvailability();
        UpdateFileInfoPane();
    }
    void MainWindow::QueueSelectionPresentationUpdate()
    {
        if(mClosing)return;
        const auto weak=get_weak();
        DispatcherQueue().TryEnqueue([weak]{
            // A weak owner can still be alive while the window is closing.
            if(auto ui=weak.get();ui&&!ui->mClosing){
                ui->UpdateSelectionChrome();
                ui->UpdateFooterSummary();
            }
        });
    }
    void MainWindow::OnFileSelectionChanged(IInspectable const& sender,
        SelectionChangedEventArgs const& args)
    {
        if(mClosing)return;
        if(mPopulatingFileLists)return;
        auto view=sender.try_as<ListView>();
        if(!view)return;
        const int side=view==LeftFiles()?0:view==RightFiles()?1:-1;
        if(side<0)return;
        // A queued SelectionChanged may belong to a row discarded by a
        // filter/group rebuild or an earlier workspace. Do not let it
        // activate a pane or refresh commands for the new presentation.
        auto const& pane=ActiveWindowTab().model.panes[side];
        auto const& visible=ActiveWindowTab().fileLists[side];
        if(pane.active>=pane.routeIds.size()||
           visible.visibleRoute!=pane.routeIds[pane.active]||
           visible.visibleTab!=pane.active)return;
        bool ownedPresentation=false;
        try{
            ownedPresentation=view.Tag()&&
                winrt::unbox_value<std::uint64_t>(view.Tag())==
                    ActiveWindowTab().identity;
        }catch(...){}
        if(!ownedPresentation)return;
        // F05 headings are non-file presentation surfaces, never native
        // selection/transfer targets. A ListView parent can select even when
        // its child Button was clicked; remove any Tag-less heading first.
        std::vector<IInspectable> nonFiles;
        for(auto const& candidate:view.SelectedItems()){
            auto row=candidate.try_as<ListViewItem>();
            if(row&&!row.Tag())nonFiles.push_back(candidate);
        }
        if(!nonFiles.empty()){
            mPopulatingFileLists=true;
            for(auto const& item:nonFiles){
                std::uint32_t index=0;
                if(view.SelectedItems().IndexOf(item,index))
                    view.SelectedItems().RemoveAt(index);
            }
            mPopulatingFileLists=false;
        }
        // UI Automation and keyboard multi-selection can bypass Tapped.
        // Newly selecting an item makes that pane the command target.
        // Clearing selections (including watcher refreshes) never steals focus.
        bool newlySelectedFile=false;
        for(auto const& candidate:args.AddedItems()){
            auto row=candidate.try_as<ListViewItem>();
            if(!row||!row.Tag())continue;
            std::uint32_t currentIndex=0;
            std::uint32_t selectedIndex=0;
            // A delayed AddedItems row can still be visible but deselected.
            if(view.Items().IndexOf(candidate,currentIndex)&&
               view.SelectedItems().IndexOf(candidate,selectedIndex))
                newlySelectedFile=true;
        }
        const auto removed=args.RemovedItems();
        if(!newlySelectedFile&&(args.AddedItems().Size()||removed.Size())){
            bool removedCurrentFile=false;
            for(auto const& candidate:removed){
                auto row=candidate.try_as<ListViewItem>();
                if(!row||!row.Tag())continue;
                std::uint32_t currentIndex=0;
                std::uint32_t selectedIndex=0;
                if(view.Items().IndexOf(candidate,currentIndex)&&
                   !view.SelectedItems().IndexOf(candidate,selectedIndex)){
                    removedCurrentFile=true;
                    break;
                }
            }
            // Discard a delta for replaced or already reselected rows
            // without cancelling the current preview or republishing selection.
            if(!removedCurrentFile)return;
        }
        if(newlySelectedFile&&ActiveWindowTab().model.activePane!=side){
            ActivatePane(side);
            // Successful activation has already published selection and
            // queued preview for the new active pane.
            if(ActiveWindowTab().model.activePane==side)return;
        }
        UpdateSelectionChrome();
        if(ActiveWindowTab().model.activePane==side){
            UpdateFooterSummary();
            QueueTextPreview();
        }
    }
    void MainWindow::OnFileSelectionKeyUp(IInspectable const&,
        Input::KeyRoutedEventArgs const&)
    {
        QueueSelectionPresentationUpdate();
    }
    void MainWindow::ToggleNameFilter(int side)
    {
        auto box=side==0?LeftNameFilterBox():RightNameFilterBox();
        auto& show=ActiveWindowTab().fileLists[side].nameFilterEditorOpen;
        show=!show;
        SetNameFilterEditorVisible(box,show);
        if(show){
            box.Focus(FocusState::Programmatic);box.SelectAll();
            StatusText().Text(side==0?L"왼쪽 이름 필터를 표시했습니다.":L"오른쪽 이름 필터를 표시했습니다.");
        }else{
            // Closing is explicit; don't rely on a later TextChanged event.
            ApplyNameFilter(side,{});
            box.Text(L"");
            StatusText().Text(L"이름 필터를 닫았습니다.");
        }
    }
    void MainWindow::OnBackClicked(IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing||mFileOperations.pendingConfirmationToken())return;
        const auto& pane=ActiveWindowTab().model.panes[
            ActiveWindowTab().model.activePane];
        if(pane.active>=pane.pending.size()||pane.pending[pane.active]){
            StatusText().Text(L"현재 폴더 이동이 끝난 뒤 다시 시도하세요.");
            return;
        }
        if(!Current().canBack()) {
            StatusText().Text(L"이 탭에 이전 폴더가 없습니다.");return;
        }
        QueuePidl(ActiveWindowTab().model.activePane,Current().target(
            fxfile::shellnav::HistoryAction::Back),
            fxfile::shellnav::NavigationAction::Back);
    }
    void MainWindow::OnForwardClicked(IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing||mFileOperations.pendingConfirmationToken())return;
        const auto& pane=ActiveWindowTab().model.panes[
            ActiveWindowTab().model.activePane];
        if(pane.active>=pane.pending.size()||pane.pending[pane.active]){
            StatusText().Text(L"현재 폴더 이동이 끝난 뒤 다시 시도하세요.");
            return;
        }
        if(!Current().canForward()) {
            StatusText().Text(L"이 탭에 다음 폴더가 없습니다.");return;
        }
        QueuePidl(ActiveWindowTab().model.activePane,Current().target(
            fxfile::shellnav::HistoryAction::Forward),
            fxfile::shellnav::NavigationAction::Forward);
    }
    void MainWindow::OnUpClicked(IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing||mFileOperations.pendingConfirmationToken())return;
        const auto& pane=ActiveWindowTab().model.panes[
            ActiveWindowTab().model.activePane];
        if(pane.active>=pane.pending.size()||pane.pending[pane.active]){
            StatusText().Text(L"현재 폴더 이동이 끝난 뒤 다시 시도하세요.");
            return;
        }
        QueuePidl(ActiveWindowTab().model.activePane,Current().target(
            fxfile::shellnav::HistoryAction::Up),
            fxfile::shellnav::NavigationAction::Up);
    }
    bool MainWindow::AddressSuggestionsMatchEdit()
    {
        auto const& active=ActiveWindowTab();
        auto const& owner=mAddressSuggestionOwner;
        const int side=active.model.activePane;
        if(side<0||side>1||!owner.route||owner.side!=side||
           owner.windowIdentity!=active.identity||
           AddressBox().Text()!=hstring(owner.draft))return false;
        auto const& pane=active.model.panes[side];
        return pane.active<pane.routeIds.size()&&
               pane.routeIds[pane.active]==owner.route;
    }
    void MainWindow::HideAddressSuggestions()
    {
        mAddressSuggestionOwner={};
        AddressSuggestionPanel().Visibility(Visibility::Collapsed);
    }
    std::optional<std::vector<std::wstring>> MainWindow::CollectAddressSuggestions(
        std::wstring const& draft,std::wstring const* exactTarget)
    {
        auto prefix=draft;
        const auto first=prefix.find_first_not_of(L" \t\r\n");
        if(first!=std::wstring::npos&&prefix[first]==L'"')prefix.erase(0,first+1);
        if(prefix.size()<3||prefix.size()>1024)return std::nullopt;
        std::vector<std::wstring> choices;
        const size_t choiceLimit=exactTarget?1:8;
        choices.reserve(choiceLimit);
        auto offer=[&](std::wstring const& path){
            if(choices.size()>=choiceLimit||path.empty()||path.size()>32767||
               path.rfind(L"shell:",0)==0||path.size()<=prefix.size())return;
            if(::CompareStringOrdinal(path.c_str(),
                       static_cast<int>(prefix.size()),prefix.c_str(),
                       static_cast<int>(prefix.size()),TRUE)!=CSTR_EQUAL)return;
            // Case-insensitive prefix matching does not identify a target path.
            if(exactTarget&&path!=*exactTarget)return;
            if(std::find(choices.begin(),choices.end(),path)!=choices.end())return;
            choices.push_back(path);
        };
        // No disk, network, Shell or provider work runs while typing.
        auto const& model=ActiveWindowTab().model;
        for(int side=0;side<2&&choices.size()<choiceLimit;++side){
            if(side==1&&!model.split)continue;
            auto const& pane=model.panes[static_cast<size_t>(side)];
            for(auto const& tab:pane.tabs){
                offer(tab.snapshot().parsingName);
                if(choices.size()==choiceLimit)break;
            }
        }
        // Reuse committed snapshots from other open folder tabs as well.
        // Only inspect caches whose folder can overlap the typed prefix;
        // unrelated active folders must not exhaust the shared work budget.
        size_t inspected=0;
        auto offerChildren=[&](int side,size_t tab){
            if(choices.size()>=choiceLimit||inspected>=2048||
               (side==1&&!model.split))return;
            auto const& pane=model.panes[static_cast<size_t>(side)];
            if(tab>=pane.tabs.size()||
               (tab<pane.pending.size()&&pane.pending[tab]))return;
            auto const& folder=pane.tabs[tab].snapshot().parsingName;
            if(folder.empty()||folder.rfind(L"shell:",0)==0)return;
            const auto shared=(std::min)(prefix.size(),folder.size());
            if(::CompareStringOrdinal(folder.c_str(),static_cast<int>(shared),
                prefix.c_str(),static_cast<int>(shared),TRUE)!=CSTR_EQUAL)return;
            if(prefix.size()>folder.size()&&folder.back()!=L'\\'&&
               folder.back()!=L'/'&&prefix[folder.size()]!=L'\\'&&
               prefix[folder.size()]!=L'/')return;
            auto const& known=pane.tabs[tab].nameIndex();
            const auto limit=(std::min)(known.size(),static_cast<size_t>(2048));
            for(size_t i=0;i<limit&&choices.size()<choiceLimit&&inspected<2048;
                ++i,++inspected)
                if(known[i].isFolder()&&known[i].isFileSystem())
                    offer(known[i].parsingName);
        };
        const int activeSide=model.activePane;
        auto const& activePane=model.panes[static_cast<size_t>(activeSide)];
        offerChildren(activeSide,activePane.active);
        for(int side=0;side<2&&choices.size()<choiceLimit&&inspected<2048;++side){
            if(side==1&&!model.split)continue;
            auto const& pane=model.panes[static_cast<size_t>(side)];
            for(size_t tab=0;tab<pane.tabs.size()&&
                choices.size()<choiceLimit&&inspected<2048;++tab){
                if(side==activeSide&&tab==activePane.active)continue;
                offerChildren(side,tab);
            }
        }
        return choices;
    }
    void MainWindow::UpdateAddressSuggestions()
    {
        if(mClosing)return;
        auto editor=AddressBox();
        auto panel=AddressSuggestionPanel();
        auto rows=AddressSuggestionRows();
        ++mAddressFocusEpoch; // A rebuilt list supersedes deferred focus from its old rows.
        rows.Children().Clear();
        mAddressSuggestionOwner={};
        if(editor.Opacity()<0.5||
           editor.FocusState()==FocusState::Unfocused){
            panel.Visibility(Visibility::Collapsed);
            return;
        }
        const std::wstring draft(editor.Text().c_str());
        auto available=CollectAddressSuggestions(draft);
        if(!available){
            panel.Visibility(Visibility::Collapsed);
            return;
        }
        auto const& choices=*available;
        auto const& model=ActiveWindowTab().model;
        const int activeSide=model.activePane;
        auto const& activePane=model.panes[static_cast<size_t>(activeSide)];
        for(std::size_t candidateIndex=0;candidateIndex<choices.size();++candidateIndex){
            auto const& path=choices[candidateIndex];
            Button button;
            // Show the identifying final folder rather than the shared
            // beginning of a long path in narrow address chrome. These are
            // lexical path operations only: never probe disk/providers here.
            auto const candidatePath=std::filesystem::path(path);
            auto leaf=candidatePath.filename().native();
            if(leaf.empty())leaf=path;
            const auto parent=candidatePath.parent_path().filename().native();
            std::wstring display=leaf;
            if(!parent.empty()&&parent!=leaf&&leaf!=path)
                display+=L"  \u2014  "+parent;
            TextBlock candidateLabel;
            candidateLabel.Text(hstring(display));
            candidateLabel.TextTrimming(TextTrimming::CharacterEllipsis);
            candidateLabel.TextWrapping(TextWrapping::NoWrap);
            button.Content(candidateLabel);
            Microsoft::UI::Xaml::Controls::ToolTipService::SetToolTip(
                button,box_value(hstring(path)));
            // Keep the original full path as the command and UIA target.
            button.Tag(box_value(hstring(path)));
            button.HorizontalAlignment(HorizontalAlignment::Stretch);
            button.HorizontalContentAlignment(HorizontalAlignment::Left);
            button.Padding(Thickness{8,4,8,4});
            button.MinHeight(30);
            Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
                button,L"주소 후보: "+hstring(path));
            button.Click({this,&MainWindow::OnAddressSuggestionClicked});
            auto weak=get_weak();
            button.LostFocus([weak](
                IInspectable const& sender,RoutedEventArgs const& args){
                if(auto ui=weak.get();ui&&!ui->mClosing){
                    auto candidate=sender.try_as<Button>();
                    std::uint32_t liveIndex=0;
                    if(candidate&&ui->AddressSuggestionRows().Children().IndexOf(candidate,liveIndex))
                        ui->OnAddressLostFocus(sender,args);
                }
            });
            // Candidate Buttons can handle arrows for default focus navigation.
            // The handled-event path keeps focus within the bounded candidate set.
            button.AddHandler(UIElement::KeyDownEvent(),
                winrt::box_value(Input::KeyEventHandler{[weak,candidateIndex](IInspectable const& sender,
                Input::KeyRoutedEventArgs const& args){
                const auto key=args.Key();
                if(key!=Windows::System::VirtualKey::Escape&&
                   key!=Windows::System::VirtualKey::Up&&
                   key!=Windows::System::VirtualKey::Down)return;
                if(auto ui=weak.get()){
                    if(ui->mClosing)return;
                    if(ui->AddressSuggestionPanel().Visibility()!=Visibility::Visible||
                       !ui->AddressSuggestionsMatchEdit())return;
                    const auto siblings=ui->AddressSuggestionRows().Children();
                    if(candidateIndex>=siblings.Size())return;
                    auto candidate=sender.try_as<Button>();
                    std::uint32_t liveIndex=0;
                    if(!candidate||!siblings.IndexOf(candidate,liveIndex)||
                       liveIndex!=candidateIndex)return;
                    if(key==Windows::System::VirtualKey::Escape){
                        if(args.KeyStatus().WasKeyDown){
                            args.Handled(true);
                            return;
                        }
                        ui->HideAddressSuggestions();
                        ui->AddressBox().Focus(FocusState::Keyboard);
                        args.Handled(true);
                        return;
                    }
                    if(key==Windows::System::VirtualKey::Up&&candidateIndex==0){
                        // Back to editing, without navigating a pending path.
                        ui->AddressBox().Focus(FocusState::Keyboard);
                        args.Handled(true);
                        return;
                    }
                    const auto target=(key==Windows::System::VirtualKey::Down)?
                        candidateIndex+1:candidateIndex-1;
                    if(target<siblings.Size()){
                        if(auto next=siblings.GetAt(static_cast<std::uint32_t>(target))
                                .try_as<Button>()){
                            next.Focus(FocusState::Keyboard);
                        }
                    }
                    // At the final row, stay on that row instead of allowing
                    // the key to escape to an unrelated window control.
                    args.Handled(true);
                }
            }}),true);
            rows.Children().Append(button);
        }
        // An absent in-memory candidate is not an invalid path. Keep the
        // existing Enter submission usable without disk or network probing.
        AddressSuggestionEmptyText().Visibility(
            choices.empty()?Visibility::Visible:Visibility::Collapsed);
        if(activePane.active<activePane.routeIds.size())
            mAddressSuggestionOwner={draft,ActiveWindowTab().identity,
                activePane.routeIds[activePane.active],activeSide};
        panel.Visibility(Visibility::Visible);
    }
    void MainWindow::OnAddressTextChanged(IInspectable const&,
        TextChangedEventArgs const&)
    {
        if(mClosing)return;
        // A delayed duplicate update must not replace the current candidate
        // buttons, especially when keyboard focus has moved to one of them.
        if(AddressSuggestionPanel().Visibility()==Visibility::Visible&&
           AddressSuggestionsMatchEdit())return;
        UpdateAddressSuggestions();
    }
    void MainWindow::OnAddressSuggestionClicked(IInspectable const& sender,
        RoutedEventArgs const&)
    {
        auto button=sender.try_as<Button>();
        if(mClosing||!button||!button.Tag()||
           AddressSuggestionPanel().Visibility()!=Visibility::Visible||
           !AddressSuggestionsMatchEdit())return;
        std::uint32_t liveIndex=0;
        if(!AddressSuggestionRows().Children().IndexOf(button,liveIndex))return;
        const auto path=std::wstring(unbox_value<hstring>(button.Tag()).c_str());
        // The owning draft may still match after a cached folder changes.
        auto const available=CollectAddressSuggestions(mAddressSuggestionOwner.draft,&path);
        if(!available||available->empty()){
            AddressBox().Focus(FocusState::Programmatic);
            UpdateAddressSuggestions();
            return;
        }
        const bool submitted=OpenFolder(path);
        if(!submitted){
            AddressBox().Focus(FocusState::Programmatic);
            return;
        }
        HideAddressSuggestions();
        // A suggestion is a pending Shell request, not a committed folder.
        // Match Enter submission: keep the last successful address until
        // the isolated navigation result is accepted for this PaneTab.
        // Do not reset the edit box later from a stale failure callback.
        const auto committed=Current().snapshot().parsingName;
        // End editing before a programmatic TextChanged can rebuild candidates.
        AddressBox().Opacity(0.0);
        AddressBox().Text(hstring(FriendlyAddress(committed)));
        UpdateBreadcrumb(committed);
        AddressDisplayButton().Visibility(Visibility::Visible);
    }
    void MainWindow::OnAddressKeyDown(IInspectable const&,
                                     Input::KeyRoutedEventArgs const& args)
    {
        // A queued key can outlive Escape or a successful submission.
        // Candidate focus is allowed, but only while the editor is open.
        if(mClosing||AddressBox().Opacity()<0.5||
           AddressDisplayButton().Visibility()!=Visibility::Collapsed)return;
        if(args.Key()==Windows::System::VirtualKey::Down &&
           AddressSuggestionPanel().Visibility()==Visibility::Visible&&
           AddressSuggestionsMatchEdit()&&
           AddressSuggestionRows().Children().Size()>0){
            if(auto first=AddressSuggestionRows().Children().GetAt(0)
                    .try_as<Button>()){
                first.Focus(FocusState::Keyboard);
            }
            args.Handled(true);
            return;
        }
        if (args.Key()==Windows::System::VirtualKey::Enter) {
            const auto requested=ResolveFriendlyAddress(
                std::wstring(AddressBox().Text().c_str()));
            if(requested.find_first_not_of(L" \t\r\n")==std::wstring::npos){
                StatusText().Text(L"이동할 주소를 입력하세요.");
                args.Handled(true);
                return;
            }
            const bool submitted=OpenFolder(requested);
            if(!submitted){
                args.Handled(true);
                return;
            }
            HideAddressSuggestions();
            // A submitted path is not a committed location. Keep the chrome
            // on the last valid folder until the isolated Shell result wins.
            // Do this on Enter, not on a later Failed callback, which could
            // otherwise erase a newer address currently being typed.
            const auto committed=Current().snapshot().parsingName;
            AddressBox().Opacity(0.0);
            AddressBox().Text(hstring(FriendlyAddress(committed)));
            UpdateBreadcrumb(committed);
            AddressDisplayButton().Visibility(Visibility::Visible);
            args.Handled(true);
        }
        else if (args.Key()==Windows::System::VirtualKey::Escape) {
            // A held key must not cancel the draft after closing candidates.
            if(args.KeyStatus().WasKeyDown){
                args.Handled(true);
                return;
            }
            if(AddressSuggestionPanel().Visibility()==Visibility::Visible){
                HideAddressSuggestions();
                args.Handled(true);
                return;
            }
            const auto address=Current().snapshot().parsingName;
            AddressBox().Opacity(0.0);
            AddressBox().Text(hstring(FriendlyAddress(address)));
            UpdateBreadcrumb(address);
            AddressDisplayButton().Visibility(Visibility::Visible);
            StatusText().Text(L"주소 입력을 취소했습니다.");
            args.Handled(true);
        }
    }
    void MainWindow::OnAddressGotFocus(IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing||AddressBox().FocusState()==FocusState::Unfocused)return;
        ++mAddressFocusEpoch;
        AddressDisplayButton().Visibility(Visibility::Collapsed);
        AddressBox().Opacity(1.0);
        AddressBox().SelectAll();
    }
    void MainWindow::OnAddressLostFocus(IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing||AddressBox().FocusState()!=FocusState::Unfocused)return;
        // Pointer Click arrives before this deferred focus reconciliation.
        // Keep the edit open while focus is on the editor or a live candidate.
        if(AddressSuggestionPanel().Visibility()==Visibility::Visible){
            auto weak=get_weak();
            const auto editEpoch=mAddressFocusEpoch;
            DispatcherQueue().TryEnqueue([weak,editEpoch]{
                if(auto ui=weak.get()){
                    if(ui->mClosing||ui->mAddressFocusEpoch!=editEpoch||
                       ui->AddressBox().FocusState()!=FocusState::Unfocused||
                       ui->AddressSuggestionPanel().Visibility()!=Visibility::Visible||
                       !ui->AddressSuggestionsMatchEdit())
                        return;
                    for(auto const& item:ui->AddressSuggestionRows().Children()){
                        if(auto candidate=item.try_as<Button>();
                           candidate&&candidate.FocusState()!=FocusState::Unfocused)
                            return;
                    }
                    ui->HideAddressSuggestions();
                    ui->OnAddressLostFocus(nullptr,nullptr);
                }
            });
            return;
        }
        const auto address=Current().snapshot().parsingName;
        AddressBox().Text(hstring(FriendlyAddress(address)));
        UpdateBreadcrumb(address);
        AddressBox().Opacity(0.0);
        AddressDisplayButton().Visibility(Visibility::Visible);
    }
    void MainWindow::OnAddressDisplayClicked(IInspectable const&,RoutedEventArgs const&)
    {
        if(mClosing||mFileOperations.pendingConfirmationToken())return;
        ++mAddressFocusEpoch;
        HideAddressSuggestions();
        AddressDisplayButton().Visibility(Visibility::Collapsed);
        AddressBox().Opacity(1.0);
        if(!AddressBox().Focus(FocusState::Programmatic)&&
           AddressBox().FocusState()==FocusState::Unfocused){
            OnAddressLostFocus(nullptr,nullptr);
            return;
        }
        AddressBox().SelectAll();
    }
    void MainWindow::UpdateBreadcrumb(std::wstring const& address)
    {
        auto panel=BreadcrumbPanel();panel.Children().Clear();
        struct Segment{std::wstring label,target;};std::vector<Segment> segments;
        const auto friendly=FriendlyAddress(address);
        const bool shellAddress=address.size()>=6&&
            ::CompareStringOrdinal(address.data(),6,L"shell:",6,TRUE)==CSTR_EQUAL;
        if(shellAddress||friendly!=address){segments.push_back({friendly,address});}
        else if(address.size()>=3&&address[1]==L':'&&
                ((address[0]>=L'A'&&address[0]<=L'Z')||
                 (address[0]>=L'a'&&address[0]<=L'z'))&&
                (address[2]==L'\\'||address[2]==L'/')){
            // A drive designator alone is relative to that drive's working
            // directory. Always keep the separator in the clickable root.
            constexpr wchar_t separators[]=L"\\/";
            segments.push_back({address.substr(0,2),address.substr(0,3)});
            auto start=address.find_first_not_of(separators,3);
            while(start!=std::wstring::npos){
                const auto end=address.find_first_of(separators,start);
                segments.push_back({address.substr(start,end==std::wstring::npos?
                    end:end-start),address.substr(0,end)});
                if(end==std::wstring::npos)break;
                start=address.find_first_not_of(separators,end);
            }
        }else{
            try{
                std::filesystem::path built;
                for(auto const& part:std::filesystem::path(address)){
                    built/=part;auto label=part.native();
                    while(label.size()>1&&(label.back()==L'\\'||label.back()==L'/'))label.pop_back();
                    if(!label.empty())segments.push_back({label,built.native()});
                }
            }catch(...){segments.push_back({friendly,address});}
        }
        auto add=[&](Segment const& seg,bool current){
            Button button;button.Height(28);button.MinWidth(0);button.Padding(Thickness{6.0,0.0,6.0,0.0});
            button.CornerRadius(CornerRadius{4.0});button.BorderThickness(Thickness{0.0});button.Background(nullptr);
            button.Content(winrt::box_value(hstring(seg.label)));button.Tag(winrt::box_value(hstring(seg.target)));
            button.FontWeight(current?Windows::UI::Text::FontWeights::SemiBold():Windows::UI::Text::FontWeights::Normal());
            Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(button,L"\uC8FC\uC18C \uACBD\uB85C: "+hstring(seg.label));
            button.Click({this,&MainWindow::OnBreadcrumbSegmentClicked});
            auto weak=get_weak();
            using Microsoft::UI::Xaml::Input::PointerEventHandler;
            button.AddHandler(UIElement::PointerPressedEvent(),
                box_value(PointerEventHandler{[weak](
                    IInspectable const& sender,
                    Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const& args){
                    auto target=sender.try_as<Button>();
                    if(!target||!target.Tag()||
                       !args.GetCurrentPoint(target).Properties().IsMiddleButtonPressed())return;
                    if(auto ui=weak.get();ui&&ui->IsLiveBreadcrumbButton(target)){
                        const auto path=std::wstring(
                            unbox_value<hstring>(target.Tag()).c_str());
                        ui->OpenFolderInNewPaneTab(
                            ui->ActiveWindowTab().model.activePane,path,target);
                        args.Handled(true);
                    }
                }}),true);
            panel.Children().Append(button);
        };
        auto separator=[&](){TextBlock glyph;glyph.Text(L"\u203A");glyph.Opacity(0.52);glyph.VerticalAlignment(VerticalAlignment::Center);panel.Children().Append(glyph);};
        if(segments.empty())segments.push_back({friendly,address});
        if(segments.size()>4){
            add(segments.front(),false);separator();
            Segment ellipsis{L"\u2026",segments[segments.size()-4].target};add(ellipsis,false);separator();
            for(size_t i=segments.size()-3;i<segments.size();++i){add(segments[i],i+1==segments.size());if(i+1<segments.size())separator();}
        }else for(size_t i=0;i<segments.size();++i){add(segments[i],i+1==segments.size());if(i+1<segments.size())separator();}
    }
    bool MainWindow::IsLiveBreadcrumbButton(Button const& button)
    {
        if(mClosing||!button||AddressDisplayButton().Visibility()!=Visibility::Visible)
            return false;
        // Rebuilding even the same address replaces the whole button list.
        std::uint32_t index{};
        return BreadcrumbPanel().Children().IndexOf(button,index);
    }
    void MainWindow::OnBreadcrumbSegmentClicked(IInspectable const& sender,RoutedEventArgs const&)
    {
        auto button=sender.try_as<Button>();if(!IsLiveBreadcrumbButton(button)||!button.Tag())return;
        OpenFolder(std::wstring(winrt::unbox_value<hstring>(button.Tag()).c_str()));
    }
    void MainWindow::OnQuickSearchKeyDown(IInspectable const&,
        Input::KeyRoutedEventArgs const& args)
    {
        if(args.Key()!=Windows::System::VirtualKey::Enter)return;
        const auto term=std::wstring(QuickSearchBox().Text().c_str());
        if(term.empty()){
            StatusText().Text(L"검색어를 입력하세요.");
            args.Handled(true);
            return;
        }
        auto& pane=ActiveWindowTab().model.panes[static_cast<size_t>(ActiveWindowTab().model.activePane)];
        const auto& path=pane.filesystemPaths[pane.active];
        if(path.empty()){
            StatusText().Text(L"현재 파일 시스템 폴더에서만 빠른 검색을 실행할 수 있습니다.");
            args.Handled(true);
            return;
        }
        ShowSearchPanel();
        SearchScopeBox().Text(hstring(path));
        SearchTermBox().Text(hstring(term));
        UpdateSearchModeGuidance();
        OnRunSearch(nullptr,nullptr);
        args.Handled(true);
    }
    void MainWindow::OnShellSizeChanged(IInspectable const&,
        SizeChangedEventArgs const& args)
    {
        OnHomeOverviewSizeChanged(nullptr,args);
        OnSearchPanelSizeChanged(nullptr,args);
        const auto width=args.NewSize().Width;mShellWidth=width;
        NavigationColumn().Width(GridLength{width<1040?156.0:188.0,GridUnitType::Pixel});
        QuickSearchBox().Width(width<820?120.0:(width<1060?150.0:220.0));
        for(int side=0;side<2;++side){
            const int profile=DetailLayoutProfile(side);
            if(mDetailLayoutProfiles[side]!=profile){
                mDetailLayoutProfiles[side]=profile;
                if(mColumnControlsReady&&!ActiveWindowTab().model.panes[side].tabs.empty())FillFiles(side);
            }else ApplyDetailColumnLayout(side);
        }
    }
    void MainWindow::OnHomeOverviewSizeChanged(IInspectable const&,
        SizeChangedEventArgs const&)
    {
        auto home=HomeOverviewPanel();
        if(mClosing||!home||home.Visibility()!=Visibility::Visible)return;
        const auto root=RootShell();
        if(root.ActualHeight()<=0)return;
        const auto rows=root.RowDefinitions();
        double chrome=0.0;
        for(std::uint32_t i=0;i<rows.Size();++i){
            // Home and the file panes share only the remaining height.
            if(i!=4&&i!=7)chrome+=rows.GetAt(i).ActualHeight();
        }
        // Keep the tab/header plus actual file rows usable when restoring a
        // compact window. The existing Home ScrollViewer exposes overflow.
        constexpr double minimumFilePane=160.0;
        const double maximum=(std::clamp)(
            root.ActualHeight()-chrome-minimumFilePane,0.0,280.0);
        if(std::abs(home.MaxHeight()-maximum)>0.5)home.MaxHeight(maximum);
    }
    void MainWindow::OpenFolderInNewPaneTab(
        int side,std::wstring path,Button const& breadcrumbOwner)
    {
        if(side<0||side>1||path.empty())return;
        auto const& window=ActiveWindowTab();
        auto const& model=window.model;
        if(side==1&&!model.split)return;
        auto const& pane=model.panes[static_cast<size_t>(side)];
        if(pane.active>=pane.routeIds.size()||pane.active>=pane.tabs.size())return;
        const auto originWindow=window.identity;
        const auto originRoute=pane.routeIds[pane.active];
        const auto originFolder=pane.tabs[pane.active].snapshot().parsingName;
        // The UIA ListViewItem/Button still owns an in-flight PointerPressed.
        // Never rebuild its visual tree or reallocate its model until the
        // routed pointer event has returned to the WinUI dispatcher.
        auto weak=get_weak();
        DispatcherQueue().TryEnqueue([weak,side,originWindow,originRoute,originFolder,
                                      breadcrumbOwner,path=std::move(path)]() mutable {
            auto ui=weak.get();
            if(!ui||ui->mClosing)return;
            auto& liveWindow=ui->ActiveWindowTab();
            if(liveWindow.identity!=originWindow)return;
            auto& current=liveWindow.model;
            // The route can survive a folder change. Breadcrumbs must
            // still belong to the displayed path when the command runs.
            if(breadcrumbOwner&&(current.activePane!=side||
               !ui->IsLiveBreadcrumbButton(breadcrumbOwner)))return;
            if(side==1&&!current.split)return;
            auto const& active=current.panes[static_cast<size_t>(side)];
            if(active.active>=active.routeIds.size()||
               active.active>=active.tabs.size()||
               active.active>=active.pending.size()||active.pending[active.active]||
               active.routeIds[active.active]!=originRoute||
               active.tabs[active.active].snapshot().parsingName!=originFolder)return;
            if(active.tabs.size()>=fxfile::explorerui::kMaxTabsPerPane){
                ui->StatusText().Text(L"창마다 탭은 최대 32개까지 지원합니다.");
                return;
            }
            if(!ui->mWorkspace.dispatch(fxfile::explorerui::Command::AddTab,side)
                          .accepted)return;
            ui->mFileOperations.invalidateRenameOwnerOnNavigation();
            ui->mFileFavorites.invalidateOpen();
            ui->mWorkspaceRestore.reset(side);
            const auto request=ui->QueuePath(side,std::move(path));
            // Rebuild the new tab without replacing a synchronous rejection.
            const auto status=request?
                hstring(L"새 탭의 폴더를 불러오는 중입니다."):ui->StatusText().Text();
            ui->Refresh(status);
        });
    }
    void MainWindow::OnNewTabClicked(IInspectable const&,RoutedEventArgs const&)
    {
        auto& pane=ActiveWindowTab().model.panes[static_cast<size_t>(ActiveWindowTab().model.activePane)];
        if (pane.tabs.size()>=32) {
            StatusText().Text(L"창마다 탭은 최대 32개까지 지원합니다.");
            return;
        }
        fxfile::shellnav::Location start(
            pane.tabs[pane.active].snapshot().folder);
        if(!start.valid()) {
            StatusText().Text(L"먼저 현재 폴더를 불러와 주세요.");
            return;
        }
        if(!mWorkspace.dispatch(fxfile::explorerui::Command::AddTab,
                            ActiveWindowTab().model.activePane).accepted)return;
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        QueuePidl(ActiveWindowTab().model.activePane,std::move(start),
                  fxfile::shellnav::NavigationAction::Open);
        // QueuePidl records rejection synchronously. Refresh the new tab
        // without replacing that failure message with a loading status.
        const auto status=mNavigationLoadingRequest?
            hstring(L"새 탭의 폴더를 불러오는 중입니다."):StatusText().Text();
        Refresh(status);
    }
    bool MainWindow::CanDetachFolder() const
    {
        return !mClosing&&!mFileOperations.busy()&&
            !mFileOperations.pendingConfirmationToken()&&!mPendingNameEdit&&
            !mSessionCoordinator.hasPendingMutation()&&
            !mWorkspaceRestore.active(0)&&!mWorkspaceRestore.active(1);
    }
    void MainWindow::OnDetachFolderTabClicked(IInspectable const&,RoutedEventArgs const&)
    {
        if(!CanDetachFolder()||mDetachPending||!mDetachLauncher)return;
        try{
            auto ticket=DetachSeed::capture(mWorkspace,mSessionCoordinator.restoreEpoch(),
                mPaneSplitGeneration);
            if(!ticket){
                StatusText().Text(L"확정된 파일 시스템 폴더 탭만 이동할 수 있습니다. 원본 패널에 탭 한 개를 남기고 탐색 기록 제한을 확인하세요.");
                return;
            }
            auto weak=get_weak();
            mDetachPending=true;
            const auto serial=++mDetachSerial;
            const bool started=mDetachLauncher(*ticket,
                [weak,ticket=*ticket,serial](bool accepted){
                    auto ui=weak.get();
                    if(!ui||!ui->mDetachPending||ui->mDetachSerial!=serial)return false;
                    ui->mDetachPending=false;
                    if(!ui->CanDetachFolder()||!ticket.stillOwns(
                        ui->mWorkspace,ui->mSessionCoordinator.restoreEpoch(),
                        ui->mPaneSplitGeneration))return false;
                    if(!accepted){
                        ui->StatusText().Text(L"새 창에서 폴더를 열지 못했습니다. 원본 탭은 유지했습니다.");
                        return false;
                    }
                    auto const& pane=ui->ActiveWindowTab().model.panes[ticket.side];
                    ui->mSessionCoordinator.invalidatePendingRestore();
                    ui->CloseFolderTab(ticket.side,pane.active);
                    auto const& surviving=ui->ActiveWindowTab().model.panes[ticket.side].routeIds;
                    const bool moved=std::find(surviving.begin(),surviving.end(),ticket.route)==surviving.end();
                    if(moved)ui->StatusText().Text(L"폴더 탭을 새 창으로 옮겼습니다.");
                    return moved;
                });
            if(!started){
                mDetachPending=false;
                StatusText().Text(L"새 창을 시작하지 못했습니다. 원본 탭은 유지했습니다.");
            }
        }catch(...){
            mDetachPending=false;
            StatusText().Text(L"새 창 이동을 시작하지 못했습니다. 원본 탭은 유지했습니다.");
        }
    }
    bool MainWindow::StartDetachedFolder(DetachSeed seed,DetachCompletion completion)
    {
        if(!mDetachedSession||mClosing||mInboundDetach)return false;
        mInboundDetach=std::move(seed);
        mDetachCompletion=std::move(completion);
        if(!mWorkspace.dispatch(fxfile::explorerui::Command::ToggleSplit).accepted)
            return false;
        ApplyActiveWindowTab(L"새 창에서 폴더를 여는 중입니다.");
        mDetachRoute=ActiveWindowTab().model.panes[0].routeIds[0];
        mDetachRequest=QueuePath(0,mInboundDetach->path);
        // Keep the existing hidden right-pane seed policy. It is not an
        // acknowledgement for the transferred left folder.
        if(mDetachRequest)QueuePath(1,mInboundDetach->path);
        return mDetachRequest!=0;
    }
    void MainWindow::FinishDetachedFolder(bool accepted)
    {
        if(!mDetachCompletion||!mInboundDetach)return;
        auto completion=std::move(mDetachCompletion);
        mDetachCompletion={};
        auto seed=std::move(*mInboundDetach);
        mInboundDetach.reset();
        mDetachRequest=mDetachRoute=0;
        bool ready=false;
        try{
            if(accepted&&!mClosing&&seed.acceptTarget(mWorkspace)){
                UpdateSort(seed.sort);
                if(ActiveWindowTab().fileLists[0].sortMode==seed.sort){
                    fileBar()->SetViewIndex(static_cast<int>(seed.view));
                    Refresh(L"새 창에 폴더 탭을 열었습니다.");
                    Activate();
                    ready=!mClosing;
                    auto weak=get_weak();
                    // Focus only this XamlRoot while it owns the foreground.
                    DispatcherQueue().TryEnqueue([weak]{
                        if(auto ui=weak.get();ui&&!ui->mClosing&&
                           ui->mDetailColumnHoverHwnd&&
                           ::GetForegroundWindow()==ui->mDetailColumnHoverHwnd)
                            (void)ui->LeftFiles().Focus(FocusState::Keyboard);
                    });
                }
            }
        }catch(...){ready=false;}
        ready=ready&&!mClosing;
        bool moved=false;
        try{moved=completion(ready);}catch(...){}
        if(ready){
            if(!moved)StatusText().Text(L"원본 탭이 바뀌어 새 창에 복사본만 열었습니다.");
        }else if(!mClosing){
            PrepareXamlForClose();
            Close();
        }
    }
    void MainWindow::CloseFolderTab(int side,std::size_t index)
    {
        if(mClosing||side<0||side>1)return;
        auto& model=ActiveWindowTab().model;
        if(side==1&&!model.split)return;
        auto& pane=model.panes[static_cast<std::size_t>(side)];
        if(index>=pane.tabs.size())return;
        if(pane.tabs.size()<=1){
            StatusText().Text(L"각 패널에는 폴더 탭을 최소 한 개 유지해야 합니다.");
            return;
        }
        // A background tab's close X must not select it or steal pane focus.
        const bool visible=index==pane.active;
        const bool activeSearch=visible&&model.activePane==side;
        const auto previousActive=pane.active;
        const auto countBefore=pane.tabs.size();
        const auto change=mWorkspace.dispatch(
            fxfile::explorerui::Command::CloseTabAt,side,index);
        if(!change.accepted)return;
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        if(activeSearch){
            mSearchController.invalidate();
            ResetInterruptedSearchPresentation(
                L"검색 중인 폴더 탭을 닫아 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        }
        // Accepted search rows stay scoped to the same route, even when
        // closing an earlier background tab shifts its numerical index.
        // No other context changes are allowed by the rebase helper.
        if(!visible&&index<previousActive&&model.activePane==side&&
           mSearchResultValid){
            const auto live=SearchContext();
            (void)fxfile::previewsearch::SearchController::
                rebaseAfterEarlierTabClosed(mSearchResultContext,live);
        }
        mShellNavigation->forget(change.releasedRoute);
        mWorkspaceRestore.reset(side);
        // Preserve the TabViewItem identity and focus of every surviving tab.
        // RefreshTabs removes only trailing items, so remove the requested
        // visual index here before it rebinds the surviving headers.
        auto view=side==0?LeftTabs():RightTabs();
        if(view.TabItems().Size()==countBefore){
            const bool wasPopulating=mPopulatingTabs;
            mPopulatingTabs=true;
            try{view.TabItems().RemoveAt(static_cast<std::uint32_t>(index));}
            catch(...){/* RefreshTabs will reconcile the remaining strip. */}
            mPopulatingTabs=wasPopulating;
        }
        if(visible)Refresh(L"폴더 탭을 닫았습니다.");
        else{
            RefreshTabs(side);
            if(index<previousActive){
                // The route and folder are unchanged, but the active tab's
                // numerical index moved. Rebind selected rows by parsing path;
                // restart only the two tab-indexed metadata/detail workers.
                FillFiles(side);
                ScheduleFileMetadata(side);
                ScheduleFileDetails(side);
                if(model.activePane==side){
                    UpdateCommandAvailability();
                    UpdateFooterSummary();
                }
            }
            StatusText().Text(L"폴더 탭을 닫았습니다.");
        }
    }
    void MainWindow::OnCloseTabClicked(IInspectable const&,RoutedEventArgs const&)
    {
        const auto side=ActiveWindowTab().model.activePane;
        CloseFolderTab(side,ActiveWindowTab().model.panes[side].active);
    }
    void MainWindow::OnPaneTabCloseRequested(
        TabView const& sender,TabViewTabCloseRequestedEventArgs const& args)
    {
        if(mClosing||mPopulatingTabs)return;
        const int side=sender==LeftTabs()?0:sender==RightTabs()?1:-1;
        if(side<0||(side==1&&!ActiveWindowTab().model.split))return;
        const auto requested=args.Tab();
        if(!requested)return;
        auto const& pane=ActiveWindowTab().model.panes[static_cast<std::size_t>(side)];
        std::size_t index=0;
        const auto items=sender.TabItems();
        for(;index<items.Size();++index)
            if(items.GetAt(static_cast<std::uint32_t>(index)).as<TabViewItem>()==requested)
                break;
        if(index>=items.Size()||index>=pane.routeIds.size())return;
        const auto identity=ActiveWindowTab().identity;
        const auto route=pane.routeIds[index];
        if(!route||winrt::unbox_value_or<std::uint64_t>(requested.Tag(),0)!=route)return;
        // TabView owns the pointer event: defer any tab-strip/model rebuild.
        // Another queued close can shift indices before this task executes.
        // Resolve the original route again instead of dropping a valid click.
        auto weak=get_weak();
        const auto splitGeneration=mPaneSplitGeneration;
        DispatcherQueue().TryEnqueue([weak,side,identity,route,splitGeneration]{
            auto ui=weak.get();
            if(!ui||ui->mClosing||ui->ActiveWindowTab().identity!=identity)return;
            if(side==1&&ui->mPaneSplitGeneration!=splitGeneration)return;
            auto const& current=ui->ActiveWindowTab().model.panes[side];
            std::size_t liveIndex=0;
            while(liveIndex<current.routeIds.size()&&
                  current.routeIds[liveIndex]!=route)
                ++liveIndex;
            if(liveIndex==current.routeIds.size())return;
            ui->CloseFolderTab(side,liveIndex);
        });
    }
    void MainWindow::OnSplitClicked(IInspectable const&,RoutedEventArgs const&)
    {
        if(!mWorkspace.dispatch(fxfile::explorerui::Command::ToggleSplit)
                  .accepted)return;
        ++mPaneSplitGeneration;
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        ApplyPaneSplitLayout();
        auto splitButton=SplitButton();
        auto splitLabel=hstring(ActiveWindowTab().model.split?
            L"\uB2E8\uC77C \uCC3D":L"\uBD84\uD560 \uCC3D");
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            splitButton,splitLabel);
        ToolTipService::SetToolTip(splitButton,winrt::box_value(splitLabel));
        Refresh(ActiveWindowTab().model.split?L"두 창이 독립적으로 열렸습니다.":L"단일 창으로 표시합니다. 다른 창의 상태는 유지됩니다.");
    }
    void MainWindow::OnActivateLeft(IInspectable const&,RoutedEventArgs const&)
    {
        ActivatePane(0);
        StatusText().Text(L"왼쪽 창을 선택했습니다.");
    }
    void MainWindow::OnActivateRight(IInspectable const&,RoutedEventArgs const&)
    {
        ActivatePane(1);
        StatusText().Text(L"오른쪽 창을 선택했습니다.");
    }
    void MainWindow::OnHomeClicked(IInspectable const&,RoutedEventArgs const&)
    {
        ShowHomeOverview();
    }
    void MainWindow::OnDocumentsClicked(IInspectable const&,RoutedEventArgs const&)
    {
        OpenFolder((HomePath()/L"Documents").native());
    }
    void MainWindow::OnDownloadsClicked(IInspectable const&,RoutedEventArgs const&)
    {
        OpenFolder((HomePath()/L"Downloads").native());
    }
    void MainWindow::OnLeftTabSelectionChanged(
        IInspectable const& sender,SelectionChangedEventArgs const&)
    {
        auto view=sender.as<TabView>();
        if (mPopulatingTabs || view.SelectedIndex()<0) return;
        auto& pane=ActiveWindowTab().model.panes[0];
        if (static_cast<size_t>(view.SelectedIndex())>=pane.tabs.size())return;
        // WinUI raises deferred SelectionChanged for programmatic strip
        // rebuilds. Only a DIFFERENT selected tab is user navigation.
        if (static_cast<size_t>(view.SelectedIndex())==pane.active)return;
        // Keyboard navigation may select the next TabViewItem before that
        // item's focus state changes. Retain its identity across Refresh.
        const auto index=static_cast<size_t>(view.SelectedIndex());
        const auto selectedTab=view.TabItems().GetAt(
            static_cast<uint32_t>(index)).as<TabViewItem>();
        const auto windowIdentity=ActiveWindowTab().identity;
        if(!mWorkspace.dispatch(fxfile::explorerui::Command::SelectTab,0,
                 static_cast<size_t>(view.SelectedIndex())).accepted)return;
        mSessionCoordinator.invalidatePendingRestore();
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        mSearchController.invalidate();
        ResetInterruptedSearchPresentation(
            L"폴더 탭이 바뀌어 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        Refresh(L"왼쪽 탭을 선택했습니다.");
        // Restore the selected tab's keyboard focus even when it was not
        // focused yet at SelectionChanged. Never focus a different workspace,
        // panel tab or replaced TabViewItem after the synchronous refresh.
        if(!mClosing&&
           ActiveWindowTab().identity==windowIdentity&&
           ActiveWindowTab().model.activePane==0&&
           ActiveWindowTab().model.panes[0].active==index&&
           view.SelectedIndex()==static_cast<int32_t>(index)&&
           view.TabItems().Size()>index){
            const auto liveTab=view.TabItems().GetAt(
                static_cast<uint32_t>(index)).as<TabViewItem>();
            if(liveTab==selectedTab)
                (void)liveTab.Focus(FocusState::Keyboard);
        }
    }
    void MainWindow::OnRightTabSelectionChanged(
        IInspectable const& sender,SelectionChangedEventArgs const&)
    {
        auto view=sender.as<TabView>();
        if (mPopulatingTabs || view.SelectedIndex()<0 || !ActiveWindowTab().model.split)return;
        auto& pane=ActiveWindowTab().model.panes[1];
        if (static_cast<size_t>(view.SelectedIndex())>=pane.tabs.size())return;
        if (static_cast<size_t>(view.SelectedIndex())==pane.active)return;
        // Keyboard navigation may select the next TabViewItem before that
        // item's focus state changes. Retain its identity across Refresh.
        const auto index=static_cast<size_t>(view.SelectedIndex());
        const auto selectedTab=view.TabItems().GetAt(
            static_cast<uint32_t>(index)).as<TabViewItem>();
        const auto windowIdentity=ActiveWindowTab().identity;
        if(!mWorkspace.dispatch(fxfile::explorerui::Command::SelectTab,1,
                 static_cast<size_t>(view.SelectedIndex())).accepted)return;
        mSessionCoordinator.invalidatePendingRestore();
        mFileOperations.invalidateRenameOwnerOnNavigation();
        mFileFavorites.invalidateOpen();
        mSearchController.invalidate();
        ResetInterruptedSearchPresentation(
            L"폴더 탭이 바뀌어 검색을 취소했습니다. 새 검색을 시작할 수 있습니다.");
        Refresh(L"오른쪽 탭을 선택했습니다.");
        // Restore the selected tab's keyboard focus even when it was not
        // focused yet at SelectionChanged. Never focus a different workspace,
        // panel tab or replaced TabViewItem after the synchronous refresh.
        if(!mClosing&&
           ActiveWindowTab().identity==windowIdentity&&
           ActiveWindowTab().model.activePane==1&&
           ActiveWindowTab().model.panes[1].active==index&&
           view.SelectedIndex()==static_cast<int32_t>(index)&&
           view.TabItems().Size()>index){
            const auto liveTab=view.TabItems().GetAt(
                static_cast<uint32_t>(index)).as<TabViewItem>();
            if(liveTab==selectedTab)
                (void)liveTab.Focus(FocusState::Keyboard);
        }
    }
    void MainWindow::OpenSelectedFolder(int side)
    {
        if(mClosing||mPopulatingFileLists||side<0||side>1)return;
        const auto identity=ActiveWindowTab().identity;
        if(side==1&&!ActiveWindowTab().model.split)return;
        auto view=side==0?LeftFiles():RightFiles();
        const auto currentRoute=[&]() -> std::uint64_t {
            auto const& state=ActiveWindowTab();
            if(mClosing||mPopulatingFileLists||state.identity!=identity||
               (side==1&&!state.model.split))return 0;
            auto const& pane=state.model.panes[side];
            auto const& shown=state.fileLists[side];
            const auto tab=pane.active;
            if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||
               tab>=pane.pending.size()||pane.pending[tab]||
               shown.visibleTab!=tab||shown.visibleRoute!=pane.routeIds[tab]||
               shown.renderedFolder!=pane.tabs[tab].snapshot().parsingName)return 0;
            try{
                const auto owner=view.Tag();
                if(!owner||winrt::unbox_value<std::uint64_t>(owner)!=identity)return 0;
            }catch(...){return 0;}
            return pane.routeIds[tab];
        };
        const auto route=currentRoute();
        if(!route)return;
        const auto tab=ActiveWindowTab().model.panes[side].active;
        const auto folder=ActiveWindowTab().fileLists[side].renderedFolder;
        const auto picked=view.SelectedItem();
        if(!picked)return;
        std::uint32_t currentIndex=0;
        if(!view.Items().IndexOf(picked,currentIndex))return;
        const auto row=picked.try_as<ListViewItem>();
        if(!row || !row.Tag())return;
        ActivatePane(side);
        // Activation can synchronously update the UI. Never resolve the
        // selected row against another pane, workspace, or replacement row.
        if(mClosing||ActiveWindowTab().identity!=identity||
           ActiveWindowTab().model.activePane!=side||
           view.SelectedItem()!=picked||
           !view.Items().IndexOf(picked,currentIndex))return;
        if(currentRoute()!=route||ActiveWindowTab().model.panes[side].active!=tab||
           ActiveWindowTab().fileLists[side].renderedFolder!=folder)return;
        std::uint64_t logical{};
        try{logical=winrt::unbox_value<std::uint64_t>(row.Tag());}
        catch(...){return;}
        auto& session=Current();
        auto const* indexed=session.indexedItem(
            static_cast<std::size_t>(logical));
        if(!indexed)return;
        // Resolve the selected row by its rendered identity, not only the
        // logical model slot which a refresh may reuse for another file.
        auto const& shown=ActiveWindowTab().fileLists[side];
        const auto rendered=std::find(shown.renderedLogical.begin(),
                                      shown.renderedLogical.end(),logical);
        if(rendered==shown.renderedLogical.end())return;
        const auto position=static_cast<std::size_t>(rendered-shown.renderedLogical.begin());
        if(position>=shown.renderedPaths.size()||
           shown.renderedPaths[position]!=indexed->parsingName)return;
        if(!indexed->isFolder()){
            if(mClosing||mFileOperations.busy()||view.SelectedItems().Size()!=1)return;
            if(!indexed->isFileSystem()||indexed->parsingName.empty()){
                StatusText().Text(L"가상 Shell 파일의 기본 앱 열기는 아직 지원하지 않습니다.");
                return;
            }
            const auto context=FileOperationContext(side);
            auto const& pane=ActiveWindowTab().model.panes[side];
            if(pane.pending[pane.active])return;
            auto weak=get_weak();
            using Open=fxfile::previewops::FileOpenController;
            StatusText().Text(L"기본 앱으로 파일을 여는 중입니다.");
            const auto openedPath=indexed->parsingName;
            const auto historyTicket=mRecentActivity.fileHistoryTicket();
            const auto viewRevision=mRecentActivityViewRevision;
            const auto start=mFileOpen.request(openedPath,DispatcherQueue(),
                [weak,context]{
                    auto ui=weak.get();
                    if(!ui||ui->mClosing||
                       ui->ActiveWindowTab().identity!=context.windowTabIdentity||
                       ui->ActiveWindowTab().model.activePane!=context.side)return false;
                    const auto live=ui->FileOperationContext(context.side);
                    return live.windowTabIdentity==context.windowTabIdentity&&
                           live.tab==context.tab&&live.route==context.route&&
                           live.visibleFolder==context.visibleFolder&&
                           live.visibleShellFolder==context.visibleShellFolder;
                },
                [weak,context,openedPath,historyTicket,viewRevision](Open::Result result){
                    if(auto ui=weak.get()){
                        using Result=Open::Result;
                        if(result==Result::Opened&&
                           ui->mRecentActivity.canRecordOpenedFile(historyTicket)){
                            ui->mRecentActivity.recordFile(openedPath);
                            if(ui->HomeOverviewPanel().Visibility()==Visibility::Visible)
                                ui->RefreshHomeOverview();
                            else if(ui->RecentActivityPanel().Visibility()==Visibility::Visible)
                                ui->RefreshRecentActivityPanel(true);
                        }
                        // Home and Recent Activity can change without a new folder route.
                        if(ui->mRecentActivityViewRevision!=viewRevision)return;
                        auto const& livePane=ui->ActiveWindowTab().model.panes[context.side];
                        if(context.tab>=livePane.pending.size()||livePane.pending[context.tab])return;
                        const wchar_t* message=
                            result==Result::Opened?
                                L"기본 앱으로 파일을 열었습니다.":
                            result==Result::NoAssociation?
                                L"이 파일 유형을 열 기본 앱이 없습니다. Windows에서 연결 프로그램을 선택하세요.":
                            result==Result::AppUnavailable?
                                L"연결된 앱이 현재 사용할 수 없는 상태입니다. 앱 설치 또는 상태를 확인하세요.":
                            result==Result::TimedOut?
                                L"파일 열기 대기 시간이 초과됐습니다. 다시 시도하세요.":
                                L"파일을 열지 못했습니다. 파일 위치와 기본 연결 앱을 확인하세요.";
                        ui->StatusText().Text(message);
                    }
                },Open::Mode::Default,[weak,context]{
                    auto ui=weak.get();
                    return ui&&ui->CanLaunchFileFromList(context);
                });
            if(start==Open::Start::Busy)StatusText().Text(L"이전 파일 열기 요청을 처리 중입니다.");
            else if(start==Open::Start::Invalid)StatusText().Text(L"이 파일 경로를 열 수 없습니다.");
            return;
        }
        const auto& snapshot=session.snapshot();
        std::size_t resident=0;
        if(snapshot.residentIndex(logical,resident)){
            const auto& entries=snapshot.children;
            // The native engine CLONES this original absolute Shell PIDL
            // before updating session state; no dangling shell pointers.
            QueuePidl(side,fxfile::shellnav::Location(entries[resident].id),
                      fxfile::shellnav::NavigationAction::Open);
        }else if(!indexed->parsingName.empty()){
            QueuePath(side,indexed->parsingName);
        }
    }
    void MainWindow::OpenDoubleTappedFile(
        int side,IInspectable const& sender,Input::DoubleTappedRoutedEventArgs const& args)
    {
        if(side<0||side>1||mClosing||mPopulatingFileLists||args.Handled())return;
        const auto view=side==0?LeftFiles():RightFiles();
        if(sender.try_as<ListView>()!=view)return;
        const auto& workspace=ActiveWindowTab();
        if(side==1&&!workspace.model.split)return;
        const auto& pane=workspace.model.panes[side];
        const auto tab=pane.active;
        const auto& shown=workspace.fileLists[side];
        if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||
           tab>=pane.pending.size()||pane.pending[tab]||!pane.routeIds[tab]||
           shown.visibleTab!=tab||shown.visibleRoute!=pane.routeIds[tab]||
           shown.renderedFolder!=pane.tabs[tab].snapshot().parsingName)return;
        try{
            const auto owner=view.Tag();
            if(!owner||winrt::unbox_value<std::uint64_t>(owner)!=workspace.identity)return;
        }catch(...){return;}

        // A double tap in the empty list, on a group heading, or on a
        // discarded row must not open whichever file was already selected.
        auto node=args.OriginalSource().try_as<DependencyObject>();
        ListViewItem row{nullptr};
        for(int depth=0;node&&node!=view&&depth<64;++depth){
            if(auto candidate=node.try_as<ListViewItem>();candidate&&!row)row=candidate;
            if(node.try_as<ListView>())return;
            node=Microsoft::UI::Xaml::Media::VisualTreeHelper::GetParent(node);
        }
        if(node!=view||!row||!row.Tag()||view.SelectedItem()!=row)return;
        std::uint32_t index{};
        if(!view.Items().IndexOf(row,index))return;
        args.Handled(true);
        OpenSelectedFolder(side);
    }
    void MainWindow::OnLeftFileDoubleTapped(
        IInspectable const& sender,Input::DoubleTappedRoutedEventArgs const& args)
    {OpenDoubleTappedFile(0,sender,args);}
    void MainWindow::OnRightFileDoubleTapped(
        IInspectable const& sender,Input::DoubleTappedRoutedEventArgs const& args)
    {OpenDoubleTappedFile(1,sender,args);}
    void MainWindow::OnLeftPaneTapped(
        IInspectable const& sender,Input::TappedRoutedEventArgs const& args)
    {ActivatePaneFromListTap(0,sender,args);}
    void MainWindow::OnRightPaneTapped(
        IInspectable const& sender,Input::TappedRoutedEventArgs const& args)
    {ActivatePaneFromListTap(1,sender,args);}
    void MainWindow::ActivatePaneFromListTap(
        int side,IInspectable const& sender,Input::TappedRoutedEventArgs const& args)
    {
        if(side<0||side>1||mClosing||mPopulatingFileLists||args.Handled())return;
        const auto view=side==0?LeftFiles():RightFiles();
        if(sender.try_as<ListView>()!=view)return;
        const auto& window=ActiveWindowTab();
        if(side==1&&!window.model.split)return;
        const auto& pane=window.model.panes[side];
        const auto& shown=window.fileLists[side];
        const auto tab=pane.active;
        if(tab>=pane.tabs.size()||tab>=pane.pending.size()||
           tab>=pane.routeIds.size()||pane.pending[tab]||!pane.routeIds[tab]||
           shown.visibleRoute!=pane.routeIds[tab]||shown.visibleTab!=tab||
           shown.renderedFolder!=pane.tabs[tab].snapshot().parsingName)return;
        try{
            const auto owner=view.Tag();
            if(!owner||winrt::unbox_value<std::uint64_t>(owner)!=window.identity)return;
        }catch(...){return;}

        // A rejected row Tapped can still bubble to the ListView. The
        // active view may accept blank space and group headers, but not
        // recycled rows, a detached subtree, or an embedded foreign list.
        auto node=args.OriginalSource().try_as<DependencyObject>();
        ListViewItem row{nullptr};
        for(int depth=0;node&&node!=view&&depth<64;++depth){
            if(auto candidate=node.try_as<ListViewItem>();candidate&&!row)row=candidate;
            if(node.try_as<ListView>())return;
            node=Microsoft::UI::Xaml::Media::VisualTreeHelper::GetParent(node);
        }
        if(node!=view)return;
        if(row){
            std::uint32_t index{};
            if(!view.Items().IndexOf(row,index))return;
        }
        if(window.model.activePane!=side)ActivatePane(side);
        if(ActiveWindowTab().model.activePane==side)QueueSelectionPresentationUpdate();
    }
    bool MainWindow::FileListOwnsShortcutInput(
        ListView const& view,Input::KeyRoutedEventArgs const& args)
    {
        if(mClosing||args.Handled()||mFileOperations.pendingConfirmationToken())
            return false;
        const auto root=RootShell().XamlRoot();
        if(!root)return false;
        // The event can bubble after focus changed. Neither a stale list
        // nor an editor within a list should own a file command.
        auto belongs=[&](DependencyObject node){
            using Microsoft::UI::Xaml::Media::VisualTreeHelper;
            for(int depth=0;node&&depth<64;++depth){
                if(node==view)return true;
                // A removed row may still be in the routed event's visual
                // ancestry. It cannot act on a replacement selection.
                if(auto row=node.try_as<ListViewItem>()){
                    std::uint32_t index{};
                    if(!view.Items().IndexOf(row,index))return false;
                }
                if(node.try_as<TextBox>()||node.try_as<RichEditBox>()||
                   node.try_as<PasswordBox>()||node.try_as<ComboBox>()||
                   node.try_as<AutoSuggestBox>()||node.try_as<ContentDialog>()||
                   node.try_as<MenuFlyoutPresenter>())return false;
                node=VisualTreeHelper::GetParent(node);
            }
            return false;
        };
        return belongs(args.OriginalSource().try_as<DependencyObject>())&&
               belongs(Microsoft::UI::Xaml::Input::FocusManager::GetFocusedElement(root)
                           .try_as<DependencyObject>());
    }
    void MainWindow::OnLeftFileKeyDown(
        IInspectable const&,Input::KeyRoutedEventArgs const& a)
    {
        if(!FileListOwnsShortcutInput(LeftFiles(),a))return;
        const bool modified=(::GetKeyState(VK_CONTROL)&0x8000)!=0||
                            (::GetKeyState(VK_SHIFT)&0x8000)!=0||
                            (::GetKeyState(VK_MENU)&0x8000)!=0;
        if (a.Key()==Windows::System::VirtualKey::Enter&&!modified) {
            OpenSelectedFolder(0);a.Handled(true);return;
        }
        HandleFileShortcut(0,a);
    }
    void MainWindow::OnRightFileKeyDown(
        IInspectable const&,Input::KeyRoutedEventArgs const& a)
    {
        if(!FileListOwnsShortcutInput(RightFiles(),a))return;
        const bool modified=(::GetKeyState(VK_CONTROL)&0x8000)!=0||
                            (::GetKeyState(VK_SHIFT)&0x8000)!=0||
                            (::GetKeyState(VK_MENU)&0x8000)!=0;
        if (a.Key()==Windows::System::VirtualKey::Enter&&!modified) {
            OpenSelectedFolder(1);a.Handled(true);return;
        }
        HandleFileShortcut(1,a);
    }
}
