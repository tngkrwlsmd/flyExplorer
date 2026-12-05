// Product segmentation with a Windows path iterator on non-Windows hosts.
#include <iostream>
#include <string>
#include <utility>
#include <vector>
struct WindowsPath {
 std::wstring value;
 WindowsPath()=default;
 explicit WindowsPath(std::wstring v):value(std::move(v)){}
 auto const& native()const{return value;}
 static bool sep(wchar_t c){return c==L'\\'||c==L'/';}
 bool hasDrive()const{return value.size()>=2&&value[1]==L':';}
 bool has_root_directory()const{return hasDrive()&&value.size()>2&&sep(value[2]);}
 WindowsPath root_name()const{return WindowsPath(hasDrive()?value.substr(0,2):L"");}
 std::vector<WindowsPath> components()const{
  std::vector<WindowsPath> result;
  std::size_t i=0;
  if(hasDrive()){
   result.push_back(root_name());i=2;
   if(has_root_directory())result.emplace_back(value.substr(i++,1));
  }
  while(i<value.size()){
   auto j=value.find_first_of(L"\\/",i);
   result.emplace_back(value.substr(i,j-i));
   if(j==std::wstring::npos)break;
   i=j+1;
   if(i==value.size())result.emplace_back(L"");
  }
  return result;
 }
 WindowsPath& operator/=(WindowsPath const& p){
  if(p.value.empty())return *this;
  if(p.value.size()==1&&sep(p.value[0])){value+=p.value;return *this;}
  if(!value.empty()&&!sep(value.back())&&value.back()!=L':')value+=L'\\';
  value+=p.value;return *this;
 }
};
struct PathView {
 std::vector<WindowsPath> parts;
 explicit PathView(std::wstring const& value):parts(WindowsPath(value).components()){}
 explicit PathView(WindowsPath const& value):parts(value.components()){}
 auto begin()const{return parts.begin();}
 auto end()const{return parts.end();}
};
std::wstring FriendlyAddress(std::wstring const& value){
 return value==L"shell:MyComputerFolder"?L"내 PC":value;
}
constexpr int TRUE=1,CSTR_EQUAL=2;
int CompareStringOrdinal(wchar_t const* left,int n,wchar_t const* right,int m,int ignoreCase){
 if(n!=m)return 0;
 auto asciiLower=[](wchar_t c){return c>=L'A'&&c<=L'Z'?c+(L'a'-L'A'):c;};
 for(int i=0;i<n;++i)
  if((ignoreCase?asciiLower(left[i]):left[i])!=(ignoreCase?asciiLower(right[i]):right[i]))return 0;
 return CSTR_EQUAL;
}
using Output=std::vector<std::pair<std::wstring,std::wstring>>;
Output project(std::wstring address){
#include "drive-breadcrumb.inc"
 Output result;
 for(auto const& segment:segments)result.emplace_back(segment.label,segment.target);
 return result;
}
int main(){
 int failures=0;
 auto check=[&](bool ok,const char* what){std::cout<<(ok?"PASS ":"FAIL ")<<what<<'\n';failures+=!ok;};
 check(project(L"C:\\")==Output{{L"C:",L"C:\\"}},"root is one segment and retains separator in target");
 check(project(L"C:\\A\\B")==Output{{L"C:",L"C:\\"},{L"A",L"C:\\A"},{L"B",L"C:\\A\\B"}},"root and two ancestors keep complete targets");
 check(project(L"C:\\A\\")==Output{{L"C:",L"C:\\"},{L"A",L"C:\\A"}},"trailing separator is not a button");
 check(project(L"d:/A")==Output{{L"d:",L"d:/"},{L"A",L"d:/A"}},"forward slash drive spelling");
 check(project(L"C:A")==Output{{L"C:",L"C:"},{L"A",L"C:A"}},"legacy drive relative fallback unchanged");
 check(project(L"A\\B")==Output{{L"A",L"A"},{L"B",L"A\\B"}},"relative fallback unchanged");
 check(project(L"shell:MyComputerFolder")==Output{{L"내 PC",L"shell:MyComputerFolder"}},"virtual location remains a single segment");
 check(project(L"ShElL:AppsFolder\\Item")==Output{{L"ShElL:AppsFolder\\Item",L"ShElL:AppsFolder\\Item"}},"mixed-case shell prefix keeps target intact");
 check(project(L"C:\\Shell:Folder\\Item").size()==3,"shell spelling inside a path does not make it virtual");
 return failures?1:0;
}
