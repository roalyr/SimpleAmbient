// Random Space Preset — seed: 927158 | mood: drift | key: C natural_minor | bpm: 64
// Mood: Slow meditative cosmic drift (54-70 BPM, lush space, deep pads & sparse motifs)
// Structure — chords: minor_i_III_iv_v (\keys, mid_open, short_flow) | pattern: starlight_lantern (\pluck) | blocks: octave_depth | arc: horizon_tide
// Scale MIDI (C natural_minor): 60(C) 62(D) 63(D#) 65(F) 67(G) 68(G#) 70(A#) | root: 65.41 Hz
// Replay: ./random.sh 927158   | Save: ./random.sh 927158 --save   | Edit: ./random.sh 927158 --edit

~space.value(size: 0.92, damp: 0.21, mix: 0.70, width: 1.16);
~bpm.value(64);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, -12, -12, 0], blockBeats: 24, shiftLayers: false);
~arc.value(energy: [0.70, 0.88, 0.44, 1.00], glide: 6.5);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~pulse.value(freq: 65.41, rate: 0.07, depth: 0.52, level: 0.13);
~nebula.value(freq: 130.81, drift: 0.50, brightness: 0.51, level: 0.10);
~solarWind.value(tone: 0.61, gust: 0.35, level: 0.09);
~pulsar.value(freq: 261.63, rate: 0.26, decay: 0.45, level: 0.11);

// --- Harmony & Motif ---
~chords.value(
    progression: [[55, 60, 63], [55, 58, 63], [56, 60, 65], [55, 62, 70]],
    durs: [2.0, 2.0, 4.0, 4.0],
    level: 0.09, tone: 0.45, attack: 0.02, release: 2.3, followBass: true, voice: \keys
);
~motif.value(
    notes: [72, 67, Rest(), 63, 67, 60, Rest()],
    durs: [2.0, 2.5, 2.5, 1.5, 2.0, 3.0, 2.5],
    voice: \pluck, release: 3.8, level: 0.12, tone: 0.35, panSpread: 0.55, followChords: true
);
