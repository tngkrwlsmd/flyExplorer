#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "ui_preferences.h"
#include <array>
#include <string>
namespace fxfile::uisettings {
namespace {
std::wstring directory(){
 std::array<wchar_t,32768> buf{};
 const auto n=::GetEnvironmentVariableW(L"LOCALAPPDATA",buf.data(),static_cast<DWORD>(buf.size()));
 if(!n||n>=buf.size())return {};
 return std::wstring(buf.data(),n)+L"\\flyExplorer";
}
std::string themeName(Theme theme){
 switch(theme){case Theme::Light:return "light";case Theme::Dark:return "dark";default:return "system";}
}
std::string viewName(int view){
 switch(view){case 1:return "list";case 2:return "small-icons";case 3:return "medium-icons";case 4:return "large-icons";case 5:return "extra-large-icons";case 6:return "tiles";case 7:return "content";default:return "details";}
}
std::string legacyText(Theme theme){return "schema=1\r\nlanguage=ko-KR\r\ntheme="+themeName(theme)+"\r\n";}
std::string text(Theme theme,int view){return "schema=2\r\nlanguage=ko-KR\r\ntheme="+themeName(theme)+"\r\nview="+viewName(view)+"\r\n";}
std::string text3(Theme theme,int view,int address,int search){
 return "schema=3\r\nlanguage=ko-KR\r\ntheme="+themeName(theme)+
    "\r\nview="+viewName(view)+"\r\naddress-shortcut="+std::to_string(address)+
    "\r\nsearch-shortcut="+std::to_string(search)+"\r\n";
}
}
std::wstring privatePath(){auto dir=directory();return dir.empty()?L"":dir+L"\\ui-preferences-v1.txt";}
namespace {
ReadState readPreferences(std::wstring const& path, Preferences& out){
 out=Preferences{};
 if(path.empty())return ReadState::Unreadable;
 HANDLE h=::CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
 if(h==INVALID_HANDLE_VALUE){
  const auto error=::GetLastError();
  return error==ERROR_FILE_NOT_FOUND||error==ERROR_PATH_NOT_FOUND?
      ReadState::Missing:ReadState::Unreadable;
 }
 LARGE_INTEGER length{};if(!::GetFileSizeEx(h,&length)||length.QuadPart<24||length.QuadPart>512){::CloseHandle(h);return ReadState::Unreadable;}
 char bytes[513]{};DWORD read=0;const bool ok=::ReadFile(h,bytes,static_cast<DWORD>(length.QuadPart),&read,nullptr)!=FALSE;::CloseHandle(h);
 if(!ok||read!=length.QuadPart)return ReadState::Unreadable;std::string data(bytes,read);
 const std::array<Theme,3> themes{{Theme::System,Theme::Light,Theme::Dark}};
 for(auto theme:themes){if(data==legacyText(theme)){out.theme=theme;out.defaultViewMode=0;return ReadState::Valid;}}
 for(auto theme:themes)for(int view=0;view<8;++view){
  if(data==text(theme,view)){out.theme=theme;out.defaultViewMode=view;return ReadState::Valid;}
  for(int address=0;address<kFocusShortcutCount;++address)
   for(int search=0;search<kFocusShortcutCount;++search){
   if(!validFocusShortcuts(address,search))continue;
   if(data==text3(theme,view,address,search)){
    out.theme=theme;out.defaultViewMode=view;
    out.addressShortcut=address;out.searchShortcut=search;return ReadState::Valid;
   }
  }
 }
 return ReadState::Unreadable;
}
}
ReadState loadState(Preferences& out) noexcept{
 return readPreferences(privatePath(),out);
}
bool load(Preferences& out) noexcept{
 return loadState(out)==ReadState::Valid;
}
bool save(Preferences const& pref) noexcept {
 if(pref.language!=L"ko-KR"||pref.defaultViewMode<0||pref.defaultViewMode>7)return false;
 if(pref.theme!=Theme::System&&pref.theme!=Theme::Light&&pref.theme!=Theme::Dark)return false;
 if(!validFocusShortcuts(pref.addressShortcut,pref.searchShortcut))return false;
 auto dir=directory();if(dir.empty())return false;
 if(!::CreateDirectoryW(dir.c_str(),nullptr)&&::GetLastError()!=ERROR_ALREADY_EXISTS)return false;
 auto attrs=::GetFileAttributesW(dir.c_str());if(attrs==INVALID_FILE_ATTRIBUTES||!(attrs&FILE_ATTRIBUTE_DIRECTORY)||(attrs&FILE_ATTRIBUTE_REPARSE_POINT))return false;
 wchar_t temporary[MAX_PATH]{};if(dir.size()>MAX_PATH-35||!::GetTempFileNameW(dir.c_str(),L"fxp",0,temporary))return false;
 HANDLE h=::CreateFileW(temporary,GENERIC_WRITE,0,nullptr,TRUNCATE_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
 if(h==INVALID_HANDLE_VALUE){::DeleteFileW(temporary);return false;}
 const auto body=text3(pref.theme,pref.defaultViewMode,pref.addressShortcut,pref.searchShortcut);DWORD written=0;
 bool good=::WriteFile(h,body.data(),static_cast<DWORD>(body.size()),&written,nullptr)!=FALSE&&written==body.size();
 if(good)good=::FlushFileBuffers(h)!=FALSE;if(!::CloseHandle(h))good=false;
 if(good){
  const auto dest=dir+L"\\ui-preferences-v1.txt";
  Preferences previous;
  const auto existing=readPreferences(dest,previous);
  // A failed read is not equivalent to a missing file. Never replace it.
  if(existing==ReadState::Unreadable)good=false;
  else if(existing==ReadState::Missing)
   good=::MoveFileExW(temporary,dest.c_str(),MOVEFILE_WRITE_THROUGH)!=FALSE;
  else
   good=::MoveFileExW(temporary,dest.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)!=FALSE;
 }
 if(!good)::DeleteFileW(temporary);return good;
}
}
