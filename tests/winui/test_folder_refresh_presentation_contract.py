"""Host checks using the actual FillFiles focus and paging decisions."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class FolderRefreshPresentation(unittest.TestCase):
    def test_actual_focus_and_metadata_scope(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        src = (Path(__file__).resolve().parents[2] /
               "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        fill = src.split("void MainWindow::FillFiles(int side)", 1)[1]
        focus = fill.split("if(focusRow){", 1)[1].split("}else if(focusDisclosure)", 1)[0]
        reset = fill.split("state.renderedFolder==snapshot.parsingName;", 1)[1].split(
            "auto previous=", 1)[0]
        host = r'''
#include <iostream>
#include <string>
enum class FocusState {Programmatic};
enum class Visibility {Visible, Collapsed};
bool editing;
int scrolled, focused;
struct Editor { double Opacity(){return editing?1.0:0.0;} };
struct AddressDisplay {
 auto Visibility() const -> ::Visibility {
  return editing?::Visibility::Collapsed : ::Visibility::Visible;
 }
};
Editor AddressBox(){return {};}
AddressDisplay AddressDisplayButton(){return {};}
struct Row { void Focus(FocusState){++focused;} };
struct View { void ScrollIntoView(Row){++scrolled;} };
bool focus(bool revealAfterRefresh,bool draft,int expectedScroll,int expectedFocus) {
 editing=draft;scrolled=focused=0;View view;Row focusRow;
 FOCUS
 return scrolled==expectedScroll&&focused==expectedFocus;
}
struct Cache {
 void switchTo(int,int,int){}
 bool enabled(){return false;}
 int mode(){return 0;}
 int collapse(){return 0;}
};
struct State {
 int visibleRoute=1,visibleTab=0,metadataRoute=1,metadataTab=0,visibleCount=99,sortMode=4;
 int groupMode=0,groupCollapse=0;
 bool groupByType=false,streamToComplete=true,indexToComplete=true;
 bool indexedNameSort=false,indexedMetadataSort=true,indexedNameProjection=true;
 bool fullModelLimitReached=true;
 std::string renderedFolder="old";
 Cache groupTabCache;
 void invalidateMetadata(){metadataRoute=0;}
};
bool paging(int nextRoute,std::string nextFolder,bool expectReset) {
 State state; const int side=0;
 const struct {int active=0;} pane;
 const struct {std::string parsingName;} snapshot{nextFolder};
 RESET
 return state.sortMode==4 &&
 (expectReset?(!state.indexedMetadataSort&&!state.indexToComplete&&
  !state.streamToComplete&&!state.indexedNameProjection&&
  !state.fullModelLimitReached&&state.metadataRoute==0&&state.visibleCount==160)
 : (state.indexedMetadataSort&&state.indexToComplete&&state.streamToComplete&&
  state.indexedNameProjection&&state.fullModelLimitReached&&state.metadataRoute==1));
}
int main(){
 const bool cases[]={focus(true,true,1,0),focus(true,false,1,1),
   focus(false,false,0,1),paging(1,"new",true),paging(1,"old",false),
   paging(2,"old",true)};
 int passed=0;
 for(bool value:cases){++passed;std::cout<<passed<<" "<<(value?"PASS":"FAIL")<<"\n";}
 for(bool value:cases)if(!value)return 1;
}
'''.replace("FOCUS", focus).replace("RESET", reset)
        with tempfile.TemporaryDirectory() as path:
            cpp, exe = Path(path) / "host.cpp", Path(path) / "host"
            cpp.write_text(host, encoding="utf-8")
            subprocess.run([compiler, "-std=c++20", str(cpp), "-o", str(exe)],
                           check=True, capture_output=True, text=True)
            result = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
