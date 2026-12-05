"""Run the actual page-count label calculation after incomplete indexing."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

class PartialPagingCount(unittest.TestCase):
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
