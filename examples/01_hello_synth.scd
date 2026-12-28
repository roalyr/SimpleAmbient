// 01_hello_synth.scd
// Plays a short plucked/filtered melodic sequence (~6 seconds) and exits cleanly.
// Run with:
//   ./start-audio.sh examples/01_hello_synth.scd

s.options.numInputBusChannels = 0;
s.options.numOutputBusChannels = 2;

s.waitForBoot({
    SynthDef(\pluck, { |out=0, freq=440, amp=0.2, dur=0.5, cutoff=1800, pan=0|
        var sig, env, filterEnv;
        env = EnvGen.kr(Env.perc(0.01, dur, curve: -4), doneAction: 2);
        filterEnv = EnvGen.kr(Env.perc(0.005, dur * 0.5), levelScale: cutoff, levelBias: freq);
        sig = Saw.ar([freq * 0.997, freq * 1.003]).sum * 0.5;
        sig = RLPF.ar(sig, filterEnv.clip(80, 12000), 0.35);
        Out.ar(out, Pan2.ar(sig * env * amp, pan));
    }).add;

    s.sync;

    "Playing hello_synth sequence...".postln;

    ~seq = Pbind(
        \instrument, \pluck,
        \scale, Scale.minorPentatonic,
        \degree, Pseq([0, 2, 4, 5, 4, 2, 3, 2, 0, -1, 0, 4, 7], 1),
        \octave, Pseq([4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 5], 1),
        \dur, Pseq([0.35, 0.35, 0.35, 0.35, 0.25, 0.25, 0.35, 0.35, 0.35, 0.35, 0.5, 0.5, 1.2], 1),
        \amp, 0.18,
        \cutoff, Pwhite(900, 3200),
        \pan, Pseq([-0.4, 0.4], inf)
    );

    // To loop forever during live coding, change `1` above to `inf` and
    // remove the wait/quit/exit lines below.
    ~player = ~seq.play;

    6.5.wait;

    ~player.stop;
    s.freeAll;
    s.quit;
    0.5.wait;
    "Done.".postln;
    0.exit;
});
