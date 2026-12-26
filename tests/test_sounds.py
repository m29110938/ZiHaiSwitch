import json
import unittest
import zipfile

import numpy as np

import library
import sampler
import soundbank as sg
import soundpack
import wavio
from tests.base import SandboxCase, click, typing


class WavTest(SandboxCase):
    def test_roundtrip(self):
        x = click()
        for pcm16, tol in ((False, 0), (True, 1e-4)):
            sr, y = wavio.parse_wav(wavio.wav_bytes(48000, x, pcm16))
            self.assertEqual(sr, 48000)
            np.testing.assert_allclose(y, x, atol=tol)

    def test_rejects_garbage(self):
        good = wavio.wav_bytes(48000, click())
        for data in (b"", b"RIFF", good[:20], b"x" * 100):
            with self.assertRaises(ValueError):
                wavio.parse_wav(data)


class LibraryTest(SandboxCase):
    def test_config_roundtrip_and_repair(self):
        sampler.load_profiles()
        cfg = library.load_config()
        self.assertEqual(cfg["profile"], "rec:brown")
        cfg["volume"] = 35
        library.save_config(cfg)
        self.assertEqual(library.load_config()["volume"], 35)
        library.CONFIG_PATH.write_text(json.dumps({"volume": 999, "profile": "rec:gone", "keys": 3, "x": 1}))
        cfg = library.load_config()
        self.assertEqual((cfg["volume"], cfg["keys"], "x" in cfg), (100, {}, False))
        self.assertIn(cfg["profile"], sg.PROFILES)
        library.CONFIG_PATH.write_text("{broken")
        self.assertEqual(library.load_config()["volume"], 65)

    def test_import_rename_delete(self):
        src = self.dir / "123__me__cat-meow.wav"
        wavio.write_wav(src, 44100, np.concatenate([np.zeros(9000, np.float32), click()]))
        sid = library.import_sound(src)
        lib = library.SoundLibrary()
        self.assertEqual(lib.display_name(sid), "cat meow")
        s = lib.samples(sid, False)[0]
        self.assertAlmostEqual(float(np.abs(s).max()), library.IMPORT_PEAK, places=3)
        self.assertLess(len(s), 4000, "開頭靜音要裁掉")
        cfg = {"profile": sid, "keys": {"1": {"down": sid}, "2": {"down": "none"}}}
        library.delete_user_sound(sid)
        library.forget_sound(cfg, sid)
        self.assertNotEqual(cfg["profile"], sid)
        self.assertEqual(cfg["keys"], {"2": {"down": "none"}})
        self.assertFalse(list(library.SOUND_DIR.glob("*.wav")))


class SamplerTest(SandboxCase):
    def test_bundled_profiles_are_complete(self):
        self.assertEqual(sampler.load_profiles(), 5)
        for sid in sg.PROFILES:
            for kind in sampler.ALL_KINDS[:10]:
                self.assertTrue(sg.get_bank(sid)[kind], (sid, kind))

    def test_slice_create_edit_delete(self):
        x = typing()
        events = sampler.analyze(x)
        self.assertGreaterEqual(len(events), 20)
        self.assertTrue({"normal", "normal_up"} <= {e["role"] for e in events})
        sid = sampler.save_user_profile("我的", x, events, "/a/b.wav")
        sampler.load_profiles()
        self.assertEqual(sampler.user_profiles(), [(sid, "我的")])
        _, again, source = sampler.load_edit(sid)
        self.assertEqual((len(again), source), (len(events), "b.wav"))
        self.assertEqual(sampler.save_user_profile("新", x, again, source, sid=sid), sid)
        sampler.delete_user_profile(sid)
        self.assertNotIn(sid, sg.PROFILES)

    def test_silence_has_no_events(self):
        self.assertEqual(sampler.analyze(np.zeros(48000, np.float32)), [])


class SoundPackTest(SandboxCase):
    def setUp(self):
        super().setUp()
        self.pack = self.dir / "a.zihaisound"

    def make_profile(self):
        x = typing()
        sid = sampler.save_user_profile("外婆的打字機", x, sampler.analyze(x), "x.wav")
        sampler.load_profiles()
        return sid

    def write(self, entries, meta=None):
        with zipfile.ZipFile(self.pack, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("pack.json", json.dumps(meta or {"format": 1, "type": "sound", "label": "x"}))
            for n, d in entries.items():
                z.writestr(n, d)

    def assert_rejected(self):
        before = sorted(p for p in self.dir.rglob("*") if p != self.pack)
        with self.assertRaises(soundpack.PackError):
            soundpack.import_pack(self.pack)
        self.assertEqual(before, sorted(p for p in self.dir.rglob("*") if p != self.pack), "失敗不能留下檔案")

    def test_profile_roundtrip(self):
        sid = self.make_profile()
        soundpack.export_pack(sid, "外婆的打字機", self.pack)
        names = zipfile.ZipFile(self.pack).namelist()
        self.assertFalse([n for n in names if "source" in n or "edit" in n], "不能包含原始錄音")
        new = soundpack.import_pack(self.pack)
        sampler.load_profiles()
        self.assertNotEqual(new, sid)
        self.assertEqual(sg.PROFILES[new], "外婆的打字機")
        a, b = sg.get_bank(sid), sg.get_bank(new)
        self.assertEqual({k: len(v) for k, v in a.items()}, {k: len(v) for k, v in b.items()})
        for k in a:
            for s, t in zip(a[k], b[k]):
                np.testing.assert_allclose(s, t, atol=1e-4)
        self.assertIn(new, dict(sampler.user_profiles()), "匯入後要能改名、刪除")

    def test_single_sound_roundtrip(self):
        sid = library.add_sound(click(), "喵", "喵")
        lib = library.SoundLibrary()
        self.assertEqual(soundpack.exportable(lib), [(sid, "喵")])
        soundpack.export_pack(sid, "喵", self.pack)
        new = soundpack.import_pack(self.pack)
        lib.reload_user()
        self.assertNotEqual(new, sid)
        self.assertEqual(lib.display_name(new), "喵")

    def test_rejects_bad_files(self):
        ok = wavio.wav_bytes(48000, click())
        nan = click()
        nan[3] = np.nan
        cases = {
            "no sound": {},
            "wrong rate": {"sound_00.wav": wavio.wav_bytes(44100, click())},
            "too long": {"sound_00.wav": wavio.wav_bytes(48000, np.zeros(48000 * 6, np.float32), True)},
            "empty": {"sound_00.wav": wavio.wav_bytes(48000, np.zeros(0, np.float32))},
            "stereo": {"sound_00.wav": wavio.wav_bytes(48000, np.zeros((100, 2), np.float32))},
            "nan": {"sound_00.wav": wavio.wav_bytes(48000, nan)},
            "not wav": {"sound_00.wav": b"MZ" * 50},
            "zip bomb": {"sound_00.wav": b"\0" * (soundpack.MAX_ENTRY + 1)},
            "too many": {"sound_00.wav": ok, **{f"f{i}": b"" for i in range(soundpack.MAX_ENTRIES)}},
            "traversal only": {"../sound_00.wav": ok},
        }
        for name, entries in cases.items():
            with self.subTest(name):
                self.write(entries)
                self.assert_rejected()
        for meta in ({"format": 2, "type": "sound"}, {"format": 1, "type": "exe"}, [1],
                     {"format": 1, "type": "profile"}):
            with self.subTest(meta):
                self.write({"sound_00.wav": ok}, meta)
                self.assert_rejected()
        self.pack.write_bytes(b"not a zip")
        self.assert_rejected()

    def test_ignores_extra_entries_and_cleans_label(self):
        self.write({"sound_00.wav": wavio.wav_bytes(48000, click()), "../../evil.sh": b"x", "/etc/x_00.wav": b"x"},
                   {"format": 1, "type": "sound", "label": "../..\n/" + "長" * 100})
        sid = soundpack.import_pack(self.pack)
        files = [p.relative_to(self.dir) for p in self.dir.rglob("*") if p.is_file() and p != self.pack]
        self.assertEqual({p.parts[0] for p in files}, {"sounds"})
        self.assertEqual(len(files), 2)
        label = library.SoundLibrary().display_name(sid)
        self.assertLessEqual(len(label), soundpack.MAX_LABEL)
        self.assertNotIn("\n", label)


if __name__ == "__main__":
    unittest.main()
