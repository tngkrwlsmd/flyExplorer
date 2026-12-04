// Simulate WinRT UTF-16 code units in the real presentation branch.
#include <codecvt>
#include <cstdint>
#include <iostream>
#include <locale>
#include <string>
#include <vector>
using hstring=std::wstring;
namespace winrt {
hstring to_hstring(std::string const& bytes){
 auto utf16=std::wstring_convert<std::codecvt_utf8_utf16<char16_t>,char16_t>{}.from_bytes(bytes);
 return hstring(utf16.begin(),utf16.end());
}
}
struct Widget {std::wstring value;void Text(hstring const& x){value=x;}};
struct Preview {
 Widget body,status;
 Widget& TextPreviewBody(){return body;}
 Widget& TextPreviewStatus(){return status;}
};
int main(){
 static const std::string bom="\xef\xbb\xbf";
 int fails=0;
 auto check=[&](std::string content,std::wstring expected,bool clipped,char const* name){
  Preview state;auto* ui=&state;
  const std::vector<std::uint8_t> bytes(content.begin(),content.end());
#include "preview-bom-render.inc"
  const bool pass=state.body.value==expected&&state.status.value==
      (clipped?L"파일 앞부분만 표시합니다.":L"텍스트 파일 미리보기");
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';fails+=!pass;
 };
 check("text",L"text",false,"ordinary UTF-8 is unchanged");
 check(bom+"text",L"text",false,"initial BOM is not displayed");
 check(bom,L"",false,"BOM-only text is visually empty");
 check("a"+bom+"b",L"a\ufeffb",false,"interior U+FEFF is preserved");
 check(bom+std::string(8192,'x'),std::wstring(8192,L'x'),false,
       "initial BOM uses no character of the layout budget");
 check(std::string(8191,'x')+"\xf0\x9f\x99\x82",std::wstring(8191,L'x'),true,
       "a surrogate pair cannot be split at the existing cap");
 return fails?1:0;
}
