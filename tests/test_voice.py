"""Test phần giọng đọc: câu chào, kiểm tên, xếp lịch lời chúc (cần Pillow vì import render_batch)."""
import unittest

try:
    import make_voice_batch as mv
    import render_batch as rb
except ImportError:  # chưa cài Pillow
    mv = rb = None

import common as c


@unittest.skipIf(mv is None, "cần Pillow")
class TestGreeting(unittest.TestCase):
    def test_variants_have_punctuation_and_name(self):
        v = mv.greeting_variants("Cô", "ngọc hương")
        self.assertEqual(v[0], "Gửi cô Ngọc Hương,")
        self.assertTrue(all("Ngọc Hương" in x for x in v))
        self.assertEqual(len(set(v)), len(v))

    def test_doc_la_replaces_name_in_speech(self):
        self.assertIn("Khuê", mv.greeting_variants("em", "Khue", "Khuê")[0])

    def test_heard_name(self):
        self.assertTrue(mv.heard_name("Chúc mừng năm mới, chị Lan!", "chị", "Lan"))
        self.assertTrue(mv.heard_name("Cô Ngọc Hương ơi, chúc mừng năm mới!", "cô", "Ngọc Hương"))
        self.assertFalse(mv.heard_name("Chúc mừng năm mới.", "chị", "Lan"))
        self.assertFalse(mv.heard_name("Chúc mừng năm mới anh Đúc", "anh", "Đức"))

    def test_wish_variants_differ_only_in_punctuation(self):
        v = mv.wish_variants("Vạn sự như ý, tiền vào như nước")
        self.assertEqual(v, ["Vạn sự như ý, tiền vào như nước.", "Vạn sự như ý, tiền vào như nước!",
                             "Vạn sự như ý, tiền vào như nước"])
        self.assertTrue(all(mv.words(x) == mv.words(v[0]) for x in v))

    def test_heard_exact(self):
        self.assertTrue(mv.heard_exact("Năm mới An Khang Thịnh Vượng!", "Năm mới an khang, thịnh vượng."))
        self.assertFalse(mv.heard_exact("Phạn sự như ý, tiền vào như nước.", "Vạn sự như ý, tiền vào như nước."))
        self.assertFalse(mv.heard_exact("Cảm ơn chị chị đã đồng hành cùng em.", "Cảm ơn chị đã đồng hành cùng em."))

    def test_wish_text_adds_period(self):
        self.assertEqual(mv.wish_text("Vạn sự như ý"), "Vạn sự như ý.")
        self.assertEqual(mv.wish_text("Vạn sự như ý!"), "Vạn sự như ý!")


@unittest.skipIf(rb is None, "cần Pillow")
class TestSchedule(unittest.TestCase):
    def test_lixi_timeline_order(self):
        L = c.LIXI
        self.assertGreaterEqual(L.name[0], c.T_INTRO_OUT[0])   # tên hiện khi thiệp đã gần đầy khung
        self.assertGreater(L.voice, L.name[0])                 # giọng đọc tên sau khi tên hiện
        self.assertEqual(L.caption[0], 0.0)                    # khung đầu có tên (ảnh xem trước Zalo)
        starts, tempo = rb.schedule_wishes([1.8, 1.9, 1.9, 1.7], L, after=4.6)
        self.assertEqual(starts[0], 4.6)
        self.assertLess(tempo, c.MAX_WISH_TEMPO)

    def test_voice_sequence_name_then_opening_then_wishes(self):
        from pathlib import Path
        m = {"names": {"anh|Đức": {"file": "/lib/n.wav", "duration": 1.0, "ok": True}},
             "opening": {"file": "/lib/o.wav", "duration": 1.2},
             "wishes": {"anh": [{"file": "/lib/w1.wav", "duration": 1.8}, {"file": "/lib/w2.wav", "duration": 1.9}]}}
        v = rb.voice_for({"xung_ho": "anh", "ten": "Đức"}, m, Path("/job/audio"), Path("."), c.LIXI)
        self.assertEqual(v.greeting, Path("/lib/n.wav"))          # đường dẫn tuyệt đối vào thư viện
        self.assertAlmostEqual(v.opening[1], c.LIXI.voice + 1.0 + 0.15, places=3)
        self.assertGreaterEqual(v.wishes[0][1], v.opening[1] + 1.2)
        self.assertLess(v.wishes[1][1], v.wishes[0][1] + 1.8 + c.WISH_GAP + 0.01)

    def test_fits_without_speedup(self):
        starts, tempo = rb.schedule_wishes([1.6, 1.7, 1.7, 1.7])
        self.assertEqual(tempo, 1.0)
        self.assertEqual(starts[0], c.T_WISH_VOICE)
        self.assertTrue(all(b > a for a, b in zip(starts, starts[1:])))
        self.assertLess(starts[-1] + 1.7, c.T_WISH[1])

    def test_long_wishes_speed_up_to_fit(self):
        starts, tempo = rb.schedule_wishes([3.0, 3.0, 3.0])
        self.assertGreater(tempo, 1.0)
        self.assertAlmostEqual(starts[-1] + 3.0 / tempo, c.T_WISH[1] - 0.2, places=2)



@unittest.skipIf(rb is None, "cần Pillow")
class TestMusic(unittest.TestCase):
    def test_music_choice(self):
        from pathlib import Path
        self.assertIsNone(rb.music_path({"music": "none"}, Path(".")))
        if rb.DEFAULT_MUSIC.is_file():
            self.assertEqual(rb.music_path({}, Path(".")), rb.DEFAULT_MUSIC)
        with self.assertRaises(SystemExit):
            rb.music_path({"music": "khong_co.mp3"}, Path("."))

    def test_music_is_ducked_under_voice_and_track_is_full_length(self):
        from pathlib import Path
        v = rb.Voice(greeting=None, wishes=[])
        _, chains = rb.audio_filters(v, 1, c.LIXI, Path("nhac.mp3"), -5)
        graph = ";".join(chains)
        self.assertIn("sidechaincompress", graph)
        self.assertIn("volume=-5dB", graph)
        self.assertIn(f"atrim=0:{c.DURATION}[a]", graph)
        self.assertNotIn("loudnorm", graph)  # loudnorm trong graph làm lệch adelay → track ngắn

    def test_music_start_seeks_into_file(self):
        from pathlib import Path
        inputs, chains = rb.audio_filters(rb.Voice(), 1, c.LIXI, Path("bai.mp3"), -5, None, 2.0)
        i = inputs.index(str(Path("bai.mp3")))
        self.assertEqual(inputs[i - 3:i - 1], ["-ss", "2"])
        self.assertIn("afade=t=in", ";".join(chains))
        inputs, _ = rb.audio_filters(rb.Voice(), 1, c.LIXI, Path("bai.mp3"), -5)
        self.assertNotIn("-ss", inputs)

    def test_firework_burst_lands_on_flap_open(self):
        from pathlib import Path
        from tools import make_sfx
        self.assertEqual(rb.SFX_BURST_AT, make_sfx.BURST_AT)
        if rb.DEFAULT_SFX.is_file():
            path, start, _ = rb.sfx_for({}, Path("."), rb.load_theme("canva_do"))
            self.assertAlmostEqual(start + rb.SFX_BURST_AT, c.T_POPS[0])
            self.assertIsNone(rb.sfx_for({"sfx": "none"}, Path("."), rb.load_theme("canva_do")))
        _, chains = rb.audio_filters(rb.Voice(), 1, c.LIXI, Path("m.mp3"), -5, (Path("fx.mp3"), 0.1, -4))
        self.assertTrue(";".join(chains).endswith(f"atrim=0:{c.DURATION}[a]"))


if __name__ == "__main__":
    unittest.main()
