// 02_ambient_drone.scd
// Generative detuned pad + slow pentatonic bell notes.
// Runs until stopped with Ctrl+C.
// Run with:
//   ./start-audio.sh examples/02_ambient_drone.scd

s.options.numInputBusChannels = 0;
s.options.numOutputBusChannels = 2;

s.waitForBoot({
    SynthDef(\pad, { |out=0, freq=110, amp=0.12|
        var sig, lfo;
        lfo = SinOsc.kr(0.08).range(300, 1100);
        sig = Splay.ar(
            Saw.ar(freq * [0.992, 0.998, 1.0, 1.005, 1.501, 2.003]),
            spread: 0.7
        );
        sig = LPF.ar(sig, lfo);
        sig = FreeVerb2.ar(sig[0], sig[1], mix: 0.45, room: 0.8, damp: 0.4);
        Out.ar(out, sig * amp * EnvGen.kr(Env.asr(3.0, 1.0, 3.0)));
    }).add;

    SynthDef(\bell, { |out=0, freq=440, amp=0.1, pan=0|
        var sig, env;
        env = EnvGen.kr(Env.perc(0.02, 4.5, curve: -5), doneAction: 2);
        sig = SinOsc.ar(freq) + (0.3 * SinOsc.ar(freq * 2.001));
        sig = Pan2.ar(sig * env * amp, pan);
        sig = FreeVerb2.ar(sig[0], sig[1], mix: 0.55, room: 0.85, damp: 0.3);
        Out.ar(out, sig);
    }).add;

    s.sync;

    "Playing ambient drone (press Ctrl+C to stop)...".postln;

    ~drone = Synth(\pad, [\freq, 110, \amp, 0.14]);

    ~bells = Pbind(
        \instrument, \bell,
        \scale, Scale.minorPentatonic,
        \root, -3, // A minor pentatonic
        \degree, Prand([0, 1, 2, 3, 4, 5, 7], inf),
        \octave, Prand([4, 5, 5, 6], inf),
        \dur, Pwhite(1.5, 4.5),
        \amp, Pwhite(0.06, 0.13),
        \pan, Pwhite(-0.7, 0.7)
    ).play;
});
