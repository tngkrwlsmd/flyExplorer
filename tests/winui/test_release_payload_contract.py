"""Release payload selection and provenance are explicit and source-free."""
from pathlib import Path
import importlib.util
import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
PACKAGE=ROOT/"packaging"/"package.py"
PROVENANCE=ROOT/"packaging"/"provenance.py"


def load_module(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod


def module():
    return load_module(PACKAGE,"fly_package")


def provenance_module():
    return load_module(PROVENANCE,"fly_provenance")


class ReleasePayloadContract(unittest.TestCase):
    def test_required_product_payload(self):
        m=module()
        required=set(m.REQUIRED_TOP)
        for name in ("flyExplorer.exe","flyExplorer.pri","FlyExplorer.winmd",
                     "FlyShellIsolationHelper.exe",
                     "Microsoft.WindowsAppRuntime.Bootstrap.dll"):
            self.assertIn(name,required)
        for old in ("FlyExplorerWinUIShell.exe","FlyExplorerIslandBridge.dll"):
            self.assertNotIn(old,required)
        notices={rel.as_posix() for _,rel in m.distribution_sources()}
        self.assertFalse((ROOT/"LICENSE").exists())
        self.assertFalse((ROOT/"packaging/licenses/GPL-3.0.txt").exists())
        self.assertNotIn("licenses/flyExplorer-LICENSE.txt",notices)
        self.assertNotIn("licenses/GPL-3.0.txt",notices)
        for name in ("licenses/THIRD_PARTY-NOTICES.txt","licenses/PAYLOAD_PROVENANCE.md",
                     "licenses/nuget/microsoft.windowsappsdk/2.5.1/license.txt",
                     "licenses/nuget/microsoft.windowsappsdk/2.5.1/NOTICE.txt",
                     "licenses/nuget/microsoft.web.webview2/1.0.3719.77/LICENSE.txt",
                     "licenses/nuget/microsoft.web.webview2/1.0.3719.77/NOTICE.txt",
                     "licenses/nuget/microsoft.windows.ai.machinelearning/2.1.74/ThirdPartyNotices.txt"):
            self.assertIn(name,notices)

    def test_tracked_nuget_notice_inventory_covers_current_runtime_origins(self):
        base=ROOT/"packaging/licenses/nuget"
        expected={
            ("microsoft.web.webview2","1.0.3719.77"),
            ("microsoft.windows.ai.machinelearning","2.1.74"),
            ("microsoft.windowsappsdk","2.5.1"),
            ("microsoft.windowsappsdk.ai","2.5.5"),
            ("microsoft.windowsappsdk.dwrite","2.1.0"),
            ("microsoft.windowsappsdk.foundation","2.3.12"),
            ("microsoft.windowsappsdk.interactiveexperiences","2.1.9"),
            ("microsoft.windowsappsdk.search","2.5.5"),
            ("microsoft.windowsappsdk.widgets","2.0.5"),
            ("microsoft.windowsappsdk.winui","2.3.9"),
        }
        actual={(pkg.name,ver.name) for pkg in base.iterdir() if pkg.is_dir()
                for ver in pkg.iterdir() if ver.is_dir()}
        self.assertEqual(expected,actual)
        for package,version in expected:
            files=[p for p in (base/package/version).rglob("*") if p.is_file()]
            self.assertTrue(files,(package,version))

    def test_release_build_separates_symbols_and_link_artifacts(self):
        build=(ROOT/"app/winui/build.cmd").read_text(encoding="utf-8-sig")
        self.assertIn(r"%OUT%\symbols\winui\Release",build)
        self.assertIn("flyExplorer.pdb",build)
        self.assertIn("flyExplorer.lib",build)
        self.assertIn("flyExplorer.exp",build)

    def test_r07_build_variants_own_distinct_runtime_objects_and_symbols(self):
        build=(ROOT/"app/winui/build.cmd").read_text(encoding="utf-8-sig")
        condition='if "%FLYEXPLORER_R07_OWNED_RUNTIME_BUILD%"=="1" ('
        normal, owned=build.split(condition,1)
        owned, rest=owned.split("\n)\n",1)
        for variable, path in (
            ("APP_OUT", r"%OUT%\winui\%CONFIG%"),
            ("APP_OBJ", r"%OUT%\obj\winui\%CONFIG%"),
            ("APP_SYMBOLS", r"%OUT%\symbols\winui\Release"),
        ):
            self.assertIn(f'set "{variable}={path}"',normal)
            self.assertIn(f'set "{variable}={path.replace("winui", "winui-r07-owned")}"',owned)
        self.assertIn('set "R07_VARIANT=normal"',normal)
        self.assertIn('set "R07_VARIANT=owned"',owned)
        restore=next(line for line in rest.splitlines() if "/t:Restore" in line)
        compile_=next(line for line in rest.splitlines() if "/t:Build" in line)
        for call in (restore,compile_):
            self.assertIn("%R07_OWNED_RUNTIME_PROPERTY%",call)
            self.assertIn(r"/p:BaseIntermediateOutputPath=%APP_OBJ%/",call)
        for token in ("/p:OutDir=%APP_OUT%/", "/p:IntDir=%APP_OBJ%/",
                      "/p:GeneratedFilesDir=%APP_OBJ%/Generated Files/"):
            self.assertIn(token,compile_)
        guard=r'python -X utf8 "%ROOT%tools\winui\check_r07_runtime_variant.py" "%APP_OUT%\flyExplorer.exe" "%R07_VARIANT%" --isolate-rejected'
        self.assertIn(guard+"\nif errorlevel 1 exit /b 16",rest)
        self.assertLess(rest.index(compile_),rest.index(guard))
        self.assertLess(rest.index(guard),rest.index('set "DEST=%APP_OUT%"'))
        self.assertIn(r'"%APP_SYMBOLS%\flyExplorer.pdb"',rest)
        gui=(ROOT/"tests/winui/test_owned_r07_restore_runtime_gui.py").read_text(encoding="utf-8-sig")
        self.assertIn('exe = OUT / "winui-r07-owned" / config / "flyExplorer.exe"',gui)
        self.assertNotIn("app_exe(",gui)
        self.assertLess(gui.index("assert exe.is_file()"),gui.index('check_variant(exe, "owned")'))
        self.assertLess(gui.index('check_variant(exe, "owned")'),gui.index("snapshot_legacy_profile()"))

    @staticmethod
    def _synthetic_x64_exe(payload=b"", *, machine=0x8664, flags=0x0002, magic=0x20B):
        import struct

        # Minimal synthetic headers only; never launched as a program.
        image = bytearray(64 + 24 + 112 + 40)
        image[:2] = b"MZ"
        struct.pack_into("<I", image, 0x3C, 64)
        image[64:68] = b"PE\0\0"
        struct.pack_into("<HH", image, 68, machine, 1)
        struct.pack_into("<HHH", image, 84, 112, flags, magic)
        return bytes(image) + payload

    def test_r07_build_marker_guard_rejects_invalid_windows_image(self):
        check = load_module(ROOT/"tools/winui/check_r07_runtime_variant.py", "r07_variant")
        valid = self._synthetic_x64_exe()
        for data in (
            b"MZ not a Windows executable",
            valid[:64] + b"fake" + valid[68:],
            valid[:180],
            valid[:60] + b"\xff\xff\xff\xff" + valid[64:],
            self._synthetic_x64_exe(machine=0xAA64),
            self._synthetic_x64_exe(flags=0x2002),
            self._synthetic_x64_exe(magic=0x10B),
        ):
            with self.subTest(size=len(data), checksum=data[:4]):
                with tempfile.TemporaryDirectory() as raw:
                    exe = Path(raw) / "flyExplorer.exe"
                    exe.write_bytes(data)
                    for variant in ("normal", "owned"):
                        with self.assertRaisesRegex(ValueError, "EXECUTABLE_INVALID"):
                            check.check_variant(exe, variant)

    def test_r07_build_marker_guard_rejects_wrong_or_incomplete_variant(self):
        check=load_module(ROOT/"tools/winui/check_r07_runtime_variant.py","r07_variant")
        with tempfile.TemporaryDirectory(prefix="r07-build-contract-") as raw:
            exe=Path(raw)/"flyExplorer.exe"
            with self.assertRaises(FileNotFoundError):
                check.check_variant(exe,"normal")
            exe.write_bytes(b"not an executable")
            with self.assertRaisesRegex(ValueError,"EXECUTABLE_INVALID"):
                check.check_variant(exe,"normal")
            exe.write_bytes(self._synthetic_x64_exe())
            check.check_variant(exe,"normal")
            with self.assertRaisesRegex(ValueError,"VARIANT_INVALID"):
                check.check_variant(exe,"unexpected")
            with self.assertRaisesRegex(ValueError,"TEST_MARKER_MISSING"):
                check.check_variant(exe,"owned")
            for encoding in ("ascii","utf-16-le"):
                for marker in check.MARKERS:
                    with self.subTest(encoding=encoding,marker=marker):
                        exe.write_bytes(self._synthetic_x64_exe(marker.encode(encoding)))
                        with self.assertRaisesRegex(ValueError,"TEST_MARKER_PRESENT"):
                            check.check_variant(exe,"normal")
                        with self.assertRaisesRegex(ValueError,"TEST_MARKER_MISSING"):
                            check.check_variant(exe,"owned")
                exe.write_bytes(self._synthetic_x64_exe(b"\x00".join(
                    marker.encode(encoding) for marker in check.MARKERS)))
                check.check_variant(exe,"owned")
                with self.assertRaisesRegex(ValueError,"TEST_MARKER_PRESENT"):
                    check.check_variant(exe,"normal")

    def test_rejected_build_isolation_preserves_only_owned_generated_bytes(self):
        check=load_module(ROOT/"tools/winui/check_r07_runtime_variant.py","r07_variant")
        with tempfile.TemporaryDirectory(prefix="r07-isolation-") as raw:
            root=Path(raw)
            for variant,branch in (("normal","winui"),("owned","winui-r07-owned")):
                exe=root/"out"/branch/"Release"/"flyExplorer.exe"
                obj=root/"out"/"obj"/branch/"Release"
                exe.parent.mkdir(parents=True)
                obj.mkdir(parents=True)
                good=self._synthetic_x64_exe(b"" if variant=="normal" else b" ".join(
                    marker.encode("ascii") for marker in check.MARKERS))
                exe.write_bytes(good)
                with patch.object(check,"ROOT",root):
                    self.assertEqual(0,check.main([str(exe),variant,"--isolate-rejected"]))
                    self.assertEqual(good,exe.read_bytes())
                    bad=self._synthetic_x64_exe(check.MARKERS[0].encode("utf-16-le"))
                    for _ in range(2):
                        exe.write_bytes(bad)
                        self.assertEqual(1,check.main([str(exe),variant,"--isolate-rejected"]))
                        self.assertFalse(exe.exists())
                    saved=list(obj.glob("r07-rejected-*/flyExplorer.exe"))
                    self.assertEqual(2,len(saved))
                    self.assertTrue(all(p.read_bytes()==bad for p in saved))

    def test_rejected_build_isolation_refuses_unowned_protected_or_locked_paths(self):
        check=load_module(ROOT/"tools/winui/check_r07_runtime_variant.py","r07_variant")
        with tempfile.TemporaryDirectory(prefix="r07-isolation-") as raw:
            root=Path(raw)
            exe=root/"out"/"winui"/"Release"/"flyExplorer.exe"
            obj=root/"out"/"obj"/"winui"/"Release"
            exe.parent.mkdir(parents=True)
            obj.mkdir(parents=True)
            bad=self._synthetic_x64_exe(check.MARKERS[0].encode("ascii"))
            exe.write_bytes(bad)
            other=root/"personal.exe"
            other.write_bytes(bad)
            with patch.object(check,"ROOT",root):
                self.assertEqual(1,check.main([str(other),"normal","--isolate-rejected"]))
                self.assertEqual(bad,other.read_bytes())
                (obj/".keep").touch()
                self.assertEqual(1,check.main([str(exe),"normal","--isolate-rejected"]))
                self.assertEqual(bad,exe.read_bytes())
                (obj/".keep").unlink()
                original_lstat=Path.lstat
                def reparse(path):
                    info=original_lstat(path)
                    if path==obj:
                        return SimpleNamespace(st_mode=info.st_mode,st_file_attributes=0x400)
                    return info
                with patch.object(Path,"lstat",reparse):
                    self.assertEqual(1,check.main([str(exe),"normal","--isolate-rejected"]))
                self.assertEqual(bad,exe.read_bytes())
                with patch.object(Path,"rename",side_effect=PermissionError("synthetic lock")):
                    self.assertEqual(1,check.main([str(exe),"normal","--isolate-rejected"]))
                self.assertEqual(bad,exe.read_bytes())
                self.assertFalse(list(obj.glob("r07-rejected-*/flyExplorer.exe")))

    def test_packager_fails_closed_on_stale_provenance_before_embedding(self):
        script=PACKAGE.read_text(encoding="utf-8")
        self.assertIn("payload_provenance.verify_snapshot()",script)
        self.assertIn("RUNTIME_MANIFEST_SHA256=",script)
        self.assertLess(
            script.index("payload_provenance.verify_snapshot()"),
            script.index("pairs=collect_payload(args.configuration)"),
        )

    def test_provenance_hash_matches_runtime_and_requires_notice_inventory(self):
        p=provenance_module()
        with tempfile.TemporaryDirectory(prefix="provenance-contract-") as raw:
            root=Path(raw)
            release=root/"release"
            assets=root/"project.assets.json"
            packages=root/"packages"
            notices=root/"notices"
            release.mkdir()
            (release/"flyExplorer.exe").write_bytes(b"product-bytes")
            (release/"runtime.dll").write_bytes(b"nuget-runtime-bytes")
            demo=packages/"demo.package"/"1.2.3"
            demo.mkdir(parents=True)
            (demo/"runtimes"/"win-x64"/"native").mkdir(parents=True)
            (demo/"runtimes"/"win-x64"/"native"/"runtime.dll").write_bytes(
                b"nuget-runtime-bytes")
            sdk=packages/"microsoft.windowsappsdk"/"2.5.1"
            sdk.mkdir(parents=True)
            (sdk/"build.txt").write_text("build only",encoding="utf-8")
            assets.write_text(json.dumps({
                "libraries":{
                    "Demo.Package/1.2.3":{
                        "type":"package","path":"demo.package/1.2.3"},
                    "Microsoft.WindowsAppSDK/2.5.1":{
                        "type":"package","path":"microsoft.windowsappsdk/2.5.1"},
                }
            }),encoding="utf-8")
            for package,version in (
                ("demo.package","1.2.3"),
                ("microsoft.windowsappsdk","2.5.1"),
            ):
                target=notices/package/version
                target.mkdir(parents=True)
                (target/"LICENSE.txt").write_text("license",encoding="utf-8")

            manifest=p.build_manifest(
                release_root=release,
                assets_path=assets,
                packages_root=packages,
                notice_root=notices,
                source_revision="a"*40,
                generated_date="2026-10-05",
            )
            self.assertEqual(2,manifest["runtime_file_count"])
            self.assertEqual(1,manifest["product_generated_file_count"])
            self.assertEqual(1,manifest["nuget_matched_file_count"])
            self.assertEqual(
                [{"package":"demo.package","version":"1.2.3","files":1}],
                manifest["package_match_counts"],
            )
            self.assertEqual(
                {
                    ("demo.package","1.2.3"),
                    ("microsoft.windowsappsdk","2.5.1"),
                },
                {(x["package"],x["version"]) for x in manifest["notice_packages"]},
            )
            rendered=p.render_markdown(manifest)
            self.assertIn("Runtime manifest SHA-256",rendered)
            self.assertIn("PAYLOAD_PROVENANCE.json",rendered)

    def test_generated_payload_manifest_embeds_every_selected_file_once(self):
        m=module()
        owner=ROOT/"logs"/"m27-contract-owned"
        owner.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="payload-generate-",dir=owner) as raw:
            temp=Path(raw)
            source=temp/"source";source.mkdir()
            one=source/"one.bin";one.write_bytes(b"1")
            nested=source/"nested"/"two.dll";nested.parent.mkdir()
            nested.write_bytes(b"22")
            stage=temp/"stage";obj=temp/"obj"
            pairs=[(one,Path("one.bin")),(nested,Path("nested/two.dll"))]
            m.generate_payload(stage,obj,pairs)
            header=(obj/"payload_manifest.h").read_text(encoding="utf-8")
            rc=(obj/"payload.rc").read_text(encoding="utf-8")
            self.assertEqual(1,header.count('L"one.bin"'))
            self.assertEqual(1,header.count('L"nested/two.dll"'))
            self.assertEqual(2,rc.count(" RCDATA "))
            self.assertTrue((stage/"one.bin").is_file())
            self.assertTrue((stage/"nested"/"two.dll").is_file())

    def test_selector_excludes_build_and_source_artifacts(self):
        m=module()
        owner=ROOT/"logs"/"m27-contract-owned"
        owner.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="payload-",dir=owner) as raw:
            temp=Path(raw)
            old_out=m.OUT
            try:
                m.OUT=temp/"out"
                release=m.OUT/"winui"/"Release"
                (release/"Assets").mkdir(parents=True)
                for name in m.REQUIRED_TOP:
                    p=release/name;p.parent.mkdir(parents=True,exist_ok=True)
                    p.write_bytes(b"runtime")
                (release/"Assets"/"icon.png").write_bytes(b"png")
                for i in range(8):
                    (release/f"runtime-{i}.dll").write_bytes(b"runtime")
                diagnostic=m.OUT/"winui-r07-owned"/"Release"
                diagnostic.mkdir(parents=True)
                (diagnostic/"flyExplorer.exe").write_bytes(b"diagnostic-only")
                pairs=m.collect_payload("Release")
                self.assertEqual([release/"flyExplorer.exe"],
                                 [src for src,rel in pairs if rel.as_posix()=="flyExplorer.exe"])
                self.assertFalse(any(src.is_relative_to(diagnostic) for src,_ in pairs))
                rel={p.as_posix() for _,p in pairs}
                self.assertIn("flyExplorer.exe",rel)
                self.assertIn("Assets/icon.png",rel)
                self.assertNotIn("licenses/GPL-3.0.txt",rel)
                self.assertIn("licenses/nuget/microsoft.web.webview2/1.0.3719.77/LICENSE.txt",rel)
                self.assertIn("licenses/nuget/microsoft.web.webview2/1.0.3719.77/NOTICE.txt",rel)
                # A marker-rejected build must not remain selectable by the
                # unchanged production payload collector.
                check=load_module(ROOT/"tools/winui/check_r07_runtime_variant.py","r07_variant")
                exe=release/"flyExplorer.exe"
                obj=m.OUT/"obj"/"winui"/"Release"
                obj.mkdir(parents=True)
                bad=self._synthetic_x64_exe(check.MARKERS[0].encode("ascii"))
                exe.write_bytes(bad)
                with patch.object(check,"ROOT",temp):
                    self.assertEqual(1,check.main([str(exe),"normal","--isolate-rejected"]))
                self.assertFalse(exe.exists())
                with self.assertRaisesRegex(SystemExit,"required runtime file missing"):
                    m.collect_payload("Release")
                self.assertEqual([bad],[p.read_bytes() for p in
                    obj.glob("r07-rejected-*/flyExplorer.exe")])
                exe.write_bytes(b"runtime")
                (release/"debug.pdb").write_bytes(b"debug")
                with self.assertRaises(SystemExit):
                    m.collect_payload("Release")
            finally:
                m.OUT=old_out


if __name__=="__main__":
    unittest.main()
