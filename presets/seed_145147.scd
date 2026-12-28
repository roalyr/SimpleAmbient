// Random Space Preset — seed: 145147 | mood: cathedral | key: G dorian | bpm: 56
// Mood: Celestial choir & organ/brass harmonies (56-76 BPM, wide resonant halls)
// Structure — chords: off (dorian_i_IV_pendulum ready below) | pattern: horizon_echo (\flute) | blocks: stepwise_drift | arc: bloom_valley
// Scale MIDI (G dorian): 67(G) 69(A) 70(A#) 72(C) 74(D) 76(E) 77(F) | root: 98.00 Hz
// Replay: ./random.sh 145147   | Save: ./random.sh 145147 --save   | Edit: ./random.sh 145147 --edit

~space.value(size: 0.87, damp: 0.32, mix: 0.72, width: 1.19);
~bpm.value(56);
~blocks.value(semis: [0, -2, -5, 0], motifOcts: [0, 0, 0, -12], blockBeats: 24, shiftLayers: true);
~arc.value(energy: [0.74, 1.00, 0.42, 0.84], glide: 6.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~void.value(freq: 49.00, warmth: 0.33, level: 0.25);
~nebula.value(freq: 196.00, drift: 0.56, brightness: 0.56, level: 0.23);
~ice.value(freq: 392.00, frost: 0.52, drift: 0.48, level: 0.16);
// ~solarWind.value(tone: 0.43, gust: 0.44, level: 0.16);

// --- Harmony & Motif ---
// ~chords.value(
//     progression: [[62, 67, 70], [64, 67, 72]],
//     durs: [8.0, 8.0],
//     level: 0.08, tone: 0.42, attack: 0.02, release: 3.2, followBass: true, voice: \keys
// );
~motif.value(
    notes: [74, 79, Rest(), 77, 74, 70, Rest(), 67, Rest()],
    durs: [1.5, 2.5, 2.0, 1.5, 1.5, 2.5, 2.0, 3.0, 3.5],
    voice: \flute, release: 5.0, level: 0.13, tone: 0.47, panSpread: 0.70, followChords: true
);
