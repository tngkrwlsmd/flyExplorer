#pragma once
// The real preferences store is compiled against this memory-only Win32 double.
#include <algorithm>
#include <cstring>
#include <cwchar>
#include <string>
using DWORD=unsigned long;using BOOL=int;using HANDLE=int;
struct LARGE_INTEGER{long long QuadPart{};};
inline constexpr int MAX_PATH=260,INVALID_HANDLE_VALUE=-1,FALSE=0;
inline constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,FILE_SHARE_READ=4,FILE_SHARE_WRITE=8,FILE_SHARE_DELETE=16, OPEN_EXISTING=3,TRUNCATE_EXISTING=5,FILE_ATTRIBUTE_NORMAL=32,FILE_ATTRIBUTE_DIRECTORY=64,FILE_ATTRIBUTE_REPARSE_POINT=128,INVALID_FILE_ATTRIBUTES=~0UL,ERROR_ALREADY_EXISTS=183,ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_SHARING_VIOLATION=32,MOVEFILE_REPLACE_EXISTING=256,MOVEFILE_WRITE_THROUGH=512;
inline std::string stored,temporary;
inline bool exists=false,readable=true,createBeforeRename=false,failReplace=false;
inline DWORD err=0;
inline int replacements=0;
inline DWORD GetEnvironmentVariableW(const wchar_t*,wchar_t* b,DWORD){const std::wstring p=L"C:\\OwnedTest";std::copy(p.begin(),p.end(),b);return p.size();}
inline HANDLE CreateFileW(const wchar_t*,DWORD access,DWORD,void*,DWORD,DWORD,void*){
 if(access==GENERIC_WRITE)return 2;
 if(!exists){err=ERROR_FILE_NOT_FOUND;return INVALID_HANDLE_VALUE;}
 if(!readable){err=ERROR_SHARING_VIOLATION;return INVALID_HANDLE_VALUE;}
 return 1;
}
inline BOOL GetFileSizeEx(HANDLE,LARGE_INTEGER* n){n->QuadPart=stored.size();return true;}
inline BOOL ReadFile(HANDLE,void* data,DWORD n,DWORD* read,void*){std::memcpy(data,stored.data(),n);*read=n;return true;}
inline BOOL CloseHandle(HANDLE){return true;}
inline DWORD GetLastError(){return err;}
inline BOOL CreateDirectoryW(const wchar_t*,void*){return true;}
inline DWORD GetFileAttributesW(const wchar_t*){return FILE_ATTRIBUTE_DIRECTORY;}
inline BOOL GetTempFileNameW(const wchar_t*,const wchar_t*,int,wchar_t* p){std::wcscpy(p,L"fake-owned-temp");return true;}
inline BOOL DeleteFileW(const wchar_t*){temporary.clear();return true;}
inline BOOL WriteFile(HANDLE,const void* data,DWORD n,DWORD* written,void*){temporary.assign(static_cast<const char*>(data),n);*written=n;return true;}
inline BOOL FlushFileBuffers(HANDLE){return true;}
inline BOOL MoveFileExW(const wchar_t*,const wchar_t*,DWORD flags){
 if(createBeforeRename){stored="created by another writer";exists=true;}
 if(failReplace||(exists&&!(flags&MOVEFILE_REPLACE_EXISTING)))return false;
 stored=temporary;exists=true;++replacements;return true;
}
