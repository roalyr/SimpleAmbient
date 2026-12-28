// Random Space Preset — seed: 785328 | mood: starlight | key: C# dorian | bpm: 69
// Mood: Weightless crystalline sparkle (60-84 BPM, bright modal tilt, high shimmer & chimes)
// Structure — chords: dorian_i_v_IV_VII (\glass, mid_open, short_flow) | pattern: comet_spiral (\marimba) | blocks: octave_depth | arc: tidal_swell
// Scale MIDI (C# dorian): 61(C#) 63(D#) 64(E) 66(F#) 68(G#) 70(A#) 71(B) | root: 69.30 Hz
// Replay: ./random.sh 785328   | Save: ./random.sh 785328 --save   | Edit: ./random.sh 785328 --edit

~space.value(size: 0.93, damp: 0.19, mix: 0.65, width: 1.24);
~bpm.value(69);
~blocks.value(semis: [0, 0, 0, 0], motifOcts: [0, -12, -12, 0], blockBeats: 24, shiftLayers: false);
~arc.value(energy: [0.68, 0.96, 1.00, 0.44], glide: 6.5);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~pulse.value(freq: 69.30, rate: 0.07, depth: 0.33, level: 0.16);
~solarWind.value(tone: 0.33, gust: 0.34, level: 0.11);
~pulsar.value(freq: 554.37, rate: 0.30, decay: 0.53, level: 0.13);
// ~nebula.value(freq: 138.59, drift: 0.29, brightness: 0.41, level: 0.14);

// --- Harmony & Motif ---
~chords.value(
    progression: [[56, 61, 64], [56, 59, 63], [54, 58, 61], [54, 59, 63]],
    durs: [2.0, 2.0, 2.0, 2.0],
    level: 0.08, tone: 0.53, attack: 0.8, release: 1.1, followBass: true, voice: \glass
);
~motif.value(
    notes: [61, 68, 73, 76, 73, 68, 66, Rest()],
    durs: [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    voice: \marimba, release: 1.3, level: 0.12, tone: 0.63, panSpread: 0.73, followChords: true
);
