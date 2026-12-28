// Random Space Preset — seed: 863934 | mood: monolith | key: A# phrygian | bpm: 50
// Mood: Monumental dark-cinematic space drone (44-62 BPM, low harmonies & slow swells)
// Structure — chords: phryg_i_bVI_bVII (\swell, low_warm, medium_drift) | pattern: call_and_response (\brass) | blocks: steady_horizon | arc: deep_emergence
// Scale MIDI (A# phrygian): 70(A#) 71(B) 73(C#) 75(D#) 77(F) 78(F#) 80(G#) | root: 58.27 Hz
// Replay: ./random.sh 863934 --motif-variant 2   | Save: ./random.sh 863934 --motif-variant 2 --save   | Edit: ./random.sh 863934 --motif-variant 2 --edit

~space.value(size: 0.89, damp: 0.62, mix: 0.72, width: 1.18);
~bpm.value(50);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, 0, -12, 0], blockBeats: 16, shiftLayers: false);
~arc.value(energy: [0.52, 0.80, 1.00, 0.44], glide: 8.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~abyss.value(freq: 58.27, metal: 0.54, depth: 0.54, level: 0.23);
~choir.value(freq: 116.54, vowel: 0.09, drift: 0.39, level: 0.18);
~comet.value(freq: 116.54, speed: 0.08, tail: 0.67, level: 0.16);
// ~pulsar.value(freq: 233.08, rate: 0.12, decay: 0.90, level: 0.16);

// --- Harmony & Motif ---
~chords.value(
    progression: [[58, 61, 65], [58, 61, 66], [56, 59, 63]],
    durs: [4.0, 4.0, 8.0],
    level: 0.07, tone: 0.18, attack: 2.1, release: 3.3, followBass: false, voice: \swell
);
~motif.value(
    notes: [70, 73, 77, Rest(), 80, 77, 73, Rest()],
    durs: [1.5, 1.5, 2.5, 2.5, 1.5, 1.5, 2.5, 2.5],
    voice: \brass, release: 5.0, level: 0.10, tone: 0.31, panSpread: 0.55, followChords: true
);
