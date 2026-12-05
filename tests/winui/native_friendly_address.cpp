#include <algorithm>
#include <cwctype>
#include <iostream>
#include <string>

#include "friendly-address.inc"

int main()
{
    int failures=0;
    auto check=[&](const char* label,bool ok) {
        if(!ok)++failures;
        std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';
    };
    const std::wstring guid=L"{20D04FE0-3AEA-1069-A2D8-08002B30309D}";
    const std::wstring alias=L"내 PC";
    const auto drives=L"C:\\자료\\backup-"+guid;
    const auto share=L"\\\\server\\share\\Archive."+guid;
    const auto descendant=L"::"+guid+L"\\D:\\내 폴더";
    const auto suffix=L"shell:::"+guid+L"-other";
    check("named shell root",FriendlyAddress(L"sHeLl:MyComputerFolder")==alias);
    check("desktop namespace root",FriendlyAddress(L"::"+guid)==alias);
    check("shell protocol root",FriendlyAddress(L"shell:::"+guid)==alias);
    check("local path preserves displayed and resubmitted address",
          FriendlyAddress(drives)==drives&&ResolveFriendlyAddress(FriendlyAddress(drives))==drives);
    check("UNC path preserves displayed and resubmitted address",
          FriendlyAddress(share)==share&&ResolveFriendlyAddress(FriendlyAddress(share))==share);
    check("namespace child is not the root",FriendlyAddress(descendant)==descendant);
    check("longer namespace spelling is not the root",FriendlyAddress(suffix)==suffix);
    check("a different namespace path is unchanged",
          FriendlyAddress(L"::{645FF040-5081-101B-9F08-00AA002F954E}")==L"::{645FF040-5081-101B-9F08-00AA002F954E}");
    check("only friendly label resolves to named shell target",
          ResolveFriendlyAddress(FriendlyAddress(L"::"+guid))==L"shell:MyComputerFolder");
    return failures!=0;
}
