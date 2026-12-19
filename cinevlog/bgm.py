"""
Procedural Royalty-Free Background Music (BGM) Synthesizers using pure NumPy DSP.
100% MIT-licensed and safe for commercial platforms (Bilibili, YouTube, TikTok) with zero copyright strikes.
"""

import os
import wave
import numpy as np


def generate_upbeat_tropical_house_bgm(
    out_wav: str,
    duration_sec: float = 95.0,
    sr: int = 44100,
    bpm: float = 120.0,
    seed: int = 2026,
) -> str:
    """
    Synthesize an upbeat 120 BPM Tropical House / Travel Vlog BGM:
    - Four-on-the-floor punchy kick on every beat (0.50s @ 120 BPM)
    - Crisp clap/snare on beats 2 & 4
    - Sidechain-pumped stereo synth chords (Fmaj7 -> G6 -> Em7 -> Am7)
    - Off-beat open hi-hat, 16th shaker, and catchy marimba/steel-drum pluck hook
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_wav)) or ".", exist_ok=True)
    n_samples = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False, dtype=np.float32)

    beat_dur = 60.0 / bpm
    bar_dur = beat_dur * 4.0
    eighth_dur = beat_dur * 0.5
    sixteenth_dur = beat_dur * 0.25

    chords = [
        ([349.23, 440.00, 523.25, 659.25], 87.31),   # Fmaj7, Bass F2
        ([392.00, 493.88, 587.33, 659.25], 98.00),   # G6,    Bass G2
        ([329.63, 392.00, 493.88, 587.33], 82.41),   # Em7,   Bass E2
        ([220.00, 261.63, 329.63, 392.00], 110.00),  # Am7,   Bass A2
    ]

    hooks = [
        [523.25, 659.25, 783.99, 659.25, 880.00, 783.99, 659.25, 523.25],
        [587.33, 783.99, 880.00, 783.99, 987.77, 880.00, 783.99, 587.33],
        [493.88, 659.25, 783.99, 659.25, 880.00, 783.99, 659.25, 493.88],
        [523.25, 659.25, 880.00, 783.99, 659.25, 587.33, 523.25, 440.00],
    ]

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    n_bars = int(np.ceil(duration_sec / bar_dur))
    rng = np.random.default_rng(seed)

    for bar in range(n_bars):
        b_start = int(bar * bar_dur * sr)
        b_end = min(n_samples, int((bar + 1) * bar_dur * sr))
        if b_end <= b_start:
            break
        b_len = b_end - b_start
        bt = np.arange(b_len, dtype=np.float32) / sr

        chord_freqs, bass_freq = chords[bar % 4]
        hook_freqs = hooks[bar % 4]

        beat_phase = np.mod(bt, beat_dur) / beat_dur
        sidechain = 0.25 + 0.75 * (1.0 - np.exp(-beat_phase * 5.5))

        # 1. Warm Stereo Pad Chords with Sidechain Pump
        pad_l = np.zeros(b_len, dtype=np.float32)
        pad_r = np.zeros(b_len, dtype=np.float32)
        for idx_f, f in enumerate(chord_freqs):
            detune = 1.002 if idx_f % 2 == 0 else 0.998
            pad_l += 0.16 * np.sin(2 * np.pi * f * bt) + 0.06 * np.sin(2 * np.pi * f * 2.0 * bt)
            pad_r += 0.16 * np.sin(2 * np.pi * (f * detune) * bt) + 0.06 * np.sin(2 * np.pi * (f * 2.0 * detune) * bt)
        left[b_start:b_end] += pad_l * sidechain
        right[b_start:b_end] += pad_r * sidechain

        # 2. Driving Off-beat & Syncopated Sub-Bass
        for step8 in range(8):
            s0 = b_start + int(step8 * eighth_dur * sr)
            s1 = min(n_samples, s0 + int(eighth_dur * 0.88 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                amp = 0.42 if step8 % 2 == 1 else 0.26
                b_env = np.exp(-nt * 8.5) * (1.0 - np.exp(-nt * 90.0))
                bass_sig = amp * (
                    np.sin(2 * np.pi * bass_freq * nt)
                    + 0.35 * np.tanh(2.5 * np.sin(2 * np.pi * bass_freq * 2 * nt))
                ) * b_env
                left[s0:s1] += bass_sig
                right[s0:s1] += bass_sig

        # 3. Tropical Marimba / Steel-Drum Lead Hook
        for step8, mf in enumerate(hook_freqs):
            s0 = b_start + int(step8 * eighth_dur * sr)
            s1 = min(n_samples, s0 + int(eighth_dur * 0.92 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                m_env = np.exp(-nt * 14.0) * (1.0 - np.exp(-nt * 180.0))
                marimba = 0.24 * (
                    np.sin(2 * np.pi * mf * nt)
                    + 0.45 * np.sin(2 * np.pi * (mf * 2.0) * nt) * np.exp(-nt * 25.0)
                    + 0.25 * np.sin(2 * np.pi * (mf * 4.0) * nt) * np.exp(-nt * 45.0)
                ) * m_env
                pan = 0.72 if step8 % 2 == 0 else 0.28
                left[s0:s1] += marimba * pan
                right[s0:s1] += marimba * (1.0 - pan)

        # 4. Four-on-the-Floor Punchy Kick
        for k_idx in range(4):
            s0 = b_start + int(k_idx * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.20 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                freq_sweep = 46.0 + 130.0 * np.exp(-nt * 42.0)
                phase = 2 * np.pi * np.cumsum(freq_sweep) / sr
                click = 0.20 * np.exp(-nt * 180.0) * np.sin(2 * np.pi * 1200.0 * nt)
                kick = 0.62 * np.sin(phase) * np.exp(-nt * 14.0) + click
                left[s0:s1] += kick
                right[s0:s1] += kick

        # 5. Crisp Clap / Snare on beats 2 & 4
        for cl_beat in (1.0, 3.0):
            s0 = b_start + int(cl_beat * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.16 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                noise = rng.normal(0, 1, s1 - s0).astype(np.float32)
                noise_hp = np.diff(noise, prepend=0)
                clap_env = np.exp(-nt * 24.0) * (1.0 + 0.5 * np.sin(2 * np.pi * 110.0 * nt))
                clap = 0.30 * noise_hp * clap_env
                left[s0:s1] += clap * 0.92
                right[s0:s1] += clap * 1.08

        # 6. Off-beat Open Hat & 16th Shaker
        for step16 in range(16):
            s0 = b_start + int(step16 * sixteenth_dur * sr)
            is_offbeat = (step16 % 4 == 2)
            hat_dur = 0.09 if is_offbeat else 0.035
            s1 = min(n_samples, s0 + int(hat_dur * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                h_noise = np.diff(rng.normal(0, 1, s1 - s0).astype(np.float32), prepend=0)
                amp = 0.14 if is_offbeat else 0.045
                decay = 35.0 if is_offbeat else 80.0
                hat = amp * h_noise * np.exp(-nt * decay)
                left[s0:s1] += hat * 0.85
                right[s0:s1] += hat * 1.15

    fade_in = np.minimum(1.0, t / min(0.8, max(0.1, duration_sec * 0.15))).astype(np.float32)
    fade_out = np.minimum(1.0, (duration_sec - t) / min(2.2, max(0.2, duration_sec * 0.2))).astype(np.float32)
    env_master = fade_in * fade_out

    left = np.tanh(left * 1.45) * env_master * 0.94
    right = np.tanh(right * 1.45) * env_master * 0.94

    _write_stereo_wav(out_wav, left, right, sr)
    return out_wav


def generate_lofi_vlog_bgm(
    out_wav: str,
    duration_sec: float = 110.0,
    sr: int = 44100,
    bpm: float = 96.0,
) -> str:
    """
    Synthesize a warm 96 BPM Lo-Fi Chill / Jazz Rhodes Travel Vlog background track:
    - Warm Rhodes electric piano jazz chords (Fmaj7 -> Em7 -> Dm7 -> G7)
    - Smooth sub-bass on root notes
    - Lo-Fi boom-bap drum groove & kalimba pluck melody
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_wav)) or ".", exist_ok=True)
    n_samples = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False, dtype=np.float32)

    beat_dur = 60.0 / bpm
    bar_dur = beat_dur * 4.0

    chords = [
        ([174.61, 220.00, 261.63, 329.63], 87.31),   # Fmaj7
        ([164.81, 196.00, 246.94, 293.66], 82.41),   # Em7
        ([146.83, 174.61, 220.00, 261.63], 73.42),   # Dm7
        ([196.00, 246.94, 293.66, 349.23], 98.00),   # G7
    ]
    melody_notes = [
        [523.25, 659.25, 587.33, 523.25],
        [493.88, 587.33, 523.25, 392.00],
        [440.00, 523.25, 587.33, 659.25],
        [587.33, 493.88, 440.00, 392.00],
    ]

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)
    n_bars = int(np.ceil(duration_sec / bar_dur))

    for bar in range(n_bars):
        b_start = int(bar * bar_dur * sr)
        b_end = min(n_samples, int((bar + 1) * bar_dur * sr))
        if b_end <= b_start:
            break
        b_len = b_end - b_start
        bt = np.arange(b_len, dtype=np.float32) / sr

        chord_freqs, bass_freq = chords[bar % 4]
        mel_freqs = melody_notes[bar % 4]

        env_chord = np.exp(-bt * 1.1) * (1.0 - np.exp(-bt * 45.0))
        trem_l = 0.88 + 0.12 * np.sin(2 * np.pi * 3.2 * bt)
        trem_r = 0.88 + 0.12 * np.cos(2 * np.pi * 3.2 * bt)
        chord_sig = np.zeros(b_len, dtype=np.float32)
        for f in chord_freqs:
            chord_sig += 0.22 * np.sin(2 * np.pi * f * bt)
            chord_sig += 0.05 * np.sin(2 * np.pi * (f * 2.0) * bt) * np.exp(-bt * 3.5)

        left[b_start:b_end] += chord_sig * env_chord * trem_l
        right[b_start:b_end] += chord_sig * env_chord * trem_r

        for b_offset, b_dur_note in ((0.0, beat_dur * 2.2), (beat_dur * 2.5, beat_dur * 1.4)):
            s0 = b_start + int(b_offset * sr)
            s1 = min(n_samples, s0 + int(b_dur_note * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                b_env = np.exp(-nt * 2.5) * (1.0 - np.exp(-nt * 60.0))
                b_wave = 0.32 * (
                    np.sin(2 * np.pi * bass_freq * nt) + 0.25 * np.sin(2 * np.pi * bass_freq * 2 * nt)
                ) * b_env
                left[s0:s1] += b_wave
                right[s0:s1] += b_wave

        for m_idx, mf in enumerate(mel_freqs):
            m_offset = m_idx * beat_dur + (0.5 * beat_dur if m_idx % 2 == 1 else 0.0)
            s0 = b_start + int(m_offset * sr)
            s1 = min(n_samples, s0 + int(beat_dur * 0.9 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                m_env = np.exp(-nt * 6.5) * (1.0 - np.exp(-nt * 120.0))
                pluck = 0.12 * (
                    np.sin(2 * np.pi * mf * nt) + 0.3 * np.sin(2 * np.pi * mf * 3.0 * nt) * np.exp(-nt * 18.0)
                ) * m_env
                pan = 0.65 if m_idx % 2 == 0 else 0.35
                left[s0:s1] += pluck * pan
                right[s0:s1] += pluck * (1.0 - pan)

        for k_beat in (0.0, 1.5, 2.0):
            s0 = b_start + int(k_beat * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.18 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                freq_sweep = 48.0 + 85.0 * np.exp(-nt * 32.0)
                phase = 2 * np.pi * np.cumsum(freq_sweep) / sr
                kick = 0.38 * np.sin(phase) * np.exp(-nt * 16.0)
                left[s0:s1] += kick
                right[s0:s1] += kick

        rng = np.random.default_rng(bar + 42)
        for sn_beat in (1.0, 3.0):
            s0 = b_start + int(sn_beat * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.14 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                noise = rng.normal(0, 1, s1 - s0).astype(np.float32)
                tone = np.sin(2 * np.pi * 185.0 * nt) * np.exp(-nt * 35.0)
                snare = 0.14 * noise * np.exp(-nt * 26.0) + 0.12 * tone
                left[s0:s1] += snare * 0.95
                right[s0:s1] += snare * 1.05

        for hh_idx in range(8):
            s0 = b_start + int(hh_idx * 0.5 * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.05 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                h_noise = np.diff(rng.normal(0, 1, s1 - s0).astype(np.float32), prepend=0)
                amp = 0.045 if hh_idx % 2 == 0 else 0.025
                hh = amp * h_noise * np.exp(-nt * 65.0)
                left[s0:s1] += hh * 0.8
                right[s0:s1] += hh * 1.2

    fade_in = np.minimum(1.0, t / min(1.5, max(0.1, duration_sec * 0.15))).astype(np.float32)
    fade_out = np.minimum(1.0, (duration_sec - t) / min(2.5, max(0.2, duration_sec * 0.2))).astype(np.float32)
    env_master = fade_in * fade_out

    left = np.clip(left * env_master * 0.85, -0.95, 0.95)
    right = np.clip(right * env_master * 0.85, -0.95, 0.95)

    _write_stereo_wav(out_wav, left, right, sr)
    return out_wav


def generate_acoustic_folk_bgm(
    out_wav: str,
    duration_sec: float = 95.0,
    sr: int = 44100,
    bpm: float = 108.0,
    seed: int = 108,
) -> str:
    """
    Synthesize a sunny, breezy 108 BPM Indie Acoustic Guitar / Travel Share Vlog BGM:
    - Strummed & fingerpicked acoustic guitar chords (Cadd9 -> G -> Am7 -> Fmaj7) with realistic string stagger
    - Warm upright bass pulse
    - Delicate glockenspiel / bell travel melody accents
    - Gentle cajon & brush shaker groove that leaves plenty of room for conversation and ambient sound
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_wav)) or ".", exist_ok=True)
    n_samples = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False, dtype=np.float32)

    beat_dur = 60.0 / bpm
    bar_dur = beat_dur * 4.0
    eighth_dur = beat_dur * 0.5

    # Guitar voicings (low-to-high strings) + upright bass root
    chords = [
        ([130.81, 196.00, 261.63, 293.66, 392.00], 65.41),   # Cadd9, Bass C2
        ([98.00, 146.83, 196.00, 293.66, 392.00], 98.00),    # G,     Bass G2
        ([110.00, 164.81, 220.00, 261.63, 392.00], 110.00),  # Am7,   Bass A2
        ([87.31, 130.81, 174.61, 220.00, 329.63], 87.31),    # Fmaj7, Bass F2
    ]
    bell_hooks = [
        [(0.0, 523.25), (1.5, 587.33), (2.5, 659.25), (3.5, 587.33)],
        [(0.0, 587.33), (1.5, 659.25), (2.5, 783.99), (3.0, 659.25)],
        [(0.0, 523.25), (1.5, 659.25), (2.5, 587.33), (3.5, 523.25)],
        [(0.0, 440.00), (1.0, 523.25), (2.0, 587.33), (3.0, 659.25)],
    ]
    # Folk strumming pattern over 8 eighth-note slots: (slot_idx, velocity, direction)
    strum_pattern = [
        (0, 1.00, 1),   # Beat 1: Down
        (2, 0.78, 1),   # Beat 2: Down
        (3, 0.62, -1),  # Beat 2&: Up
        (5, 0.74, -1),  # Beat 3&: Up
        (6, 0.82, 1),   # Beat 4: Down
        (7, 0.58, -1),  # Beat 4&: Up
    ]

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)
    n_bars = int(np.ceil(duration_sec / bar_dur))
    rng = np.random.default_rng(seed)

    def _pluck_note(freq: float, length: int, vel: float, detune: float = 1.0) -> np.ndarray:
        nt = np.arange(length, dtype=np.float32) / sr
        f0 = freq * detune
        attack = 1.0 - np.exp(-nt * 260.0)
        sig = (
            0.58 * np.sin(2 * np.pi * f0 * nt) * np.exp(-nt * 2.6)
            + 0.26 * np.sin(2 * np.pi * (f0 * 2.0) * nt) * np.exp(-nt * 5.2)
            + 0.12 * np.sin(2 * np.pi * (f0 * 3.0) * nt) * np.exp(-nt * 8.5)
            + 0.05 * np.sin(2 * np.pi * (f0 * 4.0) * nt) * np.exp(-nt * 13.0)
        )
        return (vel * sig * attack).astype(np.float32)

    for bar in range(n_bars):
        b_start = int(bar * bar_dur * sr)
        b_end = min(n_samples, int((bar + 1) * bar_dur * sr))
        if b_end <= b_start:
            break

        strings, bass_freq = chords[bar % 4]
        bells = bell_hooks[bar % 4]

        # 1. Double-tracked Acoustic Guitar Strumming
        for slot, vel, direction in strum_pattern:
            ordered_strings = strings if direction > 0 else list(reversed(strings))
            ring_dur = beat_dur * (1.45 if slot in (0, 2, 5) else 0.9)
            for s_i, s_freq in enumerate(ordered_strings):
                stagger = s_i * 0.014
                s0 = b_start + int((slot * eighth_dur + stagger) * sr)
                s1 = min(n_samples, s0 + int(ring_dur * sr))
                if s1 > s0:
                    note_l = _pluck_note(s_freq, s1 - s0, vel * 0.15, detune=0.999)
                    note_r = _pluck_note(s_freq, s1 - s0, vel * 0.15, detune=1.001)
                    left[s0:s1] += note_l * 1.08
                    right[s0:s1] += note_r * 0.94

        # 2. Warm Upright Acoustic Bass (beats 1, 2.5, 3)
        for b_off, b_len_beats, b_amp in ((0.0, 1.4, 0.30), (1.5, 0.45, 0.18), (2.0, 1.8, 0.28)):
            s0 = b_start + int(b_off * beat_dur * sr)
            s1 = min(n_samples, s0 + int(b_len_beats * beat_dur * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                b_env = np.exp(-nt * 2.8) * (1.0 - np.exp(-nt * 75.0))
                bass = b_amp * (
                    np.sin(2 * np.pi * bass_freq * nt)
                    + 0.22 * np.sin(2 * np.pi * (bass_freq * 2.0) * nt) * np.exp(-nt * 5.0)
                ) * b_env
                left[s0:s1] += bass
                right[s0:s1] += bass

        # 3. Delicate Travel Bell / Piano Sparkle Accents
        for beat_off, bf in bells:
            s0 = b_start + int(beat_off * beat_dur * sr)
            s1 = min(n_samples, s0 + int(beat_dur * 1.2 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                bell_env = np.exp(-nt * 5.2) * (1.0 - np.exp(-nt * 180.0))
                bell = 0.085 * (
                    np.sin(2 * np.pi * bf * nt)
                    + 0.22 * np.sin(2 * np.pi * (bf * 2.0) * nt) * np.exp(-nt * 14.0)
                ) * bell_env
                pan = 0.38 if int(beat_off * 2) % 2 == 0 else 0.62
                left[s0:s1] += bell * pan
                right[s0:s1] += bell * (1.0 - pan)

        # 4. Gentle Cajon Low Thump & Soft Rim/Brush on beats 2 & 4
        for k_beat in (0.0, 2.0, 2.5):
            s0 = b_start + int(k_beat * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.15 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                freq_sweep = 56.0 + 68.0 * np.exp(-nt * 36.0)
                phase = 2 * np.pi * np.cumsum(freq_sweep) / sr
                amp = 0.30 if k_beat in (0.0, 2.0) else 0.18
                cajon = amp * np.sin(phase) * np.exp(-nt * 18.0)
                left[s0:s1] += cajon
                right[s0:s1] += cajon

        for sn_beat in (1.0, 3.0):
            s0 = b_start + int(sn_beat * beat_dur * sr)
            s1 = min(n_samples, s0 + int(0.10 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                noise = np.diff(rng.normal(0, 1, s1 - s0).astype(np.float32), prepend=0)
                wood = 0.08 * np.sin(2 * np.pi * 420.0 * nt) * np.exp(-nt * 55.0)
                brush = 0.09 * noise * np.exp(-nt * 34.0) + wood
                left[s0:s1] += brush * 0.92
                right[s0:s1] += brush * 1.08

        # 5. Soft 8th-note Shaker
        for sh_i in range(8):
            s0 = b_start + int(sh_i * eighth_dur * sr)
            s1 = min(n_samples, s0 + int(0.04 * sr))
            if s1 > s0:
                nt = np.arange(s1 - s0, dtype=np.float32) / sr
                sh_noise = np.diff(rng.normal(0, 1, s1 - s0).astype(np.float32), prepend=0)
                amp = 0.032 if sh_i % 2 == 1 else 0.018
                shaker = amp * sh_noise * np.exp(-nt * 75.0)
                left[s0:s1] += shaker * 1.12
                right[s0:s1] += shaker * 0.88

    fade_in = np.minimum(1.0, t / min(1.2, max(0.1, duration_sec * 0.15))).astype(np.float32)
    fade_out = np.minimum(1.0, (duration_sec - t) / min(2.4, max(0.2, duration_sec * 0.2))).astype(np.float32)
    env_master = fade_in * fade_out

    left = np.tanh(left * 1.25) * env_master * 0.90
    right = np.tanh(right * 1.25) * env_master * 0.90

    _write_stereo_wav(out_wav, left, right, sr)
    return out_wav


def _write_stereo_wav(out_wav: str, left: np.ndarray, right: np.ndarray, sr: int) -> None:
    n_samples = len(left)
    stereo = np.empty((n_samples * 2,), dtype=np.int16)
    stereo[0::2] = (left * 32767).astype(np.int16)
    stereo[1::2] = (right * 32767).astype(np.int16)

    with wave.open(out_wav, "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
