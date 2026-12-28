// Random Space Preset — seed: 386623 | mood: orbital | key: F# natural_minor | bpm: 91
// Mood: Rhythmic cosmic sequencer flow (66-94 BPM, crisp space, arps & flowing chords)
// Structure — chords: minor_i_VI_pendulum (\keys, low_warm, short_flow) | pattern: glass_pendulum (\marimba) | blocks: subdominant_wave | arc: orbital_wave
// Scale MIDI (F# natural_minor): 66(F#) 68(G#) 69(A) 71(B) 73(C#) 74(D) 76(E) | root: 92.50 Hz
// Replay: ./random.sh 386623   | Save: ./random.sh 386623 --save   | Edit: ./random.sh 386623 --edit

~space.value(size: 0.80, damp: 0.37, mix: 0.51, width: 1.09);
~bpm.value(91);
~blocks.value(semis: [0, -5, 0, -7], motifOcts: [0, 0, -12, 0], blockBeats: 32, shiftLayers: true);
~arc.value(energy: [0.76, 1.00, 0.60, 0.92], glide: 5.0);

// --- Texture Layers (knobs 0.0..1.0; toggle // to mute/unmute) ---
~pulse.value(freq: 92.50, rate: 0.15, depth: 0.43, level: 0.17);
~nebula.value(freq: 185.00, drift: 0.42, brightness: 0.65, level: 0.18);
~solarWind.value(tone: 0.45, gust: 0.29, level: 0.11);
// ~shimmer.value(freq: 369.99, density: 0.55, level: 0.11);

// --- Harmony & Motif ---
~chords.value(
    progression: [[54, 57, 61], [54, 57, 62]],
    durs: [4.0, 4.0],
    level: 0.08, tone: 0.44, attack: 0.03, release: 3.1, followBass: true, voice: \keys
);
~motif.value(
    notes: [66, 69, 73, 69, 66, 71, 73, Rest()],
    durs: [0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75, 0.75],
    voice: \marimba, release: 1.5, level: 0.10, tone: 0.62, panSpread: 0.43, followChords: true
);
