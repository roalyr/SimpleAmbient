// Random Space Preset — seed: 562914 | mood: orbital | key: D# dorian | bpm: 69
// Structure — chords: dorian_i_III_VII_IV | pattern: stardust_cascade | blocks: octave_depth | arc: horizon_tide
// Scale MIDI (D# dorian): 63(D#) 65(F) 66(F#) 68(G#) 70(A#) 72(C) 73(C#) | root: 77.78 Hz
// Replay: ./random.sh 562914   | Save: ./random.sh 562914 --save   | Edit: ./random.sh 562914 --edit

~space.value(size: 0.82, damp: 0.41, mix: 0.54, width: 1.17);
~bpm.value(69);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, -12, -12, 0], blockBeats: 24, shiftLayers: false);
~arc.value(energy: [0.70, 0.88, 0.44, 1.00], glide: 6.5);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~pulse.value(freq: 77.78, rate: 0.13, depth: 0.44, level: 0.16);
~nebula.value(freq: 155.56, drift: 0.40, brightness: 0.52, level: 0.10);
~pulsar.value(freq: 622.25, rate: 0.24, decay: 0.41, level: 0.09);
// ~solarWind.value(tone: 0.58, gust: 0.25, level: 0.09);

// --- Harmony & Motif ---
~chords.value(
    progression: [[58, 63, 66], [58, 61, 66], [56, 61, 65], [56, 60, 63]],
    durs: [6.0, 6.0, 6.0, 6.0],
    level: 0.07, tone: 0.58, attack: 1.9, release: 3.0, followBass: true
);
~motif.value(
    notes: [75, 70, 66, 63, Rest(), 73, 70, 66, 63, Rest()],
    durs: [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
    voice: \bell, release: 2.8, level: 0.10, tone: 0.63, panSpread: 0.51, followChords: true
);
