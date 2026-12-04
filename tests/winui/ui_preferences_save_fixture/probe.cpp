#include <windows.h>
#include "ui_preferences.h"
#include <iostream>
int main(){
 using namespace fxfile::uisettings;
 int fails=0;
 for(int k=0;k<6;++k){
  exists=k!=0&&k!=4;readable=k!=3;replacements=0;
  createBeforeRename=k==4;failReplace=k==5;temporary.clear();
  stored=k==2?"truncated":"schema=1\r\nlanguage=ko-KR\r\ntheme=dark\r\n";
  const auto before=stored;
  Preferences p;p.theme=Theme::Light;
  const bool wrote=save(p);
  const bool ok=k<2?wrote&&replacements==1&&stored!=before:
      !wrote&&replacements==0&&temporary.empty()&&
      stored==(k==4?"created by another writer":before);
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';fails+=!ok;
 }
 return fails?1:0;
}
