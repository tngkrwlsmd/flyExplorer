// Run the actual traversal with scripted Win32 directory responses, no real files.
#include "m19_search.h"
#include <cwchar>
#include <iostream>
#include <regex>
#include <string_view>
#include <utility>
using namespace std::string_view_literals;
using HANDLE=int;
using DWORD=unsigned long;
constexpr HANDLE INVALID_HANDLE_VALUE=-1;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_ACCESS_DENIED=5;
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=0x10,FILE_ATTRIBUTE_REPARSE_POINT=0x400;
constexpr int FindExInfoBasic=1,FindExSearchNameMatch=0;
struct WIN32_FIND_DATAW{wchar_t cFileName[64]{};DWORD dwFileAttributes{},nFileSizeLow{},nFileSizeHigh{};};
struct ULARGE_INTEGER{DWORD LowPart{},HighPart{};std::uint64_t QuadPart{};};
enum class Scenario{Empty,MissingFirst,Denied,Removed,RemovedNoMatch,Match,ChildDenied,Cancel};
static Scenario scenario;
static DWORD lastError;
static int closes,finds;
static std::shared_ptr<std::atomic_bool> stop;

HANDLE FindFirstFileExW(wchar_t const* path,int,WIN32_FIND_DATAW* fd,int,void*,DWORD){
 ++finds;
 lastError=0;
 if(path==L"C:\\scope\\child\\*"sv||scenario==Scenario::Denied){
  lastError=ERROR_ACCESS_DENIED;return INVALID_HANDLE_VALUE;
 }
 if(scenario==Scenario::Removed){lastError=ERROR_PATH_NOT_FOUND;return INVALID_HANDLE_VALUE;}
 if(scenario==Scenario::Cancel){stop->store(true);lastError=ERROR_ACCESS_DENIED;return INVALID_HANDLE_VALUE;}
 if(scenario==Scenario::Empty||scenario==Scenario::RemovedNoMatch){
  lastError=ERROR_FILE_NOT_FOUND;return INVALID_HANDLE_VALUE;
 }
 if(scenario==Scenario::ChildDenied){
  std::wcscpy(fd->cFileName,L"child");fd->dwFileAttributes=FILE_ATTRIBUTE_DIRECTORY;
 }else std::wcscpy(fd->cFileName,L"match.txt");
 return 1;
}
DWORD GetLastError(){return lastError;}
bool FindNextFileW(HANDLE,WIN32_FIND_DATAW*){return false;}
void FindClose(HANDLE){++closes;}
namespace fxfile::boundedregex {
enum class CompileResult{Valid};
struct Pattern{CompileResult compile(std::wstring const&,bool){return CompileResult::Valid;}};
}
namespace fxfile::preview {
constexpr std::size_t kMaxWalk=40,kMaxDepth=8,kMaxResults=20,kMaxContentSearchBytes=100;
SearchQueryValidation validateSearchQuery(SearchQuery const& q) noexcept{
 return q.term==L"invalid"?SearchQueryValidation::InvalidRegex:SearchQueryValidation::Valid;
}
bool regularFolder(std::wstring const&){
 return scenario!=Scenario::MissingFirst&&!(scenario==Scenario::RemovedNoMatch&&finds>0);
}
std::wstring normalizeExtension(std::wstring const& v){return v;}
bool parseOptionalSizeKb(std::wstring const&,bool&,std::uint64_t&){return true;}
bool parseDate(std::wstring const&,std::uint32_t&){return true;}
bool literalMatches(std::wstring const& file,std::wstring const& term,bool){return file.find(term)!=file.npos;}
bool extensionMatches(wchar_t const*,std::wstring const&,bool){return true;}
bool kindMatches(bool dir,SearchEntryKind){return !dir;}
bool criteriaMatch(WIN32_FIND_DATAW const&,bool,SearchQuery const&,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint32_t,std::uint32_t){return true;}
enum class ContentMatch { Match, Canceled, BudgetExceeded };
ContentMatch contentMatches(std::wstring const&,std::uint64_t,std::wstring const&,bool,bool,SearchContentEncoding,fxfile::boundedregex::Pattern*,std::shared_ptr<std::atomic_bool>,std::uint64_t&,SearchResults&){return ContentMatch::Match;}
#include "search-root-enumeration.inc"
}
int main(){
 using namespace fxfile::preview;
 int failures=0;
 auto run=[&](Scenario value,std::wstring term=L"match"){
  scenario=value;closes=finds=0;stop=std::make_shared<std::atomic_bool>(false);
  SearchQuery q;q.term=std::move(term);
  return scanFiles(L"C:\\scope",q,stop);
 };
 auto check=[&](bool pass,const char* label){std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failures+=!pass;};
 auto r=run(Scenario::Denied);check(!r.valid&&!r.invalidPattern&&!r.canceled&&closes==0,"root access denied is not a zero-match success");
 r=run(Scenario::Removed);check(!r.valid&&finds==1&&closes==0,"path lost after attribute validation");
 r=run(Scenario::RemovedNoMatch);check(!r.valid&&finds==1,"root absent after no-match response");
 r=run(Scenario::Empty);check(r.valid&&r.count==0&&closes==0,"existing empty root remains a successful zero");
 r=run(Scenario::MissingFirst);check(!r.valid&&finds==0,"initial invalid scope preserves rejection");
 r=run(Scenario::ChildDenied);check(r.valid&&r.count==0&&finds==2&&closes==1,"inaccessible child retains existing traversal policy");
 r=run(Scenario::Cancel);check(r.canceled&&!r.valid&&finds==1&&closes==0,"cancellation during first enumeration wins");
 r=run(Scenario::Match);check(r.valid&&r.count==1&&r.matches.size()==1&&closes==1,"next search retries normally and closes once");
 r=run(Scenario::Match,L"invalid");check(!r.valid&&r.invalidPattern&&finds==0,"invalid regex keeps its dedicated error");
 return failures?1:0;
}
