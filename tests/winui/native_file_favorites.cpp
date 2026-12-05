#include "file_favorites.h"
#include <algorithm>
#include <iostream>
#include <sstream>
#include <map>
#include <cwctype>
#include <codecvt>
#include <locale>
#include <iterator>
#include <functional>

using DWORD=unsigned long;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1,kLock=1,kTemporary=2,kRead=3;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4;
constexpr DWORD FILE_FLAG_OPEN_REPARSE_POINT=8,FILE_ATTRIBUTE_DIRECTORY=16;
constexpr DWORD TRUNCATE_EXISTING=32,FILE_ATTRIBUTE_NORMAL=128;
constexpr DWORD FILE_ATTRIBUTE_REPARSE_POINT=1024,INVALID_FILE_ATTRIBUTES=~0UL;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_FILE_EXISTS=80,ERROR_ALREADY_EXISTS=183;
constexpr DWORD TRUE=1,FALSE=0,MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8,MAX_PATH=260;
constexpr DWORD OPEN_EXISTING=64,FILE_SHARE_READ=1,FILE_SHARE_WRITE=2,FILE_SHARE_DELETE=4,CSTR_EQUAL=2;
struct LARGE_INTEGER {long long QuadPart=0;};
struct BY_HANDLE_FILE_INFORMATION {DWORD dwFileAttributes=0;};
constexpr auto folderPath=L"dir\\bookmarks-v1.txt";
constexpr auto filePath=L"dir\\file-favorites-v1.txt";
constexpr auto tempPath=L"dir\\owned-temp";
constexpr auto folderBytes="schema=1\r\nFolder\tC:\\Folder\r\n";
std::map<std::wstring,std::string> profiles;
std::optional<std::string> temporary;
std::wstring reading,locked;
bool failWrite=false,failRead=false,failFlush=false,failReplace=false,externalDuringFlush=false;
DWORD lastError=0;
int profileWrites=0,profileReads=0,unexpected=0;
HANDLE CreateFileW(const wchar_t* path,DWORD access,DWORD share,void*,DWORD disposition,DWORD flags,void*) {
    const std::wstring p=path;
    if(p==std::wstring(folderPath)+L".lock"||p==std::wstring(filePath)+L".lock") {
        if(!locked.empty()||share||disposition!=OPEN_ALWAYS||flags!=FILE_FLAG_OPEN_REPARSE_POINT)
            return INVALID_HANDLE_VALUE;
        locked=p;return kLock;
    }
    if(p==tempPath&&temporary&&access==GENERIC_WRITE&&disposition==TRUNCATE_EXISTING)return kTemporary;
    if((p==folderPath||p==filePath)&&access==GENERIC_READ&&disposition==OPEN_EXISTING) {
        if(failRead||!profiles.count(p))return INVALID_HANDLE_VALUE;
        reading=p;++profileReads;return kRead;
    }
    ++unexpected;return INVALID_HANDLE_VALUE;
}
bool CloseHandle(HANDLE h) {
    if(h==kLock){locked.clear();return true;}
    if(h==kRead){reading.clear();return true;}
    return h==kTemporary;
}
bool GetFileInformationByHandle(HANDLE h,BY_HANDLE_FILE_INFORMATION* i) {
    i->dwFileAttributes=0;return h==kLock;
}
bool GetFileSizeEx(HANDLE h,LARGE_INTEGER* len) {
    if(h!=kRead||reading.empty()||!profiles.count(reading))return false;
    len->QuadPart=static_cast<long long>(profiles[reading].size());return true;
}
bool ReadFile(HANDLE h,unsigned char* b,DWORD count,DWORD* used,void*) {
    if(h!=kRead||reading.empty()||!profiles.count(reading))return false;
    auto const& data=profiles[reading];
    if(data.size()!=count)return false;
    std::copy(data.begin(),data.end(),b);*used=count;return true;
}
bool CreateDirectoryW(const wchar_t* path,void*) {return std::wstring(path)==L"dir";}
DWORD GetLastError(){return lastError;}
DWORD GetFileAttributesW(const wchar_t* path) {
    const std::wstring p=path;
    if(p==L"dir")return FILE_ATTRIBUTE_DIRECTORY;
    if(p!=folderPath&&p!=filePath){++unexpected;return INVALID_FILE_ATTRIBUTES;}
    if(profiles.count(p))return FILE_ATTRIBUTE_NORMAL;
    lastError=ERROR_FILE_NOT_FOUND;return INVALID_FILE_ATTRIBUTES;
}
bool GetTempFileNameW(const wchar_t* parent,const wchar_t*,DWORD,wchar_t* output) {
    if(temporary||std::wstring(parent)!=L"dir")return false;
    std::wstring p=tempPath;std::copy(p.begin(),p.end(),output);output[p.size()]=0;
    temporary.emplace();return true;
}
bool WriteFile(HANDLE h,const char* data,DWORD n,DWORD* written,void*) {
    if(h!=kTemporary||!temporary||failWrite)return false;
    temporary->assign(data,n);*written=n;return true;
}
bool FlushFileBuffers(HANDLE h) {
    if(h!=kTemporary||!temporary||failFlush)return false;
    if(externalDuringFlush){
        profiles[filePath]="schema=file-favorites-1\r\nOther.txt\tC:\\Other.txt\r\n";
        externalDuringFlush=false;
    }
    return true;
}
bool MoveFileExW(const wchar_t* source,const wchar_t* target,DWORD flags) {
    const std::wstring p=target;
    if(std::wstring(source)!=tempPath||!temporary||(p!=filePath&&p!=folderPath)||
       !(flags&MOVEFILE_WRITE_THROUGH)||failReplace)return false;
    if(profiles.count(p)&&!(flags&MOVEFILE_REPLACE_EXISTING)){lastError=ERROR_ALREADY_EXISTS;return false;}
    profiles[p]=*temporary;temporary.reset();++profileWrites;return true;
}
bool DeleteFileW(const wchar_t* path) {
    if(std::wstring(path)!=tempPath){++unexpected;return false;}
    temporary.reset();return true; // simulated only, no real filesystem
}
int CompareStringOrdinal(const wchar_t* a,int an,const wchar_t* b,int bn,bool) {
    if(an!=bn)return 0;
    for(int i=0;i<an;++i)if(std::towlower(a[i])!=std::towlower(b[i]))return 0;
    return CSTR_EQUAL;
}

namespace fxfile::bookmarks {
constexpr std::size_t kBookmarkFileMaxBytes=256*1024;
std::wstring directory(){return L"dir";}
std::wstring Store::privatePath(){return folderPath;}
bool utf8ToWide(std::string const& in,std::wstring& out) {
    try{out=std::wstring_convert<std::codecvt_utf8<wchar_t>>{}.from_bytes(in);return true;}
    catch(...){return false;}
}
bool wideToUtf8(std::wstring const& in,std::string& out) {
    try{out=std::wstring_convert<std::codecvt_utf8<wchar_t>>{}.to_bytes(in);return true;}
    catch(...){return false;}
}
#include "favorite-store.inc"
}

using namespace fxfile::filefavorites;
using fxfile::bookmarks::Store;
using fxfile::bookmarks::Profile;
using fxfile::bookmarks::MutationResult;
// Exercise the exact production open handler with a memory-only async broker.
namespace fxfile::previewops {
struct FileOpenController {
    enum class Result { Opened, NoAssociation, AppUnavailable, Failed, TimedOut };
    enum class Start { Started, Busy, Invalid, Completed };
    enum class Mode { Default, ChooseApp };
    std::function<bool()> current,before;
    std::function<void(Result)> complete;
    int requests=0,launches=0;
    Start next=Start::Started;
    Start request(std::wstring,int,std::function<bool()> c,
        std::function<void(Result)> done,Mode,std::function<bool()> guard) {
        ++requests;
        if(next==Start::Started){current=std::move(c);complete=std::move(done);before=std::move(guard);}
        return next;
    }
    bool tryLaunch(bool exists) {
        if(!exists||!current||!current()||!before||!before())return false;
        ++launches;return true;
    }
};
}
struct IInspectable {};
struct RoutedEventArgs {};
struct MainWindow {
    struct Window {struct Model {int activePane=0;} model; } window;
    struct Context {int side=0;std::uint64_t route=1;};
    struct Operations {bool busy() const{return false;}} mFileOperations;
    Controller mFileFavorites;
    fxfile::previewops::FileOpenController mFileOpen;
    bool mClosing=false,visible=true;
    std::uint64_t route=1;
    std::wstring selected,notice=L"initial";
    struct Status {std::wstring& value;void Text(wchar_t const* text){value=text;}};
    struct Weak {MainWindow* ptr;MainWindow* get(){return ptr;} MainWindow* get() const{return ptr;}};
    Weak get_weak(){return {this};}
    int DispatcherQueue(){return 0;}
    Window const& ActiveWindowTab() const{return window;}
    Context FileOperationContext(int side) const{return {side,route};}
    bool CanLaunchFileFromList(Context const& context) const{
        return !mClosing&&context.route==route&&context.side==window.model.activePane;
    }
    bool EnsureFileFavoritesReady(){return !mClosing&&visible&&mFileFavorites.ready();}
    std::wstring SelectedFileFavoritePath(){
        return visible&&mFileFavorites.contains(selected)?selected:std::wstring{};
    }
    Status StatusText(){return {notice};}
    void OnOpenFileFavorite(IInspectable const&,RoutedEventArgs const&);
};
#include "favorite-open.inc"

int main() {
    int total=0,failed=0;
    auto check=[&](char const* label,bool ok){
        ++total; failed+=!ok;std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';
    };
    profiles[folderPath]=folderBytes;
    Controller model;
    check("opt-in construction performs no profile read or write",profileReads==0&&profileWrites==0);
    check("add before explicit load blocked",model.add(L"C:\\A.txt")==Result::ReadFailed);
    check("file list starts independently empty",model.reload()&&model.items().empty()&&profiles[folderPath]==folderBytes);
    check("normalized file addition saved",model.add(L"c:/owned/A.txt")==Result::Applied&&
          model.items()[0].path==L"c:\\owned\\A.txt"&&model.items()[0].name==L"A.txt");
    check("distinct schema, folder unchanged",profiles[filePath].starts_with("schema=file-favorites-1\r\n")&&
          profiles[folderPath]==folderBytes);
    const auto path=model.items()[0].path;
    check("mixed case/slash duplicate blocked",model.add(L"C:\\OWNED\\a.TXT")==Result::Duplicate&&model.items().size()==1);
    check("relative rejected",model.add(L"owned/A.txt")==Result::Invalid);
    check("directory suffix rejected",model.add(L"C:/owned/")==Result::Invalid);
    check("drive root rejected",model.add(L"C:/")==Result::Invalid);
    check("dot traversal rejected",model.add(L"C:/owned/../A.txt")==Result::Invalid);
    check("device namespace rejected",model.add(L"\\\\?\\C:\\A.txt")==Result::Invalid);
    check("device leaf rejected",model.add(L"C:/CON.txt")==Result::Invalid);
    check("space-padded device leaf rejected",model.add(L"C:/CON .txt")==Result::Invalid);
    check("space-padded device parent rejected",model.add(L"C:/NUL .fixture/item.txt")==Result::Invalid);
    std::wstring malformed=L"C:/owned/";
    malformed+=static_cast<wchar_t>(0xd800);
    check("invalid Unicode path rejected",model.add(malformed+L".txt")==Result::Invalid);
    check("alternate data stream rejected",model.add(L"C:/A.txt:stream")==Result::Invalid);
    check("UNC excluded from first unit",model.add(L"\\\\host\\share\\A.txt")==Result::Invalid);
    check("invalid duplicate separator rejected",model.add(L"C:/owned//A.txt")==Result::Invalid);
    check("unicode name saved",model.add(L"C:/owned/합성.txt")==Result::Applied);
    Controller reopened;
    check("restart loads file favorites",reopened.reload()&&reopened.items()==model.items());
    Store folder;
    check("legacy schema 1 still loads",folder.load()&&folder.items().size()==1&&folder.items()[0].path==L"C:\\Folder");
    check("wrong schema cannot replace loaded folder store",!folder.loadFrom(filePath)&&folder.items().size()==1);
    Store files(Profile::Files);
    check("folder schema rejected by file store",!files.loadFrom(folderPath));
    check("folder save retains its own schema",folder.save()&&profiles[folderPath]==folderBytes);

    auto preserved=model.items();auto bytes=profiles[filePath];
    failWrite=true;
    check("add save failure rolls back",model.add(L"C:/B.txt")==Result::SaveFailed&&model.items()==preserved&&profiles[filePath]==bytes);
    failWrite=false;failFlush=true;
    check("remove flush failure rolls back",model.remove(path)==Result::SaveFailed&&model.items()==preserved&&profiles[filePath]==bytes);
    failFlush=false;failReplace=true;
    check("replacement failure rolls back",model.remove(path)==Result::SaveFailed&&model.items()==preserved&&profiles[filePath]==bytes);
    failReplace=false;
    check("normal save retry succeeds",model.add(L"C:/B.txt")==Result::Applied);
    check("stale window cannot overwrite new file favorites",reopened.remove(path)==Result::Conflict&&!reopened.ready()&&reopened.items()==preserved);
    check("conflict reload restores latest list",reopened.reload()&&reopened.items()==model.items());
    externalDuringFlush=true;preserved=model.items();
    check("external edit during flush preserved",model.remove(path)==Result::Conflict&&model.items()==preserved&&
          profiles[filePath].find("Other.txt")!=std::string::npos);
    check("normal recovery reload",model.reload()&&model.items().size()==1&&model.items()[0].path==L"C:\\Other.txt");
    auto currentPath=model.items()[0].path;
    bytes=profiles[filePath];preserved=model.items();
    failRead=true;
    check("read failure preserves displayed last known records",!model.reload()&&model.items()==preserved&&!model.ready());
    check("read failure blocks opening and saving",!model.beginOpen(currentPath)&&model.remove(currentPath)==Result::ReadFailed&&profiles[filePath]==bytes);
    failRead=false;
    check("normal reread enables explicit retry",model.reload()&&model.ready());
    auto t=model.beginOpen(currentPath);
    check("open ticket exact selected path",t&&model.current(t)&&*t==currentPath&&!model.beginOpen(currentPath));
    check("missing response only consumes ticket, no removal",model.finish(t)&&!model.current(t)&&model.items()==preserved&&profiles[filePath]==bytes);
    t=model.beginOpen(currentPath);model.invalidateOpen();auto newer=model.beginOpen(currentPath);
    check("tab round-trip rejects earlier ticket",t&&newer&&!model.current(t)&&!model.finish(t)&&model.current(newer));
    check("other window cannot consume ticket",!reopened.current(newer)&&!reopened.finish(newer));
    model.invalidateOpen();t=model.beginOpen(currentPath);
    check("reload invalidates old response",model.reload()&&!model.current(t)&&!model.finish(t));
    t=model.beginOpen(currentPath);
    check("explicit remove does not touch file and invalidates ticket",model.remove(currentPath)==Result::Applied&&model.items().empty()&&!model.current(t));
    check("removed item cannot open",!model.beginOpen(currentPath));
    check("new item after removal",model.add(L"C:/new.txt")==Result::Applied);
    t=model.beginOpen(L"C:\\new.txt");model.close();
    check("window close rejects late result and new read/write",t&&!model.finish(t)&&!model.reload()&&
          model.add(L"C:/after.txt")==Result::ReadFailed);
    // A fresh window uses the actual UI handler, never Windows' broker.
    MainWindow ui;
    ui.mFileFavorites.reload();
    if(!ui.mFileFavorites.items().empty())ui.selected=ui.mFileFavorites.items().front().path;
    using Open=fxfile::previewops::FileOpenController;
    ui.OnOpenFileFavorite({},{});
    auto missingCompletion=ui.mFileOpen.complete;
    auto diskBefore=profiles[filePath];
    check("actual open handler does not launch missing file",
          ui.mFileOpen.requests==1&&!ui.mFileOpen.tryLaunch(false)&&ui.mFileOpen.launches==0);
    if(missingCompletion)missingCompletion(Open::Result::Failed);
    check("actual missing response explains and retains item",
          ui.notice.find(L"파일이 없거나")!=std::wstring::npos&&
          ui.mFileFavorites.contains(ui.selected)&&profiles[filePath]==diskBefore);
    ui.OnOpenFileFavorite({},{});
    auto late=ui.mFileOpen.complete;
    ui.mFileFavorites.invalidateOpen(); // accepted tab transition
    ui.route=2;ui.route=1; // round trip to same visible context
    ui.notice=L"new context";
    check("actual old prelaunch guard after tab roundtrip",!ui.mFileOpen.tryLaunch(true));
    if(late)late(Open::Result::Failed);
    check("actual late result cannot replace new context notice",ui.notice==L"new context");
    ui.OnOpenFileFavorite({},{});
    check("actual valid retry can launch once",ui.mFileOpen.tryLaunch(true)&&ui.mFileOpen.launches==1);
    if(ui.mFileOpen.complete)ui.mFileOpen.complete(Open::Result::Opened);
    check("actual normal completion confirms launch",ui.notice==L"즐겨찾기 파일을 열었습니다.");
    ui.OnOpenFileFavorite({},{});
    late=ui.mFileOpen.complete;
    ui.mFileFavorites.close();ui.mClosing=true;ui.notice=L"closed";
    check("actual window-close prelaunch guard rejects",!ui.mFileOpen.tryLaunch(true));
    if(late)late(Open::Result::Opened);
    check("actual close ignores late completion",ui.notice==L"closed");
    auto previousProfile=profiles[filePath];
    profiles.erase(filePath); // memory-only initial profile fixture
    Controller first,second;
    check("two windows read absent file-favorite profile",first.reload()&&second.reload());
    check("first explicit file favorite creates independent profile",first.add(L"C:/first.txt")==Result::Applied);
    auto firstBytes=profiles[filePath];
    check("second first-save collision preserves winner",
          second.add(L"C:/second.txt")==Result::Conflict&&second.items().empty()&&profiles[filePath]==firstBytes);
    check("first-save collision retry loads winner",second.reload()&&second.items()==first.items());
    profiles[filePath]="schema=file-favorites-1\r\nBroken\tC:\\broken.txt";
    auto lastKnown=first.items();
    check("truncated profile blocks mutation, retains known items",
          !first.reload()&&!first.ready()&&first.items()==lastKnown&&first.add(L"C:/x.txt")==Result::ReadFailed);
    profiles[filePath]="schema=file-favorites-1\r\n";
    Controller budget;budget.reload();
    std::wstring prefix=L"C:\\";
    for(int i=0;i<150;++i)prefix+=std::wstring(200,L'a')+L"\\";
    bool eight=true;
    for(int i=0;i<8;++i)eight&=budget.add(prefix+std::to_wstring(i)+L".txt")==Result::Applied;
    auto eightBytes=profiles[filePath];
    check("256KiB aggregate profile limit preserves previous list",
          eight&&budget.add(prefix+L"ninth.txt")==Result::SaveFailed&&
          budget.items().size()==8&&profiles[filePath]==eightBytes);
    profiles[filePath]=previousProfile;
    Store limit(Profile::Files);
    bool all=true;
    for(int i=0;i<100;++i)all&=limit.add(L"x",L"C:\\f"+std::to_wstring(i)+L".txt")==MutationResult::Applied;
    check("100 item exact bound",all&&limit.items().size()==100&&
          limit.add(L"x",L"C:\\extra.txt")==MutationResult::Full);
    check("no unexpected original-file API calls",unexpected==0&&locked.empty()&&!temporary&&profiles[folderPath]==folderBytes);
    std::cout<<"RESULT "<<total-failed<<"/"<<total<<" passed\n";
    return failed?1:0;
}
