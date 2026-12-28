// Random Space Preset — seed: 182257 | mood: cathedral | key: F# natural_minor | bpm: 67
// Mood: Celestial choir & organ/brass harmonies (58-76 BPM, wide resonant halls)
// Structure — chords: minor_i_VI_III_VII (\keys, low_warm, slow_bloom) | pattern: call_and_response (\bell) | blocks: subdominant_wave | arc: bloom_valley
// Scale MIDI (F# natural_minor): 66(F#) 68(G#) 69(A) 71(B) 73(C#) 74(D) 76(E) | root: 92.50 Hz
// Replay: ./random.sh 182257   | Save: ./random.sh 182257 --save   | Edit: ./random.sh 182257 --edit

~space.value(size: 0.86, damp: 0.32, mix: 0.68, width: 1.03);
~bpm.value(67);
~blocks.value(semis: [0, -5, 0, -7], motifOcts: [0, 0, -12, 0], blockBeats: 32, shiftLayers: true);
~arc.value(energy: [0.74, 1.00, 0.42, 0.84], glide: 6.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~void.value(freq: 92.50, warmth: 0.52, level: 0.17);
~nebula.value(freq: 185.00, drift: 0.43, brightness: 0.64, level: 0.13);
~shimmer.value(freq: 369.99, density: 0.33, level: 0.14);
// ~comet.value(freq: 369.99, speed: 0.23, tail: 0.78, level: 0.13);

// --- Harmony & Motif ---
~chords.value(
    progression: [[54, 57, 61], [54, 57, 62], [52, 57, 61], [52, 56, 59]],
    durs: [8.0, 8.0, 8.0, 8.0],
    level: 0.07, tone: 0.59, attack: 0.04, release: 3.2, followBass: true, voice: \keys
);
~motif.value(
    notes: [66, 69, 73, Rest(), 76, 73, 69, Rest()],
    durs: [1.5, 1.5, 2.5, 2.5, 1.5, 1.5, 2.5, 2.5],
    voice: \bell, release: 3.8, level: 0.12, tone: 0.35, panSpread: 0.62, followChords: true
);
