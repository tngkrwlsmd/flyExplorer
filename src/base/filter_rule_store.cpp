#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "filter_rule_store.h"
#include <algorithm>
#include <array>
#include <cwctype>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace fxfile::filterrules {
namespace {

std::wstring directory()
{
    std::array<wchar_t,32768> buffer{};
    const auto count=::GetEnvironmentVariableW(
        L"LOCALAPPDATA",buffer.data(),static_cast<DWORD>(buffer.size()));
    if(!count||count>=buffer.size())return {};
    return std::wstring(buffer.data(),count)+L"\\flyExplorer";
}

bool forbidden(std::wstring const& value)
{
    return value.find_first_of(L"\r\n\t")!=std::wstring::npos ||
           value.find(L'\0')!=std::wstring::npos;
}

std::wstring trim(std::wstring value)
{
    const auto first=std::find_if_not(value.begin(),value.end(),
        [](wchar_t ch){return std::iswspace(ch);});
    const auto last=std::find_if_not(value.rbegin(),value.rend(),
        [](wchar_t ch){return std::iswspace(ch);}).base();
    if(first>=last)return {};
    return std::wstring(first,last);
}

bool sameNoCase(std::wstring const& a,std::wstring const& b)
{
    return ::CompareStringOrdinal(
        a.c_str(),static_cast<int>(a.size()),
        b.c_str(),static_cast<int>(b.size()),TRUE)==CSTR_EQUAL;
}

bool validName(std::wstring const& name)
{
    if(name.empty()||name.size()>Store::kMaxName||forbidden(name))return false;
    return std::any_of(name.begin(),name.end(),
        [](wchar_t ch){return !std::iswspace(ch);});
}

bool splitMasks(
    std::wstring const& expression,std::vector<std::wstring>& result)
{
    result.clear();
    if(expression.empty()||expression.size()>Store::kMaxMasks||
       forbidden(expression))return false;
    std::size_t begin=0;
    while(begin<=expression.size()){
        const auto end=expression.find(L';',begin);
        auto token=trim(expression.substr(
            begin,end==std::wstring::npos?std::wstring::npos:end-begin));
        if(token.empty()||
           token.find_first_of(L"\\/:\"<>|")!=std::wstring::npos)
            return false;
        result.push_back(std::move(token));
        if(result.size()>20)return false;
        if(end==std::wstring::npos)break;
        begin=end+1;
    }
    return !result.empty();
}

bool sameFilterCharacter(wchar_t a,wchar_t b) noexcept
{
    if(a==b)return true;
    // Keep the common ASCII path cheap, but use the same Windows ordinal
    // casing as the file list for non-ASCII names, regardless of C locale.
    if(a<=0x7f&&b<=0x7f){
        const auto fold=[](wchar_t ch){
            return ch>=L'A'&&ch<=L'Z'?ch+(L'a'-L'A'):ch;
        };
        return fold(a)==fold(b);
    }
    return ::CompareStringOrdinal(&a,1,&b,1,TRUE)==CSTR_EQUAL;
}

bool wildcardMatch(std::wstring const& value,std::wstring const& pattern)
{
    std::size_t v=0,p=0,star=std::wstring::npos,retry=0;
    while(v<value.size()){
        if(p<pattern.size()&&
           (pattern[p]==L'?'||
            sameFilterCharacter(pattern[p],value[v]))){
            ++p;++v;continue;
        }
        if(p<pattern.size()&&pattern[p]==L'*'){
            star=p++;retry=v;continue;
        }
        if(star!=std::wstring::npos){
            p=star+1;v=++retry;continue;
        }
        return false;
    }
    while(p<pattern.size()&&pattern[p]==L'*')++p;
    return p==pattern.size();
}

bool utf8ToWide(std::string const& input,std::wstring& output)
{
    output.clear();
    if(input.empty())return true;
    const int needed=::MultiByteToWideChar(
        CP_UTF8,MB_ERR_INVALID_CHARS,input.data(),
        static_cast<int>(input.size()),nullptr,0);
    if(needed<=0)return false;
    output.resize(static_cast<std::size_t>(needed));
    return ::MultiByteToWideChar(
        CP_UTF8,MB_ERR_INVALID_CHARS,input.data(),
        static_cast<int>(input.size()),output.data(),needed)==needed;
}

bool wideToUtf8(std::wstring const& input,std::string& output)
{
    output.clear();
    if(input.empty())return true;
    const int needed=::WideCharToMultiByte(
        CP_UTF8,WC_ERR_INVALID_CHARS,input.data(),
        static_cast<int>(input.size()),nullptr,0,nullptr,nullptr);
    if(needed<=0)return false;
    output.resize(static_cast<std::size_t>(needed));
    return ::WideCharToMultiByte(
        CP_UTF8,WC_ERR_INVALID_CHARS,input.data(),
        static_cast<int>(input.size()),output.data(),needed,
        nullptr,nullptr)==needed;
}

bool readBytes(std::wstring const& path,std::vector<unsigned char>& bytes)
{
    HANDLE h=::CreateFileW(path.c_str(),GENERIC_READ,
        FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
        nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(h==INVALID_HANDLE_VALUE)return false;
    LARGE_INTEGER size{};
    const bool sized=::GetFileSizeEx(h,&size)!=FALSE&&
        size.QuadPart>=0&&size.QuadPart<=256*1024;
    if(!sized){::CloseHandle(h);return false;}
    bytes.assign(static_cast<std::size_t>(size.QuadPart),0);
    DWORD used=0;
    const bool good=bytes.empty()||
        (::ReadFile(h,bytes.data(),static_cast<DWORD>(bytes.size()),
                    &used,nullptr)!=FALSE&&used==bytes.size());
    // A complete read of the old prefix cannot represent a file that grew.
    LARGE_INTEGER finalSize{};
    const bool stable=good&&::GetFileSizeEx(h,&finalSize)!=FALSE&&
        finalSize.QuadPart==size.QuadPart;
    ::CloseHandle(h);
    return stable;
}

bool profileMatches(std::wstring const& path,
                    std::vector<Rule> const* expected,bool& conflict)
{
    const DWORD attrs=::GetFileAttributesW(path.c_str());
    if(attrs==INVALID_FILE_ATTRIBUTES){
        const auto error=::GetLastError();
        if(error!=ERROR_FILE_NOT_FOUND&&error!=ERROR_PATH_NOT_FOUND)return false;
        conflict=expected!=nullptr;
        return !conflict;
    }
    if(attrs&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))return false;
    Store current;
    if(!current.loadFrom(path))return false;
    conflict=!expected||current.items()!=*expected;
    return !conflict;
}

bool writeAtomic(std::wstring const& path,std::string const& body,
                 bool* conflict,std::vector<Rule> const* expected)
{
    const auto slash=path.find_last_of(L"\\/");
    if(slash==std::wstring::npos)return false;
    const auto temp=path+L".tmp."+std::to_wstring(::GetCurrentProcessId())+
                    L"."+std::to_wstring(::GetTickCount64());
    HANDLE h=::CreateFileW(temp.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,
                           FILE_ATTRIBUTE_NORMAL,nullptr);
    if(h==INVALID_HANDLE_VALUE)return false;
    DWORD used=0;
    bool good=body.empty()||
        (::WriteFile(h,body.data(),static_cast<DWORD>(body.size()),
                     &used,nullptr)!=FALSE&&used==body.size());
    if(good)good=::FlushFileBuffers(h)!=FALSE;
    if(!::CloseHandle(h))good=false;
    // A writer outside the profile lock can change the file during the flush.
    if(good&&conflict&&expected)good=profileMatches(path,expected,*conflict);
    if(good){
        const bool firstPublication=conflict&&!expected;
        const DWORD flags=MOVEFILE_WRITE_THROUGH|
            (firstPublication?0:MOVEFILE_REPLACE_EXISTING);
        good=::MoveFileExW(temp.c_str(),path.c_str(),flags)!=FALSE;
        if(!good&&firstPublication){
            const auto error=::GetLastError();
            *conflict=error==ERROR_FILE_EXISTS||error==ERROR_ALREADY_EXISTS;
        }
    }
    if(!good)::DeleteFileW(temp.c_str());
    return good;
}

} // namespace

std::wstring Store::privatePath()
{
    const auto dir=directory();
    return dir.empty()?L"":dir+L"\\filter-rules-v1.txt";
}

std::wstring Store::normalizeExpression(std::wstring const& expression) noexcept
{
    try{
        std::vector<std::wstring> tokens;
        if(!splitMasks(expression,tokens))return {};
        std::wstring value;
        for(auto const& token:tokens){
            if(!value.empty())value+=L';';
            value+=token;
        }
        return value;
    }catch(...){return {};}
}

bool Store::matches(
    std::wstring const& filename,std::wstring const& expression) noexcept
{
    try{
        if(expression.empty())return true;
        const bool masks=expression.find_first_of(L"*?;")!=std::wstring::npos;
        if(!masks){
            return std::search(filename.begin(),filename.end(),
                expression.begin(),expression.end(),
                [](wchar_t a,wchar_t b){
                    return sameFilterCharacter(a,b);
                })!=filename.end();
        }
        std::vector<std::wstring> tokens;
        if(!splitMasks(expression,tokens))return false;
        return std::any_of(tokens.begin(),tokens.end(),
            [&](std::wstring const& token){
                return wildcardMatch(filename,token);
            });
    }catch(...){return false;}
}

MutationResult Store::add(
    std::wstring name,std::wstring masks,int color,int icon) noexcept
{
    try{
        masks=normalizeExpression(masks);
        if(!validName(name)||masks.empty()||
           color<0||color>kMaxColor||icon<0||icon>kMaxIcon)
            return MutationResult::Invalid;
        if(mItems.size()>=kMaxItems)return MutationResult::Full;
        if(std::any_of(mItems.begin(),mItems.end(),
            [&](Rule const& item){return sameNoCase(item.name,name);}))
            return MutationResult::Duplicate;
        mItems.push_back({std::move(name),std::move(masks),color,icon});
        return MutationResult::Applied;
    }catch(...){return MutationResult::Invalid;}
}

MutationResult Store::update(
    std::size_t index,std::wstring name,std::wstring masks,
    int color,int icon) noexcept
{
    try{
        if(index>=mItems.size())return MutationResult::NotFound;
        masks=normalizeExpression(masks);
        if(!validName(name)||masks.empty()||
           color<0||color>kMaxColor||icon<0||icon>kMaxIcon)
            return MutationResult::Invalid;
        for(std::size_t i=0;i<mItems.size();++i)
            if(i!=index&&sameNoCase(mItems[i].name,name))
                return MutationResult::Duplicate;
        mItems[index]={std::move(name),std::move(masks),color,icon};
        return MutationResult::Applied;
    }catch(...){return MutationResult::Invalid;}
}

bool Store::erase(std::size_t index) noexcept
{
    try{
        if(index>=mItems.size())return false;
        mItems.erase(mItems.begin()+static_cast<std::ptrdiff_t>(index));
        return true;
    }catch(...){return false;}
}

bool Store::loadFrom(std::wstring const& path) noexcept
{
    try{
        std::vector<unsigned char> bytes;
        if(!readBytes(path,bytes))return false;
        std::wstring text;
        const std::string utf8(
            reinterpret_cast<char const*>(bytes.data()),bytes.size());
        // Both schemas are written as terminated records. A truncated last
        // value can still look valid, so reject it before accepting this file.
        if(!utf8ToWide(utf8,text)||text.empty()||text.back()!=L'\n')return false;
        std::wistringstream lines(text);
        std::wstring line;
        if(!std::getline(lines,line))return false;
        if(!line.empty()&&line.back()==L'\r')line.pop_back();
        const bool styled=line==L"schema=2";
        if(!styled&&line!=L"schema=1")return false;
        Store candidate;
        while(std::getline(lines,line)){
            if(!line.empty()&&line.back()==L'\r')line.pop_back();
            if(line.empty())continue;
            const auto first=line.find(L'\t');
            if(first==std::wstring::npos)return false;
            const auto second=line.find(L'\t',first+1);
            int color=0,icon=0;
            std::wstring mask;
            if(styled){
                if(second==std::wstring::npos)return false;
                const auto third=line.find(L'\t',second+1);
                if(third==std::wstring::npos||
                   line.find(L'\t',third+1)!=std::wstring::npos)
                    return false;
                const auto colorText=line.substr(second+1,third-second-1);
                const auto iconText=line.substr(third+1);
                if(colorText.size()!=1||iconText.size()!=1||
                   colorText[0]<L'0'||colorText[0]>L'4'||
                   iconText[0]<L'0'||iconText[0]>L'4')
                    return false;
                color=static_cast<int>(colorText[0]-L'0');
                icon=static_cast<int>(iconText[0]-L'0');
                mask=line.substr(first+1,second-first-1);
            }else{
                if(second!=std::wstring::npos)return false;
                mask=line.substr(first+1);
            }
            if(candidate.add(line.substr(0,first),std::move(mask),
                             color,icon)!=MutationResult::Applied)
                return false;
        }
        mItems=std::move(candidate.mItems);
        return true;
    }catch(...){return false;}
}

bool Store::saveTo(std::wstring const& path) const noexcept
{
    return writeTo(path,nullptr,nullptr);
}

bool Store::writeTo(std::wstring const& path,bool* conflict,
                    std::vector<Rule> const* expected) const noexcept
{
    try{
        Store checked;
        for(auto const& item:mItems)
            if(checked.add(item.name,item.masks,item.color,item.icon)!=
               MutationResult::Applied)
                return false;
        const bool styled=std::any_of(mItems.begin(),mItems.end(),
            [](Rule const& rule){return rule.color||rule.icon;});
        std::wstring text=styled?L"schema=2\r\n":L"schema=1\r\n";
        for(auto const& item:mItems){
            text+=item.name+L"\t"+item.masks;
            if(styled)
                text+=L"\t"+std::to_wstring(item.color)+
                      L"\t"+std::to_wstring(item.icon);
            text+=L"\r\n";
        }
        std::string utf8;
        return wideToUtf8(text,utf8)&&writeAtomic(path,utf8,conflict,expected);
    }catch(...){return false;}
}

bool Store::load() noexcept
{
    mPersistedItems.reset();
    mSaveConflicted = false;
    mProfileExists = false;
    try {
        const auto path = privatePath();
        if (path.empty()) return false;
        const DWORD attrs = ::GetFileAttributesW(path.c_str());
        if (attrs == INVALID_FILE_ATTRIBUTES) {
            const auto error = ::GetLastError();
            if (error != ERROR_FILE_NOT_FOUND && error != ERROR_PATH_NOT_FOUND)
                return false;
            mItems.clear();
        } else {
            if (attrs & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT))
                return false;
            if (!loadFrom(path)) return false;
            mProfileExists = true;
        }
        mPersistedItems = mItems;
        return true;
    } catch (...) {
        return false;
    }
}

bool Store::save() noexcept
{
    mSaveConflicted = false;
    if (!mPersistedItems) return false;
    try {
        const auto dir = directory();
        if (dir.empty()) return false;
        if (!::CreateDirectoryW(dir.c_str(), nullptr) &&
            ::GetLastError() != ERROR_ALREADY_EXISTS)
            return false;
        const DWORD attrs = ::GetFileAttributesW(dir.c_str());
        if (attrs == INVALID_FILE_ATTRIBUTES ||
            !(attrs & FILE_ATTRIBUTE_DIRECTORY) ||
            (attrs & FILE_ATTRIBUTE_REPARSE_POINT))
            return false;
        const auto path = privatePath();
        if (path.empty()) return false;
        // Serialize the on-disk recheck and atomic replacement across windows.
        // An exclusive open fails immediately rather than blocking the UI.
        const auto lockPath = path + L".lock";
        struct SaveLock {
            HANDLE handle;
            ~SaveLock() { if (handle != INVALID_HANDLE_VALUE) ::CloseHandle(handle); }
        } lock{::CreateFileW(lockPath.c_str(), GENERIC_READ | GENERIC_WRITE,
            0, nullptr, OPEN_ALWAYS, FILE_FLAG_OPEN_REPARSE_POINT, nullptr)};
        if (lock.handle == INVALID_HANDLE_VALUE) return false;
        BY_HANDLE_FILE_INFORMATION info{};
        if (!::GetFileInformationByHandle(lock.handle, &info) ||
            (info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)))
            return false;
        auto const* expected = mProfileExists ? &*mPersistedItems : nullptr;
        if (!profileMatches(path, expected, mSaveConflicted)) return false;
        // Prepare the next baseline before replacing the file.
        auto nextBaseline = mItems;
        if (!writeTo(path, &mSaveConflicted, expected)) return false;
        mPersistedItems->swap(nextBaseline);
        mProfileExists = true;
        return true;
    } catch (...) {
        return false;
    }
}

} // namespace fxfile::filterrules
