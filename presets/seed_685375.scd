// Random Space Preset — seed: 685375 | mood: drift | key: F mixolydian | bpm: 59
// Mood: Slow meditative cosmic drift (54-70 BPM, lush space, deep pads & sparse motifs)
// Structure — chords: mixo_I_IV_vi_VII (\keys, low_warm, medium_drift) | pattern: suspended_dawn (\flute) | blocks: octave_depth | arc: deep_emergence
// Scale MIDI (F mixolydian): 65(F) 67(G) 69(A) 70(A#) 72(C) 74(D) 75(D#) | root: 87.31 Hz
// Replay: ./random.sh 685375   | Save: ./random.sh 685375 --save   | Edit: ./random.sh 685375 --edit

~space.value(size: 0.89, damp: 0.21, mix: 0.72, width: 1.09);
~bpm.value(59);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, -12, -12, 0], blockBeats: 24, shiftLayers: false);
~arc.value(energy: [0.52, 0.80, 1.00, 0.44], glide: 8.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~abyss.value(freq: 87.31, metal: 0.37, depth: 0.32, level: 0.10);
~nebula.value(freq: 174.61, drift: 0.33, brightness: 0.33, level: 0.09);
~solarWind.value(tone: 0.58, gust: 0.23, level: 0.07);
~pulsar.value(freq: 698.46, rate: 0.53, decay: 0.58, level: 0.07);

// --- Harmony & Motif ---
~chords.value(
    progression: [[57, 60, 65], [58, 62, 65], [57, 62, 65], [58, 63, 67]],
    durs: [4.0, 4.0, 8.0, 8.0],
    level: 0.07, tone: 0.55, attack: 0.03, release: 3.2, followBass: true, voice: \keys
);
~motif.value(
    notes: [65, 67, 72, Rest(), 72, 67, 65, Rest()],
    durs: [1.5, 1.5, 3.0, 2.0, 1.5, 1.5, 3.0, 2.0],
    voice: \flute, release: 4.3, level: 0.11, tone: 0.61, panSpread: 0.43, followChords: true
);
