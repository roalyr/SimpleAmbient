// Random Space Preset — seed: 857000 | mood: drift | key: C# phrygian | bpm: 54
// Mood: Slow meditative cosmic drift (50-70 BPM, lush space, deep pads & sparse motifs)
// Structure — chords: phryg_i_bVI_bVII (\glass, high_airy, slow_bloom) | pattern: aurora_ribbon (\flute) | blocks: pendulum_fourth | arc: horizon_tide
// Scale MIDI (C# phrygian): 61(C#) 62(D) 64(E) 66(F#) 68(G#) 69(A) 71(B) | root: 69.30 Hz
// Texture Master Vol: 100%

~space.value(size: 0.91, damp: 0.27, mix: 0.75, width: 1.24);
~bpm.value(54);
~blocks.value(semis: [0, -5, 0, -5], motifOcts: [0, 0, 0, 0], blockBeats: 24, shiftLayers: true);
~arc.value(energy: [0.70, 0.88, 0.44, 1.00], glide: 6.5);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
// ~void.value(freq: 69.30, warmth: 0.41, level: 0.16);
// ~abyss.value(freq: 69.30, metal: 0.34, depth: 0.31, level: 0.19);
~pulse.value(freq: 69.30, rate: 0.14, depth: 0.37, level: 0.17);
// ~nebula.value(freq: 138.59, drift: 0.34, brightness: 0.60, level: 0.14);
// ~choir.value(freq: 138.59, vowel: 0.79, drift: 0.26, level: 0.16);
~solarWind.value(tone: 0.54, gust: 0.19, level: 0.15);
// ~comet.value(freq: 138.59, speed: 0.29, tail: 0.54, level: 0.12);
// ~shimmer.value(freq: 554.37, density: 0.32, level: 0.10);
~ice.value(freq: 554.37, frost: 0.51, drift: 0.55, level: 0.14);
// ~pulsar.value(freq: 554.37, rate: 0.53, decay: 0.71, level: 0.09);

// --- Harmony & Motif ---
~chords.value(
    progression: [[64, 68, 73], [64, 69, 73], [66, 71, 74]],
    durs: [8.0, 8.0, 8.0],
    level: 0.07, tone: 0.41, attack: 2.8, release: 4.8, followBass: true, voice: \glass
);
~motif.value(
    notes: [71, 68, Rest(), 73, 68, Rest(), 64, 61, Rest()],
    durs: [1.5, 2.5, 2.0, 1.5, 2.5, 2.0, 1.5, 3.0, 3.5],
    voice: \flute, release: 5.2, level: 0.14, tone: 0.52, panSpread: 0.41, followChords: false
);
