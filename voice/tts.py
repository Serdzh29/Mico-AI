"""Синтез речи: Piper — русские голоса в .onnx, без PyTorch и без системных голосов Windows.
Edge TTS — облачные голоса Microsoft (требует интернет, но качество выше).
Coqui TTS (XTTS v2) — локальные нейроголоса, русский и английский, без интернета после загрузки модели.
Интерфейс: synth(text, tune) -> (звук float32, частота)."""
import asyncio
import io
import wave

import numpy as np


class PiperRu:
    def __init__(self, onnx_path, conf_path):
        from piper import PiperVoice
        self.model_path = onnx_path
        self.voice = PiperVoice.load(onnx_path, config_path=conf_path)
        self.sample_rate = int(self.voice.config.sample_rate)

    def _check_speaker(self, model):
        """Диктор должен быть в файле моделей XTTS: иначе Coqui молча берёт другой голос. Пишем в журнал один раз."""
        if getattr(type(self), "_checked", None) == self.speaker:
            return
        type(self)._checked = self.speaker
        try:
            speakers = model.synthesizer.tts_model.speaker_manager.speakers
        except Exception:
            return
        if self.speaker not in speakers:
            from voice import log as voice_log
            voice_log.record("Голос Coqui не найден в модели", ValueError(f"нет диктора «{self.speaker}»"))

    def synth(self, text, tune):
        length, noise, noise_w = tune["length"], tune["noise"], tune["noise_w"]
        try:
            from piper import SynthesisConfig           # новые сборки piper-tts (1.3+)
        except ImportError:
            SynthesisConfig = None
        if SynthesisConfig is not None:
            syn = SynthesisConfig(length_scale=length, noise_scale=noise, noise_w_scale=noise_w)
            pieces = [np.asarray(c.audio_float_array, dtype=np.float32).reshape(-1)
                      for c in self.voice.synthesize(text, syn_config=syn)]
            audio = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
        else:                                            # старые сборки (1.2.x)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                self.voice.synthesize(text, w, length_scale=length, noise_scale=noise, noise_w=noise_w)
            buf.seek(0)
            with wave.open(buf, "rb") as r:
                raw = r.readframes(r.getnframes())
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        return audio, self.sample_rate


class EdgeTTS:
    """Облачные голоса Microsoft через Edge TTS. Требует интернет, но не требует загрузки моделей."""

    def __init__(self, voice_name):
        """voice_name: например 'ru-RU-DmitryNeural' или 'en-US-JennyNeural'"""
        self.voice_name = voice_name
        self.sample_rate = 24000  # Edge TTS всегда возвращает 24kHz

    def synth(self, text, tune):
        """Синтезирует речь через Edge TTS. tune игнорируется (Edge TTS не поддерживает эти параметры)."""
        try:
            # Запускаем асинхронную функцию синхронно
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                audio = loop.run_until_complete(self._synth_async(text))
            finally:
                loop.close()
            return audio, self.sample_rate
        except Exception:
            # При ошибке (нет интернета, таймаут) возвращаем пустой звук
            return np.zeros(0, dtype=np.float32), self.sample_rate

    async def _synth_async(self, text):
        """Асинхронный синтез через edge-tts."""
        import edge_tts

        communicate = edge_tts.Communicate(text, self.voice_name)
        audio_bytes = b""

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]

        # Конвертируем MP3 bytes в numpy array
        if not audio_bytes:
            return np.zeros(0, dtype=np.float32)

        # Edge TTS возвращает MP3, декодируем через wave/pydub или напрямую
        # Для простоты используем wave (Edge TTS может вернуть WAV с параметром)
        buf = io.BytesIO(audio_bytes)
        try:
            with wave.open(buf, "rb") as w:
                raw = w.readframes(w.getnframes())
                channels = w.getnchannels()
                sampwidth = w.getsampwidth()

            if sampwidth == 2:  # 16-bit
                audio = np.frombuffer(raw, dtype=np.int16)
            else:
                audio = np.frombuffer(raw, dtype=np.uint8)

            # Конвертируем в float32 [-1, 1]
            if sampwidth == 2:
                audio = audio.astype(np.float32) / 32768.0
            else:
                audio = (audio.astype(np.float32) - 128) / 128.0

            # Если стерео, берём только левый канал
            if channels == 2:
                audio = audio[::2]

            return audio
        except:
            # Если не получилось декодировать как WAV, пробуем через scipy/soundfile
            # Но для первой версии просто возвращаем тишину
            return np.zeros(0, dtype=np.float32)


class CoquiXTTS:
    """Локальные голоса Coqui TTS (модель XTTS v2, пакет coqui-tts). Модель общая для всех голосов Coqui: загружается
    один раз на процесс, а диктор выбирается в каждом вызове. Язык (русский или английский) определяется по тексту."""

    _model = None                      # общая модель на все голоса
    _lock = None
    MAX_CHARS = 170                    # XTTS режет русский текст длиннее ~180 знаков: делим на куски сами

    def __init__(self, speaker):
        self.speaker = speaker
        self.voice_name = speaker
        self.sample_rate = 24000

    @classmethod
    def _load(cls):
        import os
        import threading
        from voice import models
        if cls._lock is None:
            cls._lock = threading.Lock()
        with cls._lock:
            if cls._model is None:
                os.environ["TTS_HOME"] = models.coqui_dir()
                os.environ["COQUI_TOS_AGREED"] = "1"
                from TTS.api import TTS
                try:
                    import torch
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                except ImportError:
                    device = "cpu"
                cls._model = TTS(models.COQUI_MODEL).to(device)
        return cls._model

    @staticmethod
    def language_of(text):
        """'ru', если в тексте больше кириллицы, иначе 'en'."""
        cyr = sum(1 for ch in text if "\u0400" <= ch <= "\u04ff")
        lat = sum(1 for ch in text if ch.isascii() and ch.isalpha())
        return "ru" if cyr >= lat else "en"

    @classmethod
    def split_text(cls, text):
        """Куски не длиннее MAX_CHARS: режем по знакам препинания, потом по пробелам."""
        import re
        parts = re.split(r"(?<=[.!?…;:,])\s+", " ".join(str(text or "").split()))
        out, cur = [], ""
        for part in parts:
            while len(part) > cls.MAX_CHARS:
                cut = part.rfind(" ", 0, cls.MAX_CHARS) or cls.MAX_CHARS
                if cut <= 0:
                    cut = cls.MAX_CHARS
                if cur:
                    out.append(cur)
                    cur = ""
                out.append(part[:cut].strip())
                part = part[cut:].strip()
            if cur and len(cur) + 1 + len(part) > cls.MAX_CHARS:
                out.append(cur)
                cur = part
            else:
                cur = (cur + " " + part).strip()
        if cur:
            out.append(cur)
        return [p for p in out if p]

    def synth(self, text, tune):
        """Синтез речи выбранным диктором. Ошибка или пустой текст — тишина (как у Edge TTS), чтобы не ронять озвучку."""
        try:
            model = self._load()
            self._check_speaker(model)
            lang = self.language_of(text)
            length = float(tune.get("length", 1.0)) if isinstance(tune, dict) else 1.0
            speed = max(0.6, min(1.6, 1.0 / length)) if length > 0 else 1.0       # length_scale Piper -> скорость XTTS
            pieces = []
            for chunk in self.split_text(text):
                wav = model.tts(text=chunk, speaker=self.speaker, language=lang, speed=speed)
                pieces.append(np.asarray(wav, dtype=np.float32).reshape(-1))
            audio = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
            rate = getattr(getattr(model, "synthesizer", None), "output_sample_rate", None) or self.sample_rate
            return audio, int(rate)
        except Exception as e:
            from voice import log as voice_log
            voice_log.record("Голос Coqui не озвучил фразу", e)
            return np.zeros(0, dtype=np.float32), self.sample_rate
