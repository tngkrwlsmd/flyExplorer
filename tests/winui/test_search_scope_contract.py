"""Search depth wiring and executable lexical scope/identity boundaries.

The native probe compiles the production pure function bodies on the host.
Its ASCII ordinal shim is not a Windows API or full-app build test.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]


def src(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class SearchScopeContracts(unittest.TestCase):
    def test_scope_control_defaults_to_existing_recursive_behavior(self):
        root = ET.fromstring(src("app/winui/MainWindow.xaml"))
        name = "{http://schemas.microsoft.com/winfx/2006/xaml}Name"
        control = next(n for n in root.iter() if n.get(name) == "SearchSubfoldersBox")
        self.assertEqual(control.get("IsChecked"), "True")
        self.assertEqual(control.get("Content"), "하위 폴더 포함")
        mode = next(n for n in root.iter() if n.get(name) == "SearchModeBox")
        self.assertTrue(any(mode in list(n) and control in list(n) for n in root.iter()),
                        "Depth option must share the existing mode row to preserve result height")
        self.assertIn("bool includeSubfolders=true;", src("app/winui/m19_search.h"))
        features = src("app/winui/m19_features.cpp")
        self.assertIn("context.query.includeSubfolders=SearchSubfoldersBox().IsChecked().GetBoolean();", features)
        self.assertIn("completion.request.query.includeSubfolders?", features)
        self.assertIn('L" · 지정한 폴더만"', features)

    def test_first_root_enumeration_failure_is_not_an_empty_search(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        core = src("app/winui/m19_search.cpp")
        start = core.index("SearchResults scanFiles(")
        body = core[start:core.index("SearchResults scanIndexedFiles(", start)]
        fixture = Path(__file__).with_name("native_search_root_enumeration.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-search-root-enumeration-") as tmp:
            folder = Path(tmp)
            (folder / "search-root-enumeration.inc").write_text(body, encoding="utf-8")
            exe = folder / "probe.exe"
            build = subprocess.run([cc, "-std=c++20", "-I", tmp, "-I", str(ROOT / "app/winui"),
                                    str(fixture), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(run.stdout.count("PASS "), 9, run.stdout)

    def test_traversal_depth_does_not_change_matching_or_safety_limits(self):
        core = src("app/winui/m19_search.cpp")
        scan = core.split("SearchResults scanFiles(", 1)[1].split("SearchResults scanIndexedFiles(", 1)[0]
        self.assertIn("if(query.includeSubfolders&&folderEntry&&", scan)
        self.assertLess(scan.index("if(matched){"), scan.index("if(query.includeSubfolders"))
        self.assertIn("FILE_ATTRIBUTE_REPARSE_POINT", scan)
        self.assertIn("top.second<kMaxDepth", scan)
        self.assertIn("walked>=kMaxWalk", scan)
        self.assertIn("cancel&&cancel->load()", scan)

    def test_index_depth_is_sent_validated_and_rechecked(self):
        core = src("app/winui/m19_search.cpp")
        helper = src("app/winui/helper/FlyShellIsolationHelper.cpp")
        self.assertIn('quoteArg(query.includeSubfolders?L"1":L"0")', core)
        self.assertIn('includeSubfolders?L"WHERE SCOPE=\'":L"WHERE DIRECTORY=\'"', helper)
        self.assertIn("!insideScope(scope,result,includeSubfolders)", helper)
        self.assertIn('if(argc==10&&wcscmp(argv[9],L"0")&&wcscmp(argv[9],L"1"))return 1;', helper)
        self.assertIn('argc<10||!wcscmp(argv[9],L"1")', helper)
        self.assertIn('argc>=9?argv[7]:L"",argc>=9?argv[8]:L""', helper)

    def test_changed_depth_invalidates_result_identity_without_persistence_change(self):
        core = src("app/winui/m19_search.cpp")
        controller = src("app/winui/search_controller.cpp")
        self.assertIn("a.includeSubfolders==b.includeSubfolders", core)
        self.assertIn("fxfile::preview::sameSearchQuery(a.query,b.query)", controller)
        self.assertIn("sameContext(completion.context,liveContext)", controller)
        self.assertNotIn("includeSubfolders", src("src/base/search_preset_store.h"))
        self.assertNotIn("SearchSubfoldersBox", src("app/winui/search_preset_features.cpp"))

    def test_saved_preset_selectors_reject_malformed_rows_atomically(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        relative = "src/base/search_preset_store"
        store = src(relative + ".cpp")

        def between(start, end):
            first = store.index(start)
            return store[first:store.index(end, first)]

        # Stub only file I/O, ASCII decoding and Windows ordinal comparison;
        # loadFrom, the field splitter and candidate validation are production.
        bodies = (
            between("bool bad(", "bool sameNoCase")
            + "bool sameNoCase(std::wstring const& a,std::wstring const& b){return a==b;}\n"
            + between("bool valid(Preset", "bool toUtf8")
            + between("std::vector<std::wstring> split(", "} // namespace\n")
            + "} // namespace\n"
            + between("MutationResult Store::add", "MutationResult Store::update")
            + between("bool Store::loadFrom", "bool Store::saveTo")
        )
        if "bool readSelector(" in store:
            bodies = between("bool readSelector(", "std::vector<std::wstring> split(") + bodies
        with tempfile.TemporaryDirectory(prefix="fly-search-preset-schema-") as tmp:
            root = Path(tmp)
            (root / "search_preset_store.h").write_text(src(relative + ".h"), encoding="utf-8")
            (root / "extracted.inc").write_text(bodies, encoding="utf-8")
            (root / "probe.cpp").write_text(r'''#include "search_preset_store.h"
#include <algorithm>
#include <cassert>
#include <sstream>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
namespace fxfile::searchpresets {
namespace {
std::string fixture;
bool readBytes(std::wstring const&,std::vector<unsigned char>& bytes) {
 bytes.assign(fixture.begin(),fixture.end());return true;
}
bool fromUtf8(std::string const& bytes,std::wstring& text) {
 text.assign(bytes.begin(),bytes.end());return true;
}
#include "extracted.inc"
}
int main() {
 using namespace fxfile::searchpresets;
 Store store;
 auto row=[](int version,const std::string& encoding,const std::string& kind) {
  std::string x="schema="+std::to_string(version)+"\r\n"+"sample\tpattern\t";
  if(version>=2)x+="term\t";
  if(version>=3)x+=encoding+"\t";
  x+=".txt\t0\t";
  if(version==4)x+="0\t";
  return x+"1\t"+kind+"\t\t\t\t\r\n";
 };
 for(int schema=1;schema<=4;++schema) {
  for(int option=0;option<=2;++option) {
   auto v=std::to_string(option);
   fixture=row(schema,v,v);
   assert(store.loadFrom(L"owned-only"));
   assert(store.items().size()==1 && store.items()[0].kind==option);
   assert(store.items()[0].contentEncoding==(schema>=3?option:0));
  }
  if (schema>=3) {
   fixture=row(schema,"2garbage","0");
   if(store.loadFrom(L"owned-only")) {
    std::cerr<<"accepted corrupt encoding at schema "<<schema<<"\n";return 1;
   }
   assert(store.items().size()==1 && store.items()[0].kind==2);
  }
  for(auto value: { std::string("1garbage"),std::string(" 1"),std::string("+1"),
                  std::string("01"),std::string("1\x00z",3),std::string("3"),std::string("") }) {
   fixture=row(schema,"0",value);
   if(store.loadFrom(L"owned-only")) {
    std::cerr<<"accepted corrupt kind at schema "<<schema<<"\n";return 1;
   }
   assert(store.items().size()==1 && store.items()[0].kind==2);
  }
 }
 std::cout<<"SEARCH_PRESET_SCHEMA_1_TO_4_STRICT_ENUMS_ATOMIC_REJECT=PASS\n";
}
''', encoding="utf-8")
            exe = root / "probe.exe"
            subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            str(root / "probe.cpp"), "-o", str(exe)],
                           check=True, capture_output=True, text=True, timeout=45)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("STRICT_ENUMS_ATOMIC_REJECT=PASS", run.stdout)

    def test_preset_profile_write_refuses_to_replace_unreadable_existing_file(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        relative = "src/base/search_preset_store"
        store = src(relative + ".cpp")
        suffix = store.split("bool Store::load() noexcept", 1)[1].split(
            "} // namespace fxfile::searchpresets", 1)[0]
        with tempfile.TemporaryDirectory(prefix="fly-search-preset-write-") as tmp:
            root = Path(tmp)
            (root / "search_preset_store.h").write_text(src(relative + ".h"), encoding="utf-8")
            (root / "safe-save.inc").write_text("bool Store::load() noexcept" + suffix, encoding="utf-8")
            (root / "probe.cpp").write_text(r'''#include "search_preset_store.h"
#include <cassert>
#include <iostream>
using DWORD=unsigned;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4,FILE_FLAG_OPEN_REPARSE_POINT=8;
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
HANDLE CreateFileW(const wchar_t*,DWORD,DWORD,void*,DWORD,DWORD,void*){return 1;}
void CloseHandle(HANDLE){}
bool GetFileInformationByHandle(HANDLE,BY_HANDLE_FILE_INFORMATION*){return true;}
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0u, FILE_ATTRIBUTE_DIRECTORY=16, FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_ALREADY_EXISTS=183;
static DWORD state=0,last=0,attrError=ERROR_FILE_NOT_FOUND;
static std::wstring shadow=L"damaged bytes";
static int writes=0;
DWORD GetFileAttributesW(const wchar_t* p) {if(std::wstring(p)==L"owned-dir")return FILE_ATTRIBUTE_DIRECTORY; if(state==INVALID_FILE_ATTRIBUTES)last=attrError; return state;}
DWORD GetLastError() {return last;}
bool CreateDirectoryW(const wchar_t*,void*) {last=ERROR_ALREADY_EXISTS;return false;}
namespace fxfile::searchpresets {
std::wstring directory(){return L"owned-dir";}
std::wstring Store::privatePath(){return L"owned-dir\\test";}
bool Store::loadFrom(std::wstring const&) noexcept {
 if(shadow != L"valid bytes")return false;
 mItems={Preset{}};
 mItems.front().name=L"valid on disk";
 return true;
}
bool Store::saveToImpl(std::wstring const&,bool*,std::vector<Preset> const*) const noexcept {++writes;state=0;shadow=L"replacement";return true;}
#include "safe-save.inc"
}
int main(){
 using namespace fxfile::searchpresets;
 Store s;
 // Represents the list before the next reload; no real profile was opened.
 state=0;shadow=L"valid bytes";assert(s.load());
 shadow=L"damaged bytes";assert(!s.load());
 bool kept=s.items().size()==1;
 bool overwritten=s.save()||writes||shadow!=L"damaged bytes";
 if(!kept)std::cerr<<"existing selection discarded on read failure\n";
 if(overwritten)std::cerr<<"corrupt input overwritten\n";
 if(!kept||overwritten)return 1;
 shadow=L"valid bytes";assert(!s.save()&&writes==0);
 assert(s.load()&&s.save()&&writes==1);
 state=INVALID_FILE_ATTRIBUTES;last=ERROR_FILE_NOT_FOUND;
 assert(s.load()&&s.items().empty());
 assert(s.save()&&writes==2);
 attrError=5;assert(!s.save()&&writes==2);
 state=FILE_ATTRIBUTE_REPARSE_POINT;assert(!s.save()&&writes==2);
 std::cout<<"PRESET_RELOAD_AND_CORRUPT_SAVE_PRESERVATION=PASS\n";
}
''', encoding="utf-8")
            exe = root / "probe.exe"
            subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            str(root / "probe.cpp"), "-o", str(exe)],
                           check=True, capture_output=True, text=True, timeout=45)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("CORRUPT_SAVE_PRESERVATION=PASS", run.stdout)

    def test_production_lexical_scope_and_context_bodies_compile_and_execute(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        helper = src("app/winui/helper/FlyShellIsolationHelper.cpp")
        inside = "bool insideScope(" + helper.split("bool insideScope(", 1)[1].split("int runIndexedFilenameSearch(", 1)[0]
        quote_sql = "std::wstring sqlQuoted(" + helper.split("std::wstring sqlQuoted(", 1)[1].split("bool insideScope(", 1)[0]
        sql_body = "std::wstring sql=" + helper.split("std::wstring sql=", 1)[1].split("if(!extension.empty())", 1)[0]
        core = src("app/winui/m19_search.cpp")
        same_query = "bool sameSearchQuery(" + core.split("bool sameSearchQuery(", 1)[1].split("SearchResults scanFiles(", 1)[0]
        controller = src("app/winui/search_controller.cpp")
        same_context = "bool SearchController::sameContext(" + controller.split("bool SearchController::sameContext(", 1)[1].split("SearchController::StartStatus SearchController::start(", 1)[0]
        code = r'''
#include "app/winui/search_controller.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
constexpr bool TRUE=true;
constexpr int CSTR_EQUAL=2;
// Only the case-insensitive ASCII behavior needed by the lexical tests.
int CompareStringOrdinal(wchar_t const* a,int na,wchar_t const* b,int nb,bool) {
 if(na!=nb)return 1;
 for(int i=0;i<na;++i){
  auto fold=[](wchar_t c){return c>=L'A'&&c<=L'Z'?c+32:c;};
  if(fold(a[i])!=fold(b[i]))return 1;
 }
 return CSTR_EQUAL;
}
''' + quote_sql + inside + "\nstd::wstring indexSql(bool includeSubfolders,std::wstring const& url,std::wstring const& term){\n" + sql_body + "return sql;\n}\nnamespace fxfile::preview {\n" + same_query + "}\nnamespace fxfile::previewsearch {\n" + same_context + r'''
}
int main(){
 assert(insideScope(L"C:\\Owned",L"C:\\Owned\\match.txt",false));
 assert(insideScope(L"c:\\owned\\",L"C:\\Owned\\한글.txt",false));
 assert(insideScope(L"C:/Owned/",L"C:\\Owned\\match.txt",false));
 assert(!insideScope(L"C:\\Owned",L"C:\\Owned\\Child\\match.txt",false));
 assert(insideScope(L"C:\\Owned",L"C:\\Owned\\Child\\match.txt",true));
 assert(!insideScope(L"C:\\Owned",L"C:\\OwnedOther\\match.txt",true));
 assert(!insideScope(L"C:\\Owned",L"C:\\Owned",true));
 assert(!insideScope(L"C:\\Owned",L"D:\\Owned\\match.txt",true));
 assert(insideScope(L"C:\\",L"C:\\match.txt",false));
 assert(!insideScope(L"C:\\",L"C:\\Child\\match.txt",false));
 assert(insideScope(L"C:/",L"C:\\Child\\match.txt",true));
 assert(indexSql(false,L"file:C:/O'Brien/",L"report").find(
     L"WHERE DIRECTORY='file:C:/O''Brien/'")!=std::wstring::npos);
 assert(indexSql(true,L"file:C:/O'Brien/",L"report").find(
     L"WHERE SCOPE='file:C:/O''Brien/'")!=std::wstring::npos);
 assert(indexSql(true,L"file:C:/Owned/",L"a'b").find(
     L"WHERE SCOPE='file:C:/Owned/' AND System.FileName LIKE '%a''b%'")!=std::wstring::npos);
 fxfile::previewsearch::SearchController::Context a{},b{};
 a.query.term=b.query.term=L"한글 report";
 assert(a.query.includeSubfolders&&b.query.includeSubfolders);
 assert(fxfile::previewsearch::SearchController::sameContext(a,b));
 b.query.includeSubfolders=false;
 assert(!fxfile::previewsearch::SearchController::sameContext(a,b));
 a.query.includeSubfolders=false;
 assert(fxfile::previewsearch::SearchController::sameContext(a,b));
 a.query.mode=b.query.mode=fxfile::preview::SearchMode::WindowsIndex;
 b.query.includeSubfolders=true;
 assert(!fxfile::previewsearch::SearchController::sameContext(a,b));
 // Exact route, folder, query and window retain identity after deleting
 // a background tab before the selected one. Rebase only the tab index.
 b.query.includeSubfolders=false;
 a.windowIdentity=b.windowIdentity=71;
 a.side=b.side=0;
 a.route=b.route=907;
 a.paneFolder=b.paneFolder=L"C:\\Owned";
 a.scope=b.scope=L"C:\\Owned";
 a.tab=2;b.tab=1;
 assert(!fxfile::previewsearch::SearchController::sameContext(a,b));
 assert(fxfile::previewsearch::SearchController::rebaseAfterEarlierTabClosed(a,b));
 assert(a.tab==1&&fxfile::previewsearch::SearchController::sameContext(a,b));
 // Neither a moved folder route nor a changed query/scope/window is accepted.
 a.tab=3;b.route=908;
 assert(!fxfile::previewsearch::SearchController::rebaseAfterEarlierTabClosed(a,b));
 assert(a.tab==3);
 b.route=907;b.query.term=L"changed";
 assert(!fxfile::previewsearch::SearchController::rebaseAfterEarlierTabClosed(a,b));
 assert(a.tab==3);
 b.query.term=a.query.term;b.scope=L"other";
 assert(!fxfile::previewsearch::SearchController::rebaseAfterEarlierTabClosed(a,b));
 assert(a.tab==3);
 b.scope=a.scope;b.windowIdentity=72;
 assert(!fxfile::previewsearch::SearchController::rebaseAfterEarlierTabClosed(a,b));
 assert(a.tab==3);
 b.windowIdentity=71;
 a.tab=0;b.tab=1;
 assert(!fxfile::previewsearch::SearchController::rebaseAfterEarlierTabClosed(a,b));
 assert(a.tab==0);
 std::puts("LEXICAL_SCOPE_AND_QUERY_CONTEXT_PASS");
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-search-scope-") as directory:
            source = Path(directory) / "scope.cpp"
            exe = Path(directory) / "scope"
            source.write_text(code, encoding="utf-8")
            compiled = subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", "-I", str(ROOT), str(source), "-o", str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("LEXICAL_SCOPE_AND_QUERY_CONTEXT_PASS", result.stdout)


    def test_private_search_presets_reject_stale_write_and_delete(self):
        cc=shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        store=src("src/base/search_preset_store.cpp")
        start=store.index("bool Store::load() noexcept")
        stop=store.index("} // namespace fxfile::searchpresets",start)
        fixture=Path(__file__).with_name("native_search_preset_conflict.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-search-preset-conflict-") as directory:
            root=Path(directory)
            atomic = store[store.index("bool writeAtomic("):store.index("// The on-disk selector")]
            encode = store[store.index("bool Store::saveTo("):start]
            (root/"search-preset-atomic.inc").write_text(atomic+encode,encoding="utf-8")
            (root/"search-preset-conflict.inc").write_text(store[start:stop],encoding="utf-8")
            exe=root/"probe"
            build=subprocess.run([cc,"-std=c++17","-I",str(ROOT/"src/base"),"-I",str(root),
                                  str(fixture),"-o",str(exe)],text=True,capture_output=True,timeout=35)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),24)

    def test_search_preset_rejects_a_truncated_final_record(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        store = src("src/base/search_preset_store.cpp")
        def extract(start, end):
            i = store.index(start)
            return store[i:store.index(end, i)]
        helpers = (extract("bool bad(", "bool toUtf8(")
                   + extract("bool readSelector(", "} // namespace"))
        operations = extract("MutationResult Store::add(", "bool Store::saveTo(")
        fixture = Path(__file__).with_name("native_search_preset_recovery.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-search-preset-") as directory:
            folder = Path(directory)
            (folder / "preset-helpers.inc").write_text(helpers, encoding="utf-8")
            (folder / "preset-operations.inc").write_text(operations, encoding="utf-8")
            binary = folder / "probe.exe"
            result = subprocess.run([cc, "-std=c++20", "-I", str(folder), "-I",
                                     str(ROOT / "src/base"), str(fixture), "-o", str(binary)],
                                    capture_output=True, text=True, timeout=40)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(run.stdout.count("PASS "), 7)

    def test_search_preset_recovery_preserves_the_unsaved_name(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        cpp = src("app/winui/search_preset_features.cpp")
        header = src("app/winui/MainWindow.xaml.h")
        def extract(start, end):
            i = cpp.index(start)
            return cpp[i:cpp.index(end, i)]
        fixture = Path(__file__).with_name("native_search_preset_draft_recovery.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-search-preset-draft-") as directory:
            folder = Path(directory)
            decl = next(line for line in header.splitlines()
                        if line.strip().startswith("void RefreshSearchPresetManager("))
            (folder / "draft-decl.inc").write_text(decl, encoding="utf-8")
            bodies = (extract("bool MainWindow::EnsureSearchPresetStoreWritable(",
                              "fxfile::searchpresets::Preset MainWindow::SearchPresetFromUi(")
                      + extract("void MainWindow::RefreshSearchPresetManager(",
                                "void MainWindow::OnSearchPresetSelectionChanged("))
            (folder / "draft-recovery.inc").write_text(bodies, encoding="utf-8")
            binary = folder / "probe.exe"
            result = subprocess.run([cc, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                     "-I", str(folder), str(fixture), "-o", str(binary)],
                                    capture_output=True, text=True, timeout=40)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(run.stdout.count("PASS "), 6)

    def test_recent_search_selection_rejects_delayed_or_reused_rows(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=(ROOT/"app/winui/m19_features.cpp").read_text(encoding="utf-8-sig")
        begin=code.index("void MainWindow::OnSelectSearchRecent(")
        end=code.index("void MainWindow::OnClearSearchRecent(",begin)
        fixture=r"""
#include <string>
#include <vector>
#include <cstdint>
using hstring=std::wstring;
struct Row {hstring text; explicit operator bool() const{return !text.empty();}
    auto Content()const{return text;}};
struct Box;
struct IInspectable {
    int id=0; hstring text;
    IInspectable(std::nullptr_t=nullptr){}
    IInspectable(int n,hstring v=L""):id(n),text(v){}
    explicit operator bool()const{return id!=0;}
    bool operator==(IInspectable const& b)const{return id==b.id;}
    template<class T>T try_as() const{return T(*this);}
};
struct Rows {
    std::vector<IInspectable> values;
    auto Size()const{return values.size();}
    auto GetAt(std::size_t i)const{return values.at(i);}
    bool IndexOf(IInspectable const& row,std::uint32_t& at)const{
        for(at=0;at<values.size();++at)if(values[at]==row)return true;
        return false;
    }
};
struct Box {
    int identity=1,index=0;
    IInspectable selected{10,L"folder"};
    Rows rows{{IInspectable(10,L"folder")}};
    Box()=default;
    Box(IInspectable const& s):identity(s.id){}
    bool operator==(Box const& b)const{return identity==b.identity;}
    auto SelectedIndex()const{return index;}
    auto SelectedItem()const{return selected;}
    auto const& Items()const{return rows;}
};
using ComboBox=Box;
struct ComboBoxItem:Row {ComboBoxItem(IInspectable const& item):Row{item.text}{}};
template<class T>T unbox_value(hstring const& text){return text;}
struct SelectionChangedEventArgs {Rows added;auto AddedItems()const{return added;}};
enum class Visibility {Visible,Collapsed};
struct Panel {auto Visibility()const{return ::Visibility::Visible;} explicit operator bool()const{return true;}};
struct Field {hstring text=L"draft";void Text(hstring v){text=v;}};
struct MainWindow {
    [[maybe_unused]] bool mClosing=false, mPopulatingRecents=false;
    IInspectable mSearchRecentAppliedRow{nullptr};
    Box box;
    struct Controller {std::vector<hstring> paths{L"folder"};auto recentScopes()const{return paths;}} mSearchController;
    Field scope,status;
    auto& SearchRecentBox(){return box;}
    auto SearchPanel(){return Panel{};}
    auto& SearchScopeBox(){return scope;}
    auto& StatusText(){return status;}
    void OnSelectSearchRecent(IInspectable const&,SelectionChangedEventArgs const&);
};
""" + code[begin:end] + r"""
int main(){
    MainWindow w;
    auto valid=SelectionChangedEventArgs{Rows{{IInspectable(10,L"folder")}}};
    w.OnSelectSearchRecent(IInspectable(1),{Rows{{IInspectable(8,L"old")}}});
    if(w.scope.text!=L"draft")return 1;
    w.OnSelectSearchRecent(IInspectable(1),{});
    if(w.scope.text!=L"draft")return 2;
    w.OnSelectSearchRecent(IInspectable(2),valid);
    if(w.scope.text!=L"draft")return 3;
    w.mSearchController.paths={L"replacement"};
    w.OnSelectSearchRecent(IInspectable(1),valid);
    if(w.scope.text!=L"draft")return 4;
    w.mSearchController.paths={L"folder"};
    w.OnSelectSearchRecent(IInspectable(1),valid);
    if(w.scope.text!=L"folder")return 5;
    w.scope.text=L"newer draft";
    w.OnSelectSearchRecent(IInspectable(1),valid);
    if(w.scope.text!=L"newer draft")return 6;
    w.box.selected=nullptr; w.box.index=-1;
    w.OnSelectSearchRecent(IInspectable(1),{});
    w.box.selected=IInspectable(10,L"folder");w.box.index=0;
    w.OnSelectSearchRecent(IInspectable(1),valid);
    if(w.scope.text!=L"folder")return 7;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-search-recent-row-") as folder:
            root=Path(folder)
            unit=root/"row.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"recent scope row case {ran.returncode}")

if __name__ == "__main__":
    unittest.main()
