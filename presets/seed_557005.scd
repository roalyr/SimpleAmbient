// Random Space Preset — seed: 557005 | mood: orbital | key: D natural_minor | bpm: 80
// Mood: Rhythmic cosmic sequencer flow (66-94 BPM, crisp space, arps & flowing chords)
// Structure — chords: minor_i_VII_VI_VII (\keys, high_airy, short_flow) | pattern: berlin_pulse (\pluck) | blocks: octave_depth | arc: bloom_valley
// Scale MIDI (D natural_minor): 62(D) 64(E) 65(F) 67(G) 69(A) 70(A#) 72(C) | root: 73.42 Hz
// Replay: ./random.sh 557005   | Save: ./random.sh 557005 --save   | Edit: ./random.sh 557005 --edit

~space.value(size: 0.82, damp: 0.35, mix: 0.53, width: 1.10);
~bpm.value(80);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, -12, -12, 0], blockBeats: 28, shiftLayers: false);
~arc.value(energy: [0.74, 1.00, 0.42, 0.84], glide: 6.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~void.value(freq: 73.42, warmth: 0.29, level: 0.14);
~choir.value(freq: 146.83, vowel: 0.59, drift: 0.45, level: 0.09);
~shimmer.value(freq: 293.66, density: 0.57, level: 0.12);
// ~comet.value(freq: 293.66, speed: 0.15, tail: 0.72, level: 0.08);

// --- Harmony & Motif ---
~chords.value(
    progression: [[62, 69, 76], [60, 67, 76], [58, 65, 74], [60, 67, 74]],
    durs: [3.0, 3.0, 4.0, 4.0],
    level: 0.08, tone: 0.40, attack: 0.03, release: 2.8, followBass: true, voice: \keys
);
~motif.value(
    notes: [62, 69, 65, 69, 62, 67, 72, Rest()],
    durs: [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    voice: \pluck, release: 1.1, level: 0.13, tone: 0.52, panSpread: 0.61, followChords: true
);
