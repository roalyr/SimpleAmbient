// Random Space Preset — seed: 560520 | mood: cathedral | key: D# natural_minor | bpm: 65
// Mood: Celestial choir & organ/brass harmonies (56-76 BPM, wide resonant halls)
// Structure — chords: minor_i_VI_VII (\brass, low_warm, medium_drift) | pattern: rising_arp (\marimba) | blocks: drop_fourth | arc: tidal_swell
// Scale MIDI (D# natural_minor): 63(D#) 65(F) 66(F#) 68(G#) 70(A#) 71(B) 73(C#) | root: 77.78 Hz
// Texture Master Vol: 100%

~space.value(size: 0.87, damp: 0.30, mix: 0.74, width: 1.06);
~bpm.value(65);
~blocks.value(semis: [0, 0, -5, 0], motifOcts: [0, -12, 0, 0], blockBeats: 32, shiftLayers: true);
~arc.value(energy: [0.68, 0.96, 1.00, 0.44], glide: 6.5);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~void.value(freq: 77.78, warmth: 0.25, level: 0.21);
// ~abyss.value(freq: 77.78, metal: 0.40, depth: 0.32, level: 0.18);
// ~pulse.value(freq: 77.78, rate: 0.08, depth: 0.40, level: 0.15);
// ~nebula.value(freq: 155.56, drift: 0.30, brightness: 0.62, level: 0.11);
~choir.value(freq: 155.56, vowel: 0.68, drift: 0.32, level: 0.14);
~solarWind.value(tone: 0.55, gust: 0.50, level: 0.12);
// ~comet.value(freq: 155.56, speed: 0.22, tail: 0.80, level: 0.12);
// ~shimmer.value(freq: 311.13, density: 0.53, level: 0.10);
// ~ice.value(freq: 622.25, frost: 0.55, drift: 0.27, level: 0.10);
// ~pulsar.value(freq: 311.13, rate: 0.31, decay: 0.52, level: 0.13);

// --- Harmony & Motif ---
~chords.value(
    progression: [[51, 54, 58], [51, 54, 59], [49, 53, 56]],
    durs: [4.0, 4.0, 8.0],
    level: 0.09, tone: 0.41, attack: 1.5, release: 2.6, followBass: true, voice: \brass
);
~motif.value(
    notes: [63, 66, 70, 75, 70, 66, 63, Rest()],
    durs: [0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75],
    voice: \marimba, release: 2.1, level: 0.12, tone: 0.52, panSpread: 0.67, followChords: true
);
