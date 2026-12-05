"""Execute the actual cancellation notice branch with isolated workspaces."""
from pathlib import Path
import shutil
import unittest
from tempfile import TemporaryDirectory
import subprocess
s=(Path(__file__).resolve().parents[2] / 'app/winui/m22_transfers.cpp').read_text(encoding='utf-8-sig')
a=s.index(' else if(status==Start::Cancelled)')
b=s.index(' else if(status==Start::AllSkipped)',a)
c=s[a:b]
if c.lstrip().startswith("else"): c=c.replace("else if","if",1)
host=r'''
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
struct State{std::uint64_t identity;std::wstring fileOperationNotice=L"prior";};
struct Space{std::vector<State> tabs{{1},{2}};std::size_t count(){return tabs.size();}
 State& state(std::size_t i){return tabs[i];}} mWorkspace;
int selected=0;
State& ActiveWindowTab(){return mWorkspace.state(selected);}
struct TextValue{std::wstring live=L"previous";void Text(std::wstring s){live=s;}} label;
TextValue& StatusText(){return label;}
enum class Start{Cancelled};
void close(std::uint64_t confirmationWindow){
 [[maybe_unused]] const auto status=Start::Cancelled;
 INSERT
}
int main(){
 close(1);bool active=label.live!=L"previous"&&ActiveWindowTab().fileOperationNotice==label.live;
 selected=1;label.live=L"new tab";mWorkspace.state(0).fileOperationNotice=L"prior";close(1);
 bool background=label.live==L"new tab"&&mWorkspace.state(0).fileOperationNotice!=L"prior"&&
  ActiveWindowTab().fileOperationNotice==L"prior";
 mWorkspace.tabs.erase(mWorkspace.tabs.begin());selected=0;close(1);
 bool closed=label.live==L"new tab"&&ActiveWindowTab().fileOperationNotice==L"prior";
 std::cout<<active<<background<<closed<<"\n";return active&&background&&closed?0:1;
}
'''.replace('INSERT',c)

class ConfirmationNotice(unittest.TestCase):
    def test_notice_uses_original_window(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("C++ host compiler unavailable")
        with TemporaryDirectory() as d:
            p, out=Path(d)/"notice.cpp", Path(d)/"notice"
            p.write_text(host,encoding="utf-8")
            subprocess.run([compiler,"-std=c++20",str(p),"-o",str(out)],
                           check=True,capture_output=True,text=True)
            result=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout)
        for name in ("ConfirmRecycle","ConfirmCollision"):
            dialog=s.split("winrt::fire_and_forget MainWindow::"+name+"(",1)[1]
            declared=dialog.index("confirmationWindow=ActiveWindowTab().identity;")
            self.assertLess(declared,dialog.index("co_await dialog.ShowAsync()"))
            self.assertIn("confirmationWindow);",dialog)


if __name__ == "__main__":
    unittest.main()
