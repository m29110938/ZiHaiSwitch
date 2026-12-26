"""低延遲音訊引擎：多聲部混音、輸出裝置改變或中斷時自動恢復、閒置時暫停。"""

from __future__ import annotations

import collections
import threading
import time

import numpy as np
import sounddevice as sd

import coreaudio
import soundbank as sg

BLOCKSIZE = 128          # 128 / 48000 ≈ 2.7ms 一個 callback
MAX_VOICES = 24          # 同時發聲上限，超過丟最舊的
IDLE_SECONDS = 30        # 這麼久沒發聲就暫停輸出（輸出中的串流會擋住電腦自動睡眠）


def volume_to_gain(percent: int) -> float:
    """0～100% → 線性增益。平方曲線讓滑桿的聽感比較均勻。"""
    p = min(100, max(0, percent)) / 100.0
    return p * p


def _sleep_seconds() -> float:
    """開機以來累計的睡眠秒數（含睡眠的時鐘 − 不含睡眠的時鐘）；變大代表剛喚醒。"""
    return time.clock_gettime(time.CLOCK_MONOTONIC) - time.clock_gettime(time.CLOCK_UPTIME_RAW)


class AudioEngine:
    """sounddevice 低延遲輸出 + 自製多聲部混音器（polyphony，不互相截斷）。"""

    def __init__(self, samplerate: int = sg.SAMPLE_RATE, blocksize: int = BLOCKSIZE):
        # 執行緒安全的 append/popleft；設上限，串流中斷時不會無限堆積
        self._pending: collections.deque = collections.deque(maxlen=MAX_VOICES * 2)
        self._voices: list[list] = []                            # [sample, pos, gain]
        self.master = volume_to_gain(65)
        self._samplerate, self._blocksize = samplerate, blocksize
        self._lock = threading.Lock()   # 開關串流用（audio callback 不碰）
        self._closed = False
        self._beats = 0                 # callback 次數，用來判斷串流是否還活著
        self._seen_beats = -1
        self._stalled = 0
        self._slept = _sleep_seconds()
        self._retry_at = 0.0
        self._worker = None
        self._paused = False            # 閒置暫停中；play() 會立刻恢復
        self._last_play = time.monotonic()
        self._device = coreaudio.default_output()
        self.stream = self._open()

    def _open(self) -> sd.OutputStream:
        return sd.OutputStream(
            samplerate=self._samplerate,
            blocksize=self._blocksize,
            channels=2,
            dtype="float32",
            latency="low",
            callback=self._callback,
        )

    def start(self) -> None:
        self.stream.start()

    def stop(self) -> None:
        self._closed = True
        if not self._lock.acquire(timeout=2):  # 正在重開且卡住：不等了，直接讓程式結束
            return
        try:
            if self.stream is not None:
                self.stream.stop()
                self.stream.close()
                self.stream = None
        finally:
            self._lock.release()

    # ------------------------------------------------ 自動恢復
    def check(self) -> None:
        """定期呼叫（0.5 秒）。串流開啟後就綁定當時的裝置，所以換輸出裝置、睡眠喚醒、
        或 callback 停止時要重開，否則會一直沒聲音到重新啟動程式。"""
        if self._closed or (self._worker is not None and self._worker.is_alive()):
            return
        slept = _sleep_seconds()
        woke = slept - self._slept > 1
        self._slept = slept
        beats = self._beats
        self._stalled = self._stalled + 1 if beats == self._seen_beats and not self._paused else 0
        self._seen_beats = beats
        if woke:
            self._retry_at = 0.0
        device = coreaudio.default_output()
        if not device or time.monotonic() < self._retry_at:
            return
        if woke or device != self._device or self._stalled >= 3 or self.stream is None:
            job = self._reopen
        elif not self._paused and time.monotonic() - self._last_play > IDLE_SECONDS:
            job = self._pause
        else:
            return
        self._worker = threading.Thread(target=job, name="AudioWorker", daemon=True)
        self._worker.start()

    def _pause(self) -> None:
        with self._lock:
            if self._closed or self.stream is None:
                return
            # 先立旗標再確認時間：play() 是先記時間再看旗標，兩邊不會同時漏掉
            self._paused = True
            if time.monotonic() - self._last_play <= IDLE_SECONDS:
                self._paused = False
                return
            try:
                self.stream.abort()
            except sd.PortAudioError:
                pass

    def _resume(self) -> None:
        with self._lock:
            if self._closed:
                return
            stream = self.stream
            if stream is not None and coreaudio.default_output() == self._device:
                try:
                    if stream.stopped:
                        stream.start()
                    return
                except sd.PortAudioError:
                    pass
        self._reopen()

    def _reopen(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._stalled = 0
            self._retry_at = time.monotonic() + 2  # 失敗或仍沒動靜時，最快 2 秒後再試
            old, self.stream = self.stream, None
            if old is not None:
                try:
                    old.abort()
                    old.close()
                except sd.PortAudioError:
                    pass  # 裝置已經不在
            # 先記裝置再初始化：中間若又換了，下一次 check 會發現不同再重開
            self._device = coreaudio.default_output()
            if time.monotonic() - self._last_play > 0.5 or len(self._pending) > 4:
                self._pending.clear()  # 中斷期間累積的聲音不要一次爆出來
            self._voices = []
            try:
                if sd._initialized:
                    sd._terminate()  # PortAudio 只在初始化時讀裝置清單，重新初始化才看得到新裝置
                sd._initialize()
                self.stream = self._open()
                if not self._paused:  # 閒置中只先備好，等下一個按鍵再開始
                    self.stream.start()
            except sd.PortAudioError:
                pass  # callback 沒動，check 之後會再試

    @property
    def output_latency_ms(self) -> float:
        stream = self.stream
        return stream.latency * 1000 if stream is not None else 0.0

    def play(self, sample: np.ndarray, gain: float = 1.0, pitch: float = 1.0) -> None:
        if pitch != 1.0:
            # 線性內插重取樣：pitch>1 變高變短。短樣本（數千點）約數十 µs
            n = int(len(sample) / pitch)
            sample = np.interp(np.arange(n) * pitch, np.arange(len(sample)), sample).astype(np.float32)
        self._last_play = time.monotonic()
        self._pending.append([sample, 0, gain])
        if self._paused:  # 約 10ms 恢復；放背景做，不卡住按鍵監聽
            self._paused = False
            threading.Thread(target=self._resume, name="AudioResume", daemon=True).start()

    def _callback(self, outdata, frames, time_info, status) -> None:
        self._beats += 1
        while self._pending:
            self._voices.append(self._pending.popleft())
        if len(self._voices) > MAX_VOICES:
            del self._voices[: len(self._voices) - MAX_VOICES]
        if not self._voices:
            outdata.fill(0)
            return
        mix = np.zeros(frames, dtype=np.float32)
        alive = []
        for v in self._voices:
            sample, pos, gain = v
            chunk = sample[pos : pos + frames]
            mix[: len(chunk)] += chunk * gain
            v[1] = pos + frames
            if v[1] < len(sample):
                alive.append(v)
        self._voices = alive
        mix *= self.master
        np.tanh(mix, out=mix)  # 軟削波，連打疊加也不爆音
        outdata[:, 0] = mix
        outdata[:, 1] = mix
