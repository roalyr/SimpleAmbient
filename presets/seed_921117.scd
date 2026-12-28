// Random Space Preset — seed: 921117 | mood: drift | key: A natural_minor | bpm: 55
// Structure — chords: minor_VI_VII_i_v | pattern: off (starlight_lantern ready below) | blocks: octave_depth | arc: deep_emergence
// Scale MIDI (A natural_minor): 69(A) 71(B) 72(C) 74(D) 76(E) 77(F) 79(G) | root: 110.00 Hz
// Replay: ./random.sh 921117   | Save: ./random.sh 921117 --save   | Edit: ./random.sh 921117 --edit

~space.value(size: 0.88, damp: 0.21, mix: 0.68, width: 1.02);
~bpm.value(55);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, -12, -12, 0], blockBeats: 24, shiftLayers: false);
~arc.value(energy: [0.52, 0.80, 1.00, 0.44], glide: 8.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~abyss.value(freq: 110.00, metal: 0.28, depth: 0.29, level: 0.22);
~comet.value(freq: 220.00, speed: 0.09, tail: 0.43, level: 0.09);
~pulsar.value(freq: 440.00, rate: 0.57, decay: 0.62, level: 0.16);
// ~nebula.value(freq: 220.00, drift: 0.58, brightness: 0.57, level: 0.15);

// --- Harmony & Motif ---
//~chords.value(
//    progression: [[65, 69, 72], [62, 67, 71], [64, 69, 72], [64, 67, 71]],
//    durs: [6.0, 6.0, 6.0, 6.0],
//    level: 0.09, tone: 0.51, attack: 1.8, release: 3.3, followBass: false
//);
 ~motif.value(
     notes: [81, 76, Rest(), 72, 76, 69, Rest()],
     durs: [2.0, 2.5, 2.5, 1.5, 2.0, 3.0, 2.5],
     voice: \bell, release: 5.4, level: 0.15, tone: 0.67, panSpread: 0.46, followChords: true
 );
