import time
import unittest
from unittest import mock

import numpy as np

import audio_engine
from audio_engine import AudioEngine, volume_to_gain


class FakeStream:
    made = []

    def __init__(self, **kw):
        self.callback, self.stopped, self.closed, self.latency = kw["callback"], True, False, 0.005
        FakeStream.made.append(self)

    def start(self):
        self.stopped = False

    def abort(self):
        self.stopped = True

    stop = abort

    def close(self):
        self.closed = True


class AudioEngineTest(unittest.TestCase):
    def setUp(self):
        FakeStream.made = []
        self.device = 10
        for p in (mock.patch.object(audio_engine.sd, "OutputStream", FakeStream),
                  mock.patch.object(audio_engine.sd, "_initialize"),
                  mock.patch.object(audio_engine.sd, "_terminate"),
                  mock.patch.object(audio_engine.coreaudio, "default_output", lambda: self.device)):
            p.start()
            self.addCleanup(p.stop)
        self.e = AudioEngine()
        self.e.start()

    def check(self, beat=True):
        if beat:
            self.e._beats += 1
        self.e.check()
        if self.e._worker:
            self.e._worker.join(2)

    def pull(self, frames=128):
        out = np.zeros((frames, 2), np.float32)
        self.e._callback(out, frames, None, None)
        return out

    def wait(self, cond):
        t = time.time() + 2
        while not cond() and time.time() < t:
            time.sleep(0.005)
        self.assertTrue(cond())

    def go_idle(self):
        self.e._last_play -= audio_engine.IDLE_SECONDS + 1
        self.check()
        self.assertTrue(self.e._paused)

    def test_volume_curve(self):
        self.assertEqual([volume_to_gain(v) for v in (-5, 0, 50, 100, 200)], [0, 0, 0.25, 1, 1])

    def test_mix_is_polyphonic_and_never_clips(self):
        self.e.master = 1.0
        for _ in range(60):
            self.e.play(np.full(300, 0.9, np.float32))
        out = self.pull()
        self.assertLessEqual(np.abs(out).max(), 1.0)
        self.assertGreater(out.max(), 0.9)
        self.assertLessEqual(len(self.e._voices), audio_engine.MAX_VOICES)
        for _ in range(3):
            out = self.pull()
        self.assertEqual(out.max(), 0)

    def test_healthy_stream_is_left_alone(self):
        for _ in range(10):
            self.check()
        self.assertEqual(len(FakeStream.made), 1)

    def test_reopens_when_output_device_changes(self):
        self.device = 20
        self.check()
        self.assertEqual(len(FakeStream.made), 2)
        self.assertTrue(FakeStream.made[0].closed)
        self.assertFalse(self.e.stream.stopped)
        self.check()
        self.assertEqual(len(FakeStream.made), 2)

    def test_reopens_when_callback_stalls(self):
        for _ in range(5):
            self.check(beat=False)
        self.assertEqual(len(FakeStream.made), 2)

    def test_reopens_after_sleep(self):
        self.e._slept -= 60
        self.check()
        self.assertEqual(len(FakeStream.made), 2)

    def test_retries_after_open_failure(self):
        self.device = 20
        with mock.patch.object(self.e, "_open", side_effect=audio_engine.sd.PortAudioError("x")):
            self.check()
        self.assertIsNone(self.e.stream)
        self.e._retry_at = 0
        self.check()
        self.assertFalse(self.e.stream.stopped)

    def test_no_output_device_does_nothing(self):
        self.device = 0
        for _ in range(5):
            self.check(beat=False)
        self.assertEqual(len(FakeStream.made), 1)

    def test_pauses_when_idle_and_resumes_on_key(self):
        self.go_idle()
        self.assertTrue(self.e.stream.stopped)
        for _ in range(6):
            self.check(beat=False)
        self.assertEqual(len(FakeStream.made), 1, "暫停中不能被當成中斷")
        self.e.play(np.ones(100, np.float32))
        self.wait(lambda: not self.e.stream.stopped)
        self.assertGreater(self.pull().max(), 0, "恢復後第一聲不能遺失")

    def test_device_change_while_idle(self):
        self.go_idle()
        self.device = 20
        self.check(beat=False)
        self.assertEqual(len(FakeStream.made), 2)
        self.assertTrue(self.e.stream.stopped)
        self.e.play(np.ones(100, np.float32))
        self.wait(lambda: not self.e.stream.stopped)

    def test_nothing_reopens_after_stop(self):
        self.e.stop()
        self.device = 20
        self.check()
        self.assertEqual(len(FakeStream.made), 1)


if __name__ == "__main__":
    unittest.main()
