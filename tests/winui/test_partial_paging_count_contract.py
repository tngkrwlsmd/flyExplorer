"""Run the actual page-count label calculation after incomplete indexing."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

class PartialPagingCount(unittest.TestCase):
    def test_partial_index_keeps_retry_visible_after_last_rendered_row(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        a=src.index("        const bool hasForward=indexedProjection?")
        b=src.index("        previous.Visibility",a)
        code=r"""
#include <cstddef>
bool visible(bool indexedProjection,bool truncated,bool onLimit){
 const struct {bool indexToComplete=false;bool fullModelLimitReached;} state{false,onLimit};
 const struct {bool truncated;std::size_t nextOffset=30000;
               std::size_t residentEndOffset()const{return 29700;}} snapshot{truncated};
 const bool grouped=false;
 const struct {bool hasMore=false;} groupPage;
 const struct {std::size_t size()const{return 160;}} order;
 const struct {std::size_t visibleCount=160;} budget;
 auto hasNext=[&]{
 CHECK
 return hasMore;
 };
 return hasNext();
}
int main(){
 if(!visible(true,true,false))return 1;
 if(visible(true,false,false))return 2;
 if(visible(true,true,true))return 3;
 if(!visible(false,false,false))return 4;
}
""".replace(" CHECK",src[a:b].replace("state.visibleCount","budget.visibleCount"))
        with tempfile.TemporaryDirectory() as d:
            cpp,exe=Path(d)/"retry.cpp",Path(d)/"probe"
            cpp.write_text(code,encoding="utf-8")
            proc=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,f"page visibility case {run.returncode}")

    def test_async_failure_keeps_already_visible_name_index_selection(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        a=src.index("                state.streamToComplete=false;",src.index("        if(completed.kind==Kind::Failed){"))
        b=src.index("                FillFiles(completed.side);",a)
        code=r"""
#include <algorithm>
#include <cstddef>
#include <vector>
std::size_t retained(bool indexed,bool caughtUp,int sort){
 struct {bool streamToComplete=true,indexToComplete=true,indexedNameProjection;
         int sortMode;std::size_t visibleCount=3000;} state{true,true,indexed,sort};
 struct Session{
  std::size_t frontier;
  struct Snapshot{std::size_t nextOffset=30000;std::vector<int> children=std::vector<int>(2048);} s;
  auto indexedFrontier()const{return frontier;}
  auto const& snapshot()const{return s;}
 };
 struct {std::size_t active=0;Session tabs[1];} pane{0,{{caughtUp?30000u:29999u}}};
 CHECK
 return state.visibleCount;
}
int main(){
 if(retained(true,true,0)!=3000)return 1;
 if(retained(false,true,0)!=2048)return 2;
 if(retained(true,false,0)!=2048)return 3;
 if(retained(true,true,4)!=2048)return 4;
}
""".replace(" CHECK",src[a:b])
        with tempfile.TemporaryDirectory() as d:
            cpp,exe=Path(d)/"retained.cpp",Path(d)/"probe"
            cpp.write_text(code,encoding="utf-8")
            proc=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,f"retained page case {run.returncode}")

    def test_partial_index_total_keeps_plus(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        src=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        a=src.index("        const bool sequential=")
        b=src.index("        button.Content(",a)
        host=r'''
#include <algorithm>
#include <cstddef>
#include <string>
struct Snapshot {
 std::size_t baseOffset=0,nextOffset=20480,end=20480;
 bool truncated=false;
 std::size_t residentEndOffset()const{return end;}
};
std::wstring run(bool indexedProjection,bool grouped,bool collecting,
                 Snapshot snapshot){
 const int mode=0;
 struct {std::size_t size() const{return 20480;}} order;
 struct {std::size_t visibleFileRows=3,totalFileRows=9;} groupPage;
 const struct {std::wstring filenameFilter;std::size_t visibleCount=160;
               bool indexToComplete;} state{L"",160,collecting};
 COUNT
 return progress;
}
int main(){
 if(run(true,false,false,{0,20480,4000,true})!=L"160/20480+")return 1;
 if(run(true,false,false,{7000,20480,4000,false})!=L"160/20480")return 2;
 if(run(true,false,true,{})!=L"160/20480+")return 3;
 if(run(false,false,false,{7000,20480,20480,false})!=L"7160/20480+")return 4;
 if(run(false,true,false,{})!=L"3/9")return 5;
}
'''.replace(" COUNT",src[a:b])
        with tempfile.TemporaryDirectory() as d:
            cpp,exe=Path(d)/"count.cpp",Path(d)/"count"
            cpp.write_text(host,encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                           check=True,capture_output=True,text=True)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,"page count case %s" % result.returncode)

if __name__=="__main__":
    unittest.main()
