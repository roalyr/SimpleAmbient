// Random Space Preset — seed: 957390 | mood: dark | key: A phrygian | bpm: 55
// Mood: Brooding subterranean dark ambient (38-58 BPM, sub-bass gravity, damped caverns & Phrygian shadows)
// Structure — chords: phryg_i_bVII_bVI_bII (\brass, low_warm, slow_bloom) | pattern: starlight_lantern (\marimba) | blocks: phrygian_shadow | arc: abyssal_tide
// Scale MIDI (A phrygian): 69(A) 70(A#) 72(C) 74(D) 76(E) 77(F) 79(G) | root: 55.00 Hz
// Replay: ./random.sh 957390   | Save: ./random.sh 957390 --save   | Edit: ./random.sh 957390 --edit

~space.value(size: 0.90, damp: 0.70, mix: 0.74, width: 1.07);
~bpm.value(55);
~blocks.value(semis: [0, 1, 0, -2], motifOcts: [0, 0, 0, 0], blockBeats: 48, shiftLayers: true);
~arc.value(energy: [0.58, 0.84, 0.36, 0.94], glide: 9.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~void.value(freq: 55.00, warmth: 0.29, level: 0.24);
~nebula.value(freq: 110.00, drift: 0.42, brightness: 0.20, level: 0.15);
// ~solarWind.value(tone: 0.22, gust: 0.33, level: 0.13);

// --- Harmony & Motif ---
~chords.value(
    progression: [[57, 60, 64], [55, 58, 62], [53, 57, 60], [53, 58, 62]],
    durs: [12.0, 12.0, 12.0, 12.0],
    level: 0.08, tone: 0.36, attack: 2.8, release: 4.8, followBass: true, voice: \brass
);
~motif.value(
    notes: [81, 76, Rest(), 72, 76, 69, Rest()],
    durs: [2.0, 2.5, 2.5, 1.5, 2.0, 3.0, 2.5],
    voice: \marimba, release: 3.8, level: 0.15, tone: 0.28, panSpread: 0.58, followChords: true
);
