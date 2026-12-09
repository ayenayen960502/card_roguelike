import array
import math
import pygame


class SoundManager:
    """免外部素材的程式即時合成音效管理器。"""

    def __init__(self):
        self.enabled = True
        self.ready = False
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.ready = True
            self._build_sounds()
        except Exception:
            self.ready = False

    def _synth(self, duration, freq_fn, wave="sine", volume=0.28, decay=4.5):
        sr = 22050
        n = max(1, int(sr * duration))
        buf = array.array("h")
        phase = 0.0
        for i in range(n):
            t = i / sr
            p = i / n
            freq = max(30.0, freq_fn(t, p))
            phase += 2.0 * math.pi * freq / sr
            if wave == "sine":
                val = math.sin(phase)
            elif wave == "triangle":
                val = 2.0 * abs(2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0) - 1.0
            elif wave == "square":
                val = 1.0 if math.sin(phase) >= 0 else -1.0
            elif wave == "saw":
                val = 2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0
            else:
                # Pseudo noise mixed with tone
                noise = math.sin(i * 12.9898) * 43758.5453
                noise = (noise - math.floor(noise)) * 2.0 - 1.0
                val = 0.65 * noise + 0.35 * math.sin(phase)
            attack = min(1.0, i / max(1, int(sr * 0.008)))
            env = attack * math.exp(-decay * p)
            sample = int(max(-1.0, min(1.0, val * env * volume)) * 32767)
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _chord(self, freqs, duration=0.35, volume=0.2, decay=3.2):
        sr = 22050
        n = max(1, int(sr * duration))
        buf = array.array("h")
        for i in range(n):
            t = i / sr
            p = i / n
            val = 0.0
            for idx, f in enumerate(freqs):
                # slight arpeggio offset
                start = idx * 0.045
                if t >= start:
                    lt = t - start
                    env_note = math.exp(-decay * (lt / max(0.05, duration)))
                    val += math.sin(2.0 * math.pi * f * lt) * env_note
            val /= max(1, len(freqs))
            attack = min(1.0, i / max(1, int(sr * 0.01)))
            sample = int(max(-1.0, min(1.0, val * attack * volume)) * 32767)
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _build_sounds(self):
        self.sounds["click"] = self._synth(0.06, lambda t, p: 620 + 180 * (1 - p), "triangle", 0.18, 8.0)
        self.sounds["card_play"] = self._synth(0.11, lambda t, p: 380 + 260 * p, "triangle", 0.22, 6.0)
        self.sounds["attack"] = self._synth(0.15, lambda t, p: 280 * (1 - 0.65 * p), "noise", 0.32, 6.5)
        self.sounds["heavy_hit"] = self._synth(0.24, lambda t, p: 170 * (1 - 0.6 * p), "noise", 0.38, 5.0)
        self.sounds["block"] = self._synth(0.18, lambda t, p: 420 + 220 * (1 - p), "triangle", 0.28, 5.5)
        self.sounds["poison"] = self._synth(0.22, lambda t, p: 320 + 90 * math.sin(p * 18), "sine", 0.25, 4.0)
        self.sounds["buff"] = self._chord([440, 554.37, 659.25], 0.32, 0.28, 3.5)
        self.sounds["debuff"] = self._synth(0.22, lambda t, p: 340 - 160 * p, "saw", 0.20, 4.5)
        self.sounds["heal"] = self._chord([523.25, 659.25, 783.99], 0.36, 0.26, 3.2)
        self.sounds["coin"] = self._chord([987.77, 1318.51], 0.24, 0.25, 5.0)
        self.sounds["potion"] = self._synth(0.22, lambda t, p: 480 + 380 * p, "sine", 0.26, 4.2)
        self.sounds["turn_end"] = self._synth(0.16, lambda t, p: 300 - 80 * p, "triangle", 0.22, 5.0)
        self.sounds["upgrade"] = self._chord([440, 554.37, 659.25, 880], 0.45, 0.30, 2.8)
        self.sounds["victory"] = self._chord([523.25, 659.25, 783.99, 1046.5], 0.65, 0.30, 2.2)
        self.sounds["defeat"] = self._chord([293.66, 261.63, 220.0, 174.61], 0.70, 0.28, 2.0)

    def play(self, name):
        if not self.enabled or not self.ready:
            return
        snd = self.sounds.get(name)
        if snd:
            try:
                snd.play()
            except Exception:
                pass

    def toggle(self):
        self.enabled = not self.enabled
        if self.enabled:
            self.play("click")
        return self.enabled


SFX = SoundManager()
