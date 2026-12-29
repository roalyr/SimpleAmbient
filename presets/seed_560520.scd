// Random Space Preset — seed: 560520 | mood: cathedral | key: D# natural_minor | bpm: 75
// Mood: Celestial choir & organ/brass harmonies (56-76 BPM, wide resonant halls)
// Structure — chords: minor_i_VI_VII (\brass, low_warm, medium_drift) | pattern: binary_orbit (\marimba) | blocks: fifth_ascent | arc: radiant_plateau
// Scale MIDI (D# natural_minor): 63(D#) 65(F) 66(F#) 68(G#) 70(A#) 71(B) 73(C#) | root: 77.78 Hz
// Texture Master Vol: 100%

~space.value(size: 0.87, damp: 0.30, mix: 0.59, width: 1.06);
~bpm.value(75);
~blocks.value(semis: [0, 0, 7, 5], motifOcts: [0, 0, 0, 0], blockBeats: 36, shiftLayers: true);
~arc.value(energy: [0.76, 0.92, 1.00, 0.88], glide: 22.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~void.value(freq: 38.89, warmth: 0.49, level: 0.10);
// ~abyss.value(freq: 77.78, metal: 0.40, depth: 0.32, level: 0.08);
// ~pulse.value(freq: 77.78, rate: 0.08, depth: 0.40, level: 0.07);
// ~nebula.value(freq: 155.56, drift: 0.30, brightness: 0.62, level: 0.05);
~choir.value(freq: 155.56, vowel: 0.60, drift: 0.22, level: 0.10);
~solarWind.value(tone: 0.32, gust: 0.46, level: 0.05);
// ~comet.value(freq: 155.56, speed: 0.22, tail: 0.80, level: 0.05);
// ~shimmer.value(freq: 311.13, density: 0.53, level: 0.05);
// ~ice.value(freq: 622.25, frost: 0.55, drift: 0.27, level: 0.05);
// ~pulsar.value(freq: 311.13, rate: 0.31, decay: 0.52, level: 0.06);

// --- Harmony & Motif ---
~chords.value(
    progression: [[51, 54, 58], [51, 54, 59], [49, 56, 63]],
    durs: [6.0, 6.0, 6.0],
    level: 0.09, tone: 0.41, attack: 2.1, release: 3.3, followBass: true, voice: \brass
);
~motif.value(
    notes: [63, 73, 63, 75, 63, 70, 66, Rest()],
    durs: [0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75],
    voice: \marimba, release: 1.8, level: 0.12, tone: 0.52, panSpread: 0.67, followChords: true
);
