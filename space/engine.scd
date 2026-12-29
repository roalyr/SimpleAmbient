// space/engine.scd
// Low-friction ambient space engine with click-free hot-reload,
// macro arrangement breathing (~arc), and chord-following bass/motif.
// Core SuperCollider UGens only (no sc3-plugins required).

s.options.numInputBusChannels = 0;
s.options.numOutputBusChannels = 2;

s.waitForBoot({
    var patchPath, renderSecStr, renderOut, lastContent, pollRoutine, renderReqPath, ctrlReqPath, recActive;
    recActive = false;
    ~paused = false;
    ~macroRoutine = nil;
    ~savedMacroIdx = 0;
    ~savedChordStep = 0;
    ~savedMotifSteps = Dictionary.new;
    ~resumePos = false;

    TempoClock.default.tempo = 1.0;

    ~defaultSpace = [0.88, 0.22, 0.65, 1.0, 0.9];
    ~masterBus = Bus.audio(s, 2);
    ~layerGroup = Group.new(s);
    ~fxGroup = Group.after(~layerGroup);
    ~activeSynths = List.new;
    ~pendingSynths = nil;
    ~activePlayers = List.new;
    ~pendingChordFn = nil;
    ~pendingMotifFns = nil;
    ~pendingSpace = nil;

    // Macro block, arc & harmonic tracking state
    ~blocksActive = false;
    ~blockSemisList = [0];
    ~blockOctsList = [0];
    ~blockBeats = 24.0;
    ~blockShiftLayers = false;
    ~blockShiftChords = true;
    ~blockShiftMotif = true;
    ~blockSemi = 0;
    ~blockMotifOct = 0;

    ~arcActive = false;
    ~arcEnergyList = [1.0];
    ~arcEnergy = 1.0;
    ~arcEnergyPrev = 1.0;
    ~arcStepTime = Main.elapsedTime;
    ~arcGlide = 6.0;

    ~currentArcEnergy = {
        var elapsed, frac, smoothFrac;
        if (~arcActive.not) {
            1.0;
        } {
            elapsed = (Main.elapsedTime - ~arcStepTime).max(0.0);
            frac = (elapsed / (~arcGlide * 0.65).max(0.25)).clip(0.0, 1.0);
            smoothFrac = frac * frac * (3.0 - (2.0 * frac));
            ~arcEnergyPrev + ((~arcEnergy - ~arcEnergyPrev) * smoothFrac);
        };
    };

    ~followBassActive = false;
    ~currentChordRootPc = nil;
    ~currentChordPool = nil;

    // --- Master Reverb, Stereo Image & Limiter Bus ---
    SynthDef(\space_master, { |inBus=0, size=0.88, damp=0.22, mix=0.65, width=1.0, level=0.9, arcSpace=1.0, arcGlide=6.0|
        var gLag, effMix, effWidth, dry, lowDry, lowMono, midHighDry, wetSend, mod1, mod2, wet, midHigh, mid, side, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcSpace = arcSpace.clip(0.35, 1.15).lag(gLag);
        size = size.clip(0.1, 1.0).lag(1.2);
        damp = damp.clip(0.0, 1.0).lag(1.2);
        effMix = (mix.clip(0.0, 1.0).lag(1.2) * arcSpace.linlin(0.35, 1.0, 0.90, 1.04)).clip(0.0, 1.0);
        effWidth = (width.clip(0.0, 1.5).lag(1.2) * arcSpace.linlin(0.35, 1.0, 0.88, 1.05)).clip(0.0, 1.5);
        level = level.clip(0.0, 1.0).lag(1.2);

        dry = In.ar(inBus, 2);
        dry = HPF.ar(LeakDC.ar(dry), 27);

        // Keep sub-bass (<135 Hz) mono-coherent and out of the reverb tank
        lowDry = LPF.ar(dry, 135);
        lowMono = ((lowDry[0] + lowDry[1]) * 0.5) ! 2;
        midHighDry = dry - lowDry;

        // True-stereo cross-feed + modulated pre-diffusion for enveloping, balanced tails
        wetSend = LPF.ar(HPF.ar(dry, 135), 8200);
        wetSend = [wetSend[0] + (wetSend[1] * 0.38), wetSend[1] + (wetSend[0] * 0.38)] * 0.76;
        mod1 = LFNoise2.kr([0.17, 0.19]) * 0.0011;
        mod2 = LFNoise2.kr([0.13, 0.15]) * 0.0014;
        wet = AllpassC.ar(wetSend, 0.12, ([0.031, 0.037] + mod1).clip(0.005, 0.11), 0.65 + (1.05 * size));
        wet = AllpassC.ar(wet.reverse, 0.15, ([0.053, 0.061] + mod2).clip(0.005, 0.14), 0.85 + (1.25 * size));
        wet = FreeVerb2.ar(wet[0], wet[1], mix: 1.0, room: size, damp: damp) * 1.85;

        // Mid-side width control applied only above sub-bass crossover
        midHigh = (midHighDry * (1.0 - (effMix * 0.82))) + (wet * effMix);
        mid = (midHigh[0] + midHigh[1]) * 0.5;
        side = (midHigh[0] - midHigh[1]) * 0.5 * effWidth;

        sig = (lowMono * (1.0 - (effMix * 0.22))) + [mid + side, mid - side];
        sig = LeakDC.ar(sig);
        sig = Limiter.ar((sig * level).softclip, 0.88, 0.02);
        Out.ar(0, sig);
    }).add;

    // --- Layer 1: Warm Open Foundation Pad ---
    SynthDef(\space_void, { |out=0, freq=65, shift=0, warmth=0.4, level=0.3, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, fund, tri, oct, cutoff, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(1.05).midiratio).clip(28, 360);
        warmth = warmth.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        fund = SinOsc.ar(freq, 0, 0.62) ! 2;
        tri = LFTri.ar([freq * 0.9985, freq * 1.0015]) * (0.18 + (warmth * 0.28));
        oct = SinOsc.ar([freq * 1.998, freq * 2.002], 0, 0.14 + (warmth * 0.20));
        cutoff = (LFNoise1.kr(0.06).exprange(freq * 2.2, freq * (3.5 + (warmth * 6.5))) * arcTone).clip(110, 3200);
        sig = LPF.ar(fund + tri + oct, cutoff);
        sig = LeakDC.ar(HPF.ar(sig, 28));
        Out.ar(out, sig * env * level * arcGain * 0.48);
    }).add;

    // --- Layer 2: Luminous Drifting Stereo Cloud ---
    SynthDef(\space_nebula, { |out=0, freq=130, shift=0, drift=0.4, brightness=0.45, level=0.25, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, detunes, freqs, voices, filterMod, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(0.9).midiratio).clip(45, 1320);
        drift = drift.clip(0.0, 1.0);
        brightness = brightness.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        detunes = [-0.007, -0.0035, -0.001, 0.001, 0.0035, 0.0075] * (0.4 + (drift * 1.25));
        freqs = freq * (1.0 + detunes) + (LFNoise1.kr(0.04 + (drift * 0.06) ! 6) * freq * 0.0022 * drift);
        voices = (LFTri.ar(freqs) * 0.44)
            + (SinOsc.ar(freqs * 7.midiratio) * 0.16)
            + (SinOsc.ar(freqs * 2.001) * (0.18 + (0.20 * brightness)))
            + (Saw.ar(freqs) * 0.07 * brightness);
        sig = Splay.ar(voices, spread: 0.86, level: 0.56);
        filterMod = (LFNoise1.kr([0.04, 0.053]).exprange(
            (freq * 2.4).clip(200, 4200),
            (freq * (4.0 + (brightness * 11.0))).clip(400, 8200)
        ) * arcTone).clip(180, 9000);
        sig = LeakDC.ar(HPF.ar(LPF.ar(sig, filterMod), 75));
        Out.ar(out, sig * env * level * arcGain * 0.86);
    }).add;

    // --- Layer 3: Airy Breezing Solar Wind ---
    SynthDef(\space_solarWind, { |out=0, tone=0.5, gust=0.35, level=0.14, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, noise, f1, f2, f3, ampMod, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        tone = tone.clip(0.0, 1.0);
        gust = gust.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        noise = (PinkNoise.ar([0.75, 0.75]) * (0.88 - (tone * 0.22)))
            + (WhiteNoise.ar([0.16, 0.16]) * (0.18 + (tone * 0.42)));
        f1 = (LFNoise2.kr(0.05 + (gust * 0.10)).exprange(280 + (tone * 260), 1050 + (tone * 2100)) * arcTone).clip(200, 5200);
        f2 = (LFNoise2.kr(0.043 + (gust * 0.09)).exprange(310 + (tone * 290), 1180 + (tone * 2150)) * arcTone).clip(220, 5400);
        f3 = (LFNoise2.kr(0.037 + (gust * 0.07)).exprange(180 + (tone * 140), 520 + (tone * 780)) * arcTone).clip(150, 2400);
        ampMod = LFNoise2.kr([0.065, 0.075]).range(0.66 - (gust * 0.26), 1.0);
        sig = BPF.ar(noise, [f1, f2], 0.48 + ((1.0 - gust) * 0.28))
            + (BPF.ar(noise.reverse, f3, 0.55) * 0.45);
        sig = LPF.ar(HPF.ar(sig, 110), (6200 * arcTone).clip(2200, 7500)) * ampMod * 4.2;
        Out.ar(out, LeakDC.ar(sig) * env * level * arcGain * 0.65);
    }).add;

    // --- Layer 4: Pure Radiant Overtone Mist ---
    SynthDef(\space_shimmer, { |out=0, freq=260, shift=0, density=0.35, level=0.14, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, ratios, amps, freqs, swells, tones, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(0.9).midiratio).clip(80, 1800);
        density = density.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        ratios = [1.0, 2.0, 19.midiratio, 14.midiratio, 4.0, 7.midiratio];
        amps = [0.25, 0.20, 0.13, 0.19, 0.12, 0.24];
        freqs = (freq * ratios * (1.0 + (LFNoise1.kr(0.05 ! 6) * 0.0012))).clip(90, 9500);
        swells = LFNoise1.kr([0.06, 0.09, 0.08, 0.11, 0.07, 0.10] * (0.6 + density))
            .range(0.08 + (density * 0.34), 1.0)
            .clip(0.0, 1.0) ** 1.5;
        tones = SinOsc.ar(freqs, 0, swells * amps);
        sig = Splay.ar(tones, spread: 0.72, level: 0.88);
        sig = LPF.ar(LeakDC.ar(HPF.ar(sig, 180)), (freq * 5.0 * arcTone).clip(900, 9500));
        Out.ar(out, sig * env * level * arcGain * 1.62);
    }).add;

    // --- Layer 5: Gentle Harmonic Breathing ---
    SynthDef(\space_pulse, { |out=0, freq=110, shift=0, rate=0.10, depth=0.45, level=0.18, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, lfo, fund, fifth, oct, filtFreq, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(1.05).midiratio).clip(28, 660);
        rate = rate.clip(0.02, 1.5);
        depth = depth.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        lfo = SinOsc.kr(rate).range(1.0 - (depth * 0.60), 1.0);
        fund = SinOsc.ar(freq, 0, 0.44) ! 2;
        fifth = LFTri.ar(freq * 7.midiratio * [0.9985, 1.0015]) * 0.24;
        oct = SinOsc.ar(freq * [1.998, 2.002]) * 0.22;
        filtFreq = (freq * (2.5 + (lfo * 5.0)) * arcTone).clip(140, 4200);
        sig = LPF.ar(fund + fifth + oct, filtFreq) * lfo;
        sig = LeakDC.ar(HPF.ar(sig, 30));
        Out.ar(out, sig * env * level * arcGain * 0.58);
    }).add;

    // --- Layer 6: Soft Distant Starlight Glints ---
    SynthDef(\space_pulsar, { |out=0, freq=440, shift=0, rate=0.30, decay=0.5, level=0.14, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, trigA, trigB, ratios, pings, smeared, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(0.9).midiratio).clip(110, 2400);
        rate = rate.clip(0.05, 2.5);
        decay = decay.clip(0.05, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        trigA = Decay2.ar(Dust.ar([rate, rate * 0.92]), 0.004, 0.028) * 0.46;
        trigB = Decay2.ar(Dust.ar([rate * 0.55, rate * 0.51]), 0.005, 0.032) * 0.30;
        ratios = [1.0, 7.midiratio, 2.0, 19.midiratio];
        pings = Splay.ar([
            Ringz.ar(trigA[0], (freq * ratios[0]).clip(110, 7500), 0.18 + (decay * 1.15)),
            Ringz.ar(trigB[0], (freq * ratios[2]).clip(110, 7500), 0.22 + (decay * 1.25)),
            Ringz.ar(trigB[1], (freq * ratios[3]).clip(110, 7500), 0.20 + (decay * 1.10)),
            Ringz.ar(trigA[1], (freq * ratios[1]).clip(110, 7500), 0.18 + (decay * 1.15))
        ], spread: 0.74, level: 0.52);
        pings = LPF.ar(pings, (freq * 4.5 * arcTone).clip(800, 7800));
        smeared = CombC.ar(pings.reverse, 0.8, [0.37, 0.53], 1.3 + (decay * 2.8));
        sig = LeakDC.ar(HPF.ar((pings * 0.68) + (smeared * 0.52), 200));
        Out.ar(out, sig * env * level * arcGain * 0.95);
    }).add;

    // --- Layer 7: Serene Celestial Formant Choir ---
    SynthDef(\space_choir, { |out=0, freq=165, shift=0, vowel=0.5, drift=0.4, level=0.20, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, detunes, vib, freqs, raw, vMix, f1, f2, f3, b1, b2, b3, body, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(0.9).midiratio).clip(55, 720);
        vowel = vowel.clip(0.0, 1.0);
        drift = drift.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        detunes = [-0.0075, -0.0025, 0.0025, 0.0075] * (0.45 + (drift * 1.0));
        vib = SinOsc.kr([0.18, 0.23, 0.27, 0.21], [0, 1.5, 3.1, 4.7]) * (0.0018 * (0.3 + drift));
        freqs = freq * (1.0 + detunes + vib);
        raw = Splay.ar(
            (Saw.ar(freqs) * 0.52) + (LFTri.ar(freqs) * 0.44) + (SinOsc.ar(freqs * 2.0) * 0.14),
            spread: 0.80,
            level: 0.65
        );
        vMix = ((vowel * arcTone.linlin(0.6, 1.2, 0.82, 1.08)) + (LFNoise2.kr(0.04 + (drift * 0.06)) * 0.22 * drift)).clip(0.0, 1.0);
        f1 = LinExp.kr(vMix, 0.0, 1.0, 340, 760);
        f2 = LinExp.kr(vMix, 0.0, 1.0, 880, 2150);
        f3 = LinExp.kr(vMix, 0.0, 1.0, 2300, 3150);
        b1 = BPF.ar(raw, f1, 0.28) * 1.55;
        b2 = BPF.ar(raw, f2, 0.26) * 1.25;
        b3 = BPF.ar(raw, f3, 0.28) * (0.72 * arcTone.clip(0.5, 1.2));
        body = LPF.ar(raw, (freq * 2.2).clip(180, 420)) * 0.26;
        sig = LeakDC.ar(HPF.ar(b1 + b2 + b3 + body, 85));
        Out.ar(out, sig * env * level * arcGain * 2.05);
    }).add;

    // --- Layer 8: Pure Harmonic Ice Partials ---
    SynthDef(\space_ice, { |out=0, freq=440, shift=0, frost=0.45, drift=0.35, level=0.12, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, ratios, amps, freqs, modIdx, mods, swells, tones, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(0.9).midiratio).clip(110, 2400);
        frost = frost.clip(0.0, 1.0);
        drift = drift.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        ratios = [1.0, 19.midiratio, 2.0, 7.midiratio];
        amps = [0.29, 0.14, 0.21, 0.25];
        freqs = (freq * ratios * (1.0 + (LFNoise1.kr(0.04 + (drift * 0.06) ! 4) * 0.0016 * (0.4 + drift)))).clip(110, 8500);
        modIdx = (frost * arcTone * LFNoise1.kr(0.08 ! 4).range(0.04, 0.42) * freqs * 0.12).clip(0.0, 240.0);
        mods = SinOsc.ar((freqs * [1.0, 2.0, 2.0, 7.midiratio]).clip(110, 12000), 0, modIdx);
        swells = LFNoise1.kr([0.09, 0.13, 0.12, 0.10] * (0.7 + drift))
            .range(0.28 + (frost * 0.24), 1.0)
            .clip(0.0, 1.0) ** 1.35;
        tones = SinOsc.ar(freqs + mods, 0, swells * amps);
        sig = Splay.ar(tones, spread: 0.74, level: 0.88);
        sig = LeakDC.ar(HPF.ar(sig, 200));
        Out.ar(out, sig * env * level * arcGain * 1.55);
    }).add;

    // --- Layer 9: Warm Resonant Harmonic Chamber ---
    SynthDef(\space_abyss, { |out=0, freq=95, shift=0, metal=0.4, depth=0.5, level=0.20, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, sub, exc, delTimes, comb, res, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(1.05).midiratio).clip(28, 360);
        metal = metal.clip(0.0, 1.0);
        depth = depth.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        sub = SinOsc.ar(freq, 0, 0.36) ! 2;
        exc = (PinkNoise.ar([0.30, 0.30]) * 0.42) + (LFTri.ar([freq * 0.9985, freq * 1.0015]) * 0.18);
        delTimes = (1.0 / (freq * [0.998, 1.002] * (1.0 + (LFNoise1.kr([0.03, 0.033]) * 0.005)))).clip(0.0015, 0.04);
        comb = HPF.ar(CombL.ar(exc, 0.05, delTimes, 0.22 + (depth * 1.05)), 125) * 0.16;
        res = Splay.ar(
            Resonz.ar(
                [exc[0], exc[1], exc[0], exc[1]],
                (freq * [1.0, 2.0, 7.midiratio, 1.002]).clip(35, 4200),
                0.09 + ((1.0 - metal) * 0.12)
            ),
            spread: 0.72,
            level: 0.75
        );
        sig = sub + LPF.ar((exc * 0.24) + comb + (res * (0.32 + (metal * 0.42))), ((2200 + (metal * 1800)) * arcTone).clip(500, 5200));
        sig = LeakDC.ar(HPF.ar(sig, 30));
        Out.ar(out, sig * env * level * arcGain * 0.72);
    }).add;

    // --- Layer 10: Drifting Luminous Aurora Arc ---
    SynthDef(\space_comet, { |out=0, freq=220, shift=0, speed=0.22, tail=0.6, level=0.16, arcGain=1.0, arcTone=1.0, arcGlide=6.0, fadeIn=2.5, fadeOut=2.5, gate=1|
        var gLag, env, sweep, glideFreq, src, filt, panPos, panned, trail, sig;
        gLag = arcGlide.clip(0.5, 60.0);
        arcGain = arcGain.clip(0.0, 1.3).lag(gLag);
        arcTone = arcTone.clip(0.4, 1.35).lag(gLag);
        freq = (freq * shift.clip(-24, 24).lag(0.9).midiratio).clip(55, 1320);
        speed = speed.clip(0.04, 1.0);
        tail = tail.clip(0.0, 1.0);
        level = level.clip(0.0, 1.0);

        env = EnvGen.kr(Env.asr(fadeIn, 1.0, fadeOut, \sine), gate, doneAction: 2);
        sweep = LFNoise2.kr(0.04 + (speed * 0.16));
        glideFreq = freq * (1.0 + (sweep * 0.0045));
        src = (LFTri.ar(glideFreq) * 0.38)
            + (SinOsc.ar(glideFreq * 7.midiratio) * 0.22)
            + (SinOsc.ar(glideFreq * 2.0) * 0.16)
            + (PinkNoise.ar(0.36) * 0.52);
        filt = BPF.ar(src, (glideFreq * sweep.linexp(-1.0, 1.0, 1.25, 3.8) * arcTone).clip(180, 6800), 0.40 + ((1.0 - tail) * 0.24));
        panPos = sweep.clip(-0.82, 0.82);
        panned = Pan2.ar(filt * sweep.abs.linlin(0.0, 1.0, 0.95, 0.52), panPos);
        trail = CombC.ar(panned.reverse, 1.2, [0.41, 0.59], 1.0 + (tail * 3.8));
        sig = LeakDC.ar(HPF.ar((panned * 0.72) + (trail * (0.28 + (tail * 0.44))), 110));
        Out.ar(out, sig * env * level * arcGain * 2.15);
    }).add;

    // --- Sequence Voice A: Soft Glassy Space Chime ---
    SynthDef(\space_bell, { |out=0, freq=440, amp=0.14, attack=0.08, release=4.5, pan=0, tone=0.5|
        var env, sig, cutoff;
        freq = freq.clip(55, 3200);
        amp = amp.clip(0.0, 0.5);
        attack = attack.clip(0.01, 2.0);
        release = release.clip(0.4, 12.0);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.perc(attack, release, curve: -4), doneAction: 2);
        sig = SinOsc.ar(freq) * 0.60
            + (LFTri.ar(freq * 2.001) * (0.12 + (tone * 0.18)))
            + (SinOsc.ar(freq * 7.midiratio) * 0.12);
        cutoff = (freq * (2.5 + (tone * 6.0))).clip(360, 9000);
        sig = LPF.ar(sig, cutoff);
        Out.ar(out, Pan2.ar(sig * env * amp * 0.65, pan));
    }).add;

    // --- Sequence Voice B: Slow Blooming Harmonic Swell ---
    SynthDef(\space_swell, { |out=0, freq=220, amp=0.10, attack=1.8, hold=2.5, release=3.5, pan=0, tone=0.5|
        var env, sig, cutoff;
        freq = freq.clip(40, 2000);
        amp = amp.clip(0.0, 0.35);
        attack = attack.clip(0.2, 6.0);
        hold = hold.clip(0.2, 12.0);
        release = release.clip(0.5, 10.0);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.linen(attack, hold, release, curve: \sine), doneAction: 2);
        sig = LFTri.ar([freq * 0.999, freq * 1.001]).sum * 0.36
            + (SinOsc.ar(freq) * 0.42)
            + (SinOsc.ar(freq * 2.001) * (0.08 + (tone * 0.14)));
        cutoff = (freq * (2.2 + (tone * 5.0))).clip(260, 6500);
        sig = LPF.ar(sig, cutoff);
        Out.ar(out, Pan2.ar(sig * env * amp * 0.55, pan));
    }).add;

    // --- Sequence Voice C: Warm Electric Piano / Space Rhodes ---
    SynthDef(\space_keys, { |out=0, freq=220, amp=0.10, attack=0.02, hold=1.2, release=2.2, pan=0, tone=0.5|
        var env, body, tine, trem, cutoff, sig;
        freq = freq.clip(40, 2800);
        amp = amp.clip(0.0, 0.45);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env([0, 1, 0.55, 0], [attack.clip(0.008, 0.6), hold.clip(0.08, 10.0), release.clip(0.35, 10.0)], [2, -2, -4]), doneAction: 2);
        body = (SinOsc.ar(freq) * 0.56)
            + (SinOsc.ar(freq * 2.001) * (0.14 + (tone * 0.16)))
            + (LFTri.ar([freq * 0.999, freq * 1.001]).sum * 0.15);
        tine = SinOsc.ar(freq * 4.0) * EnvGen.kr(Env.perc(0.004, 0.14 + (tone * 0.18), curve: -5)) * (0.10 + (tone * 0.22));
        trem = SinOsc.kr(3.2, Rand(0, 6.28)).range(0.90, 1.0);
        cutoff = (freq * (2.5 + (tone * 5.5))).clip(280, 7200);
        sig = LeakDC.ar(HPF.ar(LPF.ar((body + tine) * trem, cutoff), 55));
        Out.ar(out, Pan2.ar(sig * env * amp * 0.95, pan));
    }).add;

    // --- Sequence Voice D: Analog Cosmic Synth Brass / Slow Filter-Bloom Pad ---
    SynthDef(\space_brass, { |out=0, freq=220, amp=0.10, attack=1.4, hold=2.0, release=3.2, pan=0, tone=0.5|
        var env, fEnv, raw, cutoff, sig;
        freq = freq.clip(40, 1800);
        amp = amp.clip(0.0, 0.35);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.linen(attack.clip(0.12, 6.0), hold.clip(0.15, 12.0), release.clip(0.4, 10.0), curve: \sine), doneAction: 2);
        fEnv = EnvGen.kr(Env.linen((attack * 1.15).clip(0.15, 6.5), hold.clip(0.15, 12.0), (release * 0.85).clip(0.35, 10.0), curve: \sine));
        raw = (Saw.ar([freq * 0.9965, freq * 1.0035]).sum * 0.34) + (Pulse.ar(freq, 0.45) * 0.15);
        cutoff = (freq * (1.35 + (fEnv * (1.8 + (tone * 4.2))))).clip(170, 5200);
        sig = LeakDC.ar(HPF.ar(RLPF.ar(raw, cutoff, 0.64), 58));
        Out.ar(out, Pan2.ar(sig * env * amp * 1.04, pan));
    }).add;

    // --- Sequence Voice E: Drawbar Cathedral Space Organ / Harmonium ---
    SynthDef(\space_organ, { |out=0, freq=220, amp=0.10, attack=0.45, hold=2.0, release=2.6, pan=0, tone=0.5|
        var env, f, sig;
        freq = freq.clip(40, 2200);
        amp = amp.clip(0.0, 0.35);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.linen(attack.clip(0.05, 6.0), hold.clip(0.15, 12.0), release.clip(0.35, 10.0), curve: \sine), doneAction: 2);
        f = freq * (1.0 + (SinOsc.kr(4.3, Rand(0, 6.28)) * 0.0018));
        sig = (SinOsc.ar(f) * 0.48)
            + (SinOsc.ar(f * 2.0) * (0.24 + (tone * 0.10)))
            + (SinOsc.ar(f * 19.midiratio) * (0.08 + (tone * 0.12)))
            + (SinOsc.ar(f * 4.0) * (0.04 + (tone * 0.08)));
        sig = LeakDC.ar(HPF.ar(LPF.ar(sig, (freq * (3.0 + (tone * 6.0))).clip(320, 7200)), 58));
        Out.ar(out, Pan2.ar(sig * env * amp * 0.52, pan));
    }).add;

    // --- Sequence Voice F: Ethereal Bowed Crystal / Glass Harmonica ---
    SynthDef(\space_glass, { |out=0, freq=260, amp=0.10, attack=1.2, hold=2.0, release=3.2, pan=0, tone=0.5|
        var env, mod, sig;
        freq = freq.clip(55, 2600);
        amp = amp.clip(0.0, 0.40);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.linen(attack.clip(0.12, 6.0), hold.clip(0.15, 12.0), release.clip(0.4, 10.0), curve: \sine), doneAction: 2);
        mod = SinOsc.ar(freq * 2.0, 0, (freq * (0.06 + (tone * 0.22))).clip(0.0, 180.0));
        sig = (SinOsc.ar(freq + mod) * 0.56)
            + (SinOsc.ar(freq * 2.001) * 0.22)
            + (SinOsc.ar(freq * 7.midiratio) * 0.12);
        sig = LeakDC.ar(HPF.ar(LPF.ar(sig, (freq * (3.0 + (tone * 5.0))).clip(360, 8000)), 75));
        Out.ar(out, Pan2.ar(sig * env * amp * 0.49, pan));
    }).add;

    // --- Sequence Voice G: Silky Cosmic Harp / Pluck ---
    SynthDef(\space_pluck, { |out=0, freq=440, amp=0.14, attack=0.008, release=2.6, pan=0, tone=0.5|
        var env, fEnv, exc, body, cutoff, sig;
        freq = freq.clip(55, 3200);
        amp = amp.clip(0.0, 0.5);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.perc(attack.clip(0.004, 0.08), release.clip(0.35, 8.0), curve: -5), doneAction: 2);
        fEnv = EnvGen.kr(Env.perc(0.004, (release * 0.35).clip(0.12, 2.2), curve: -4));
        exc = PinkNoise.ar(0.16) * EnvGen.kr(Env.perc(0.002, 0.024, curve: -4));
        body = (LFTri.ar([freq * 0.999, freq * 1.001]).sum * 0.36)
            + (Saw.ar(freq) * 0.20)
            + (SinOsc.ar(freq) * 0.32)
            + exc;
        cutoff = (freq * (1.6 + (fEnv * (2.2 + (tone * 6.5))))).clip(260, 8200);
        sig = LeakDC.ar(HPF.ar(LPF.ar(body, cutoff), 75));
        Out.ar(out, Pan2.ar(sig * env * amp * 0.72, pan));
    }).add;

    // --- Sequence Voice H: Warm Woody Felt Mallet ---
    SynthDef(\space_marimba, { |out=0, freq=440, amp=0.14, attack=0.006, release=2.2, pan=0, tone=0.5|
        var env, overtone, sub2, sig;
        freq = freq.clip(55, 2800);
        amp = amp.clip(0.0, 0.5);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.perc(attack.clip(0.004, 0.05), release.clip(0.35, 6.0), curve: -5), doneAction: 2);
        overtone = SinOsc.ar(freq * 4.0) * EnvGen.kr(Env.perc(0.002, 0.06 + (tone * 0.08), curve: -6)) * (0.14 + (tone * 0.22));
        sub2 = SinOsc.ar(freq * 2.0) * EnvGen.kr(Env.perc(0.005, (release * 0.32).clip(0.1, 1.5), curve: -4)) * (0.12 + (tone * 0.14));
        sig = LeakDC.ar(HPF.ar((SinOsc.ar(freq) * 0.72) + sub2 + overtone, 75));
        Out.ar(out, Pan2.ar(sig * env * amp * 0.76, pan));
    }).add;

    // --- Sequence Voice I: Breathy Celestial Space Flute ---
    SynthDef(\space_flute, { |out=0, freq=440, amp=0.13, attack=0.28, hold=1.2, release=2.4, pan=0, tone=0.5|
        var env, vibAmt, f, breath, core, sig;
        freq = freq.clip(110, 2600);
        amp = amp.clip(0.0, 0.45);
        tone = tone.clip(0.0, 1.0);

        env = EnvGen.kr(Env.linen(attack.clip(0.10, 2.5), hold.clip(0.1, 8.0), release.clip(0.45, 8.0), curve: \sine), doneAction: 2);
        vibAmt = EnvGen.kr(Env([0, 0, 1], [0.22, 0.65])) * 0.0030;
        f = freq * (1.0 + (SinOsc.kr(4.6, Rand(0, 6.28)) * vibAmt));
        breath = BPF.ar(PinkNoise.ar(0.32), (f * 2.0).clip(300, 5500), 0.35) * (0.14 + (tone * 0.20));
        core = (SinOsc.ar(f) * 0.62)
            + (LFTri.ar(f) * (0.16 + (tone * 0.18)))
            + (SinOsc.ar(f * 2.0) * (0.06 + (tone * 0.10)));
        sig = LeakDC.ar(HPF.ar(LPF.ar(core + breath, (f * (2.6 + (tone * 4.5))).clip(360, 6800)), 110));
        Out.ar(out, Pan2.ar(sig * env * amp * 0.29, pan));
    }).add;

    s.sync;

    ~masterSynth = Synth(\space_master, [\inBus, ~masterBus], ~fxGroup);

    ~applySpace = { |vals|
        if (~masterSynth.notNil) {
            ~masterSynth.set(
                \size, vals[0], \damp, vals[1], \mix, vals[2],
                \width, vals[3], \level, vals[4],
                \arcSpace, if (~arcActive) { ~arcEnergy } { 1.0 },
                \arcGlide, ~arcGlide
            );
        };
    };

    // --- Harmonic Root & Consonant Pool Detection ---
    ~detectChordInfo = { |notes|
        var nums, pcs, rootPc, isMajor, baseCand, baseIvs, pool;
        nums = notes.asArray.select({ |x| x.isNumber });
        if (nums.isEmpty) {
            nil;
        } {
            pcs = nums.collect({ |n| n.round.asInteger % 12 }).asSet.asArray.sort;
            rootPc = nums.minItem.round.asInteger % 12;
            isMajor = false;
            pcs.do({ |cand|
                var ivs = pcs.collect({ |p| (p - cand) % 12 }).sort;
                if (ivs == [0, 3, 7]) { rootPc = cand; isMajor = false; };
                if (ivs == [0, 4, 7]) { rootPc = cand; isMajor = true; };
            });
            if (pcs.size == 3) {
                baseCand = nums.minItem.round.asInteger % 12;
                baseIvs = pcs.collect({ |p| (p - baseCand) % 12 }).sort;
                if (baseIvs == [0, 2, 7]) { rootPc = baseCand; isMajor = false; };
            };
            pool = if (isMajor) {
                ([0, 2, 4, 7] + rootPc) % 12;
            } {
                if (pcs.includes((rootPc + 3) % 12)) {
                    ([0, 3, 7, 10] + rootPc) % 12;
                } {
                    if (pcs.includes((rootPc + 2) % 12)) {
                        ([0, 2, 7] + rootPc) % 12;
                    } {
                        ([0, 7] + rootPc) % 12;
                    };
                };
            };
            (rootPc: rootPc, pool: pool);
        };
    };

    ~snapNoteToPool = { |midiVal, pool|
        var m, pc, bestDelta, bestDist;
        if (midiVal.isNumber.not or: { pool.isNil } or: { pool.isEmpty }) {
            midiVal;
        } {
            m = midiVal.round.asInteger;
            pc = m % 12;
            if (pool.includes(pc)) {
                m;
            } {
                bestDelta = 0;
                bestDist = 99;
                [-1, 1, -2, 2, -3, 3, -4, 4].do({ |d|
                    if ((d.abs < bestDist) and: { pool.includes((pc + d) % 12) }) {
                        bestDelta = d;
                        bestDist = d.abs;
                    };
                });
                m + bestDelta;
            };
        };
    };

    // --- Macro Arc Per-Band Curves ---
    ~computeLayerArc = { |role, energy|
        var e = energy.clip(0.0, 1.0);
        if (~arcActive.not) {
            [1.0, 1.0];
        } {
            switch(role,
                \low,  { [e.linlin(0.0, 1.0, 0.74, 1.04), e.linlin(0.0, 1.0, 0.70, 1.15)] },
                \air,  { [e.linlin(0.0, 1.0, 0.56, 1.05), e.linlin(0.0, 1.0, 0.74, 1.14)] },
                \mid,  { [e.linlin(0.0, 1.0, 0.28, 1.05), e.linlin(0.0, 1.0, 0.62, 1.18)] },
                \high, { [(((e - 0.28) / 0.72).clip(0.0, 1.0) ** 1.35) * 1.06, e.linlin(0.0, 1.0, 0.72, 1.15)] },
                { [1.0, 1.0] }
            );
        };
    };

    ~computeLayerShift = { |item|
        var bShift, homePc, diff, minMidi, shiftVal;
        bShift = if (~blockShiftLayers) { ~blockSemi } { 0 };
        if ((item[\role] == \low) and: { item[\followChords] } and: { ~followBassActive } and: { ~currentChordRootPc.notNil }) {
            homePc = item[\baseMidi].round.asInteger % 12;
            diff = (~currentChordRootPc - homePc) % 12;
            if (diff > 6) { diff = diff - 12; };
            minMidi = (item[\baseMidi] - 4.0).clip(28.0, 33.0);
            shiftVal = bShift + diff;
            while { (item[\baseMidi] + shiftVal) < minMidi } { shiftVal = shiftVal + 12; };
            while { (item[\baseMidi] + shiftVal) > 46 } { shiftVal = shiftVal - 12; };
            shiftVal;
        } {
            bShift;
        };
    };

    ~updateLayerStates = { |list|
        if (list.notNil) {
            list.do({ |item|
                var shiftVal, arcPair;
                shiftVal = ~computeLayerShift.value(item);
                arcPair = ~computeLayerArc.value(item[\role], ~arcEnergy);
                try {
                    item[\synth].set(
                        \shift, shiftVal,
                        \arcGain, arcPair[0],
                        \arcTone, arcPair[1],
                        \arcGlide, ~arcGlide
                    );
                } {};
            });
        };
    };

    // --- Simple Patch Helper API ---
    ~space = { |size=0.88, damp=0.22, mix=0.65, width=1.0, level=0.9|
        var vals = [size, damp, mix, width, level];
        if (~pendingSpace.notNil) {
            ~pendingSpace = vals;
        } {
            ~applySpace.value(vals);
        };
    };

    ~bpm = { |bpm=60|
        TempoClock.default.tempo = (bpm.clip(35, 140) / 60.0);
    };

    ~addLayer = { |defName, role, baseFreq, followChords, args|
        var baseMidi, entry, arcPair, initShift, synth;
        baseMidi = if (baseFreq.notNil) { baseFreq.asFloat.max(20.0).cpsmidi } { 60.0 };
        entry = (synth: nil, role: role, baseMidi: baseMidi, followChords: followChords);
        initShift = ~computeLayerShift.value(entry);
        arcPair = ~computeLayerArc.value(role, ~arcEnergy);
        synth = Synth(
            defName,
            [
                \out, ~masterBus,
                \shift, initShift,
                \arcGain, arcPair[0],
                \arcTone, arcPair[1],
                \arcGlide, ~arcGlide
            ] ++ args,
            ~layerGroup
        );
        entry[\synth] = synth;
        if (~pendingSynths.notNil) {
            ~pendingSynths.add(entry);
        } {
            ~activeSynths.add(entry);
        };
        synth;
    };

    ~void = { |freq=55, warmth=0.4, level=0.3, followChords=true|
        ~addLayer.value(\space_void, \low, freq, followChords, [\freq, freq, \warmth, warmth, \level, level]);
    };

    ~nebula = { |freq=110, drift=0.4, brightness=0.35, level=0.25|
        ~addLayer.value(\space_nebula, \mid, freq, false, [\freq, freq, \drift, drift, \brightness, brightness, \level, level]);
    };

    ~solarWind = { |tone=0.4, gust=0.35, level=0.14|
        ~addLayer.value(\space_solarWind, \air, nil, false, [\tone, tone, \gust, gust, \level, level]);
    };

    ~shimmer = { |freq=220, density=0.3, level=0.14|
        ~addLayer.value(\space_shimmer, \high, freq, false, [\freq, freq, \density, density, \level, level]);
    };

    ~pulse = { |freq=75, rate=0.12, depth=0.5, level=0.18, followChords=true|
        ~addLayer.value(\space_pulse, \low, freq, followChords, [\freq, freq, \rate, rate, \depth, depth, \level, level]);
    };

    ~pulsar = { |freq=320, rate=0.35, decay=0.5, level=0.14|
        ~addLayer.value(\space_pulsar, \high, freq, false, [\freq, freq, \rate, rate, \decay, decay, \level, level]);
    };

    ~choir = { |freq=130, vowel=0.4, drift=0.4, level=0.20|
        ~addLayer.value(\space_choir, \mid, freq, false, [\freq, freq, \vowel, vowel, \drift, drift, \level, level]);
    };

    ~ice = { |freq=440, frost=0.5, drift=0.4, level=0.12|
        ~addLayer.value(\space_ice, \high, freq, false, [\freq, freq, \frost, frost, \drift, drift, \level, level]);
    };

    ~abyss = { |freq=65, metal=0.5, depth=0.5, level=0.22, followChords=true|
        ~addLayer.value(\space_abyss, \low, freq, followChords, [\freq, freq, \metal, metal, \depth, depth, \level, level]);
    };

    ~comet = { |freq=180, speed=0.25, tail=0.6, level=0.16|
        ~addLayer.value(\space_comet, \air, freq, false, [\freq, freq, \speed, speed, \tail, tail, \level, level]);
    };

    ~sanitizeDurs = { |durs, fallback|
        var list = (durs ?? fallback).asArray;
        if (list.isEmpty) { list = fallback; };
        list.collect({ |d|
            var val = try { d.asFloat } { 1.0 };
            if (val.isNil or: { val.isNaN }) { 1.0 } { val.clip(0.125, 64.0) };
        });
    };

    ~resolveVoice = { |voice, fallback|
        switch(voice,
            \bell,    \space_bell,
            \swell,   \space_swell,
            \keys,    \space_keys,
            \brass,   \space_brass,
            \organ,   \space_organ,
            \glass,   \space_glass,
            \pluck,   \space_pluck,
            \marimba, \space_marimba,
            \flute,   \space_flute,
            fallback
        );
    };

    ~motif = { |notes, durs, voice=\bell, release=4.5, level=0.15, tone=0.5, panSpread=0.6, followChords=false|
        var inst, nList, dList, spread, baseAmp, baseTone, atkBase, useHold, isKeys, motifIdx, motifStep, p, startFn;
        nList = (notes ?? { [60, 64, 67, 71] }).asArray;
        if (nList.isEmpty) { nList = [Rest(1.0)]; };
        dList = ~sanitizeDurs.value(durs, [2.5, 2.0, 3.0, 3.5]);
        spread = panSpread.asFloat.clip(0.0, 0.9);
        baseAmp = level.asFloat.clip(0.0, 0.5);
        baseTone = tone.asFloat.clip(0.0, 1.0);
        inst = ~resolveVoice.value(voice, \space_bell);
        atkBase = switch(inst,
            \space_bell,    0.08,
            \space_pluck,   0.008,
            \space_marimba, 0.008,
            \space_keys,    0.018,
            \space_flute,   0.28,
            0.65
        );
        isKeys = (inst == \space_keys);
        useHold = [\space_swell, \space_glass, \space_brass, \space_organ, \space_flute, \space_keys].includes(inst);
        motifIdx = if (~pendingMotifFns.notNil) { ~pendingMotifFns.size } { 0 };
        motifStep = if (~resumePos) { (~savedMotifSteps[motifIdx] ? 0) } { 0 };

        p = Pbind(
            \instrument, inst,
            \out, ~masterBus,
            \group, ~layerGroup,
            \rawNote, Pseq(nList.rotate(motifStep), inf),
            \dur, Pseq(dList.rotate(motifStep), inf),
            \midinote, Pfunc({ |ev|
                var raw, mShift, soundingPool;
                raw = ev[\rawNote];
                ~savedMotifSteps[motifIdx] = motifStep;
                motifStep = motifStep + 1;
                if (raw.isNumber.not) {
                    raw;
                } {
                    if (followChords and: { ~currentChordPool.notNil }) {
                        mShift = if (~blockShiftMotif) { ~blockSemi + ~blockMotifOct } { 0 };
                        soundingPool = if (~blockShiftChords) { (~currentChordPool + ~blockSemi) % 12 } { ~currentChordPool };
                        ~snapNoteToPool.value(raw + mShift, soundingPool) - mShift;
                    } {
                        raw;
                    };
                };
            }),
            \ctranspose, Pfunc({ if (~blockShiftMotif) { ~blockSemi + ~blockMotifOct } { 0 } }),
            \amp, Pfunc({
                if (~arcActive) {
                    (baseAmp * ~currentArcEnergy.value.clip(0.0, 1.0).linlin(0.0, 1.0, 0.25, 1.05)).clip(0.0, 0.5);
                } {
                    baseAmp;
                };
            }),
            \release, release.asFloat.clip(0.4, 12.0),
            \tone, Pfunc({
                if (~arcActive) {
                    (baseTone * ~currentArcEnergy.value.clip(0.0, 1.0).linlin(0.0, 1.0, 0.45, 1.12)).clip(0.0, 1.0);
                } {
                    baseTone;
                };
            }),
            \attack, Pfunc({ |ev|
                var stepSec;
                stepSec = ev[\dur].asFloat / TempoClock.default.tempo.max(0.2);
                if (atkBase <= 0.09) {
                    atkBase;
                } {
                    if (inst == \space_flute) {
                        (stepSec * 0.25).clip(0.08, atkBase);
                    } {
                        (stepSec * 0.35).clip(0.12, atkBase);
                    };
                };
            }),
            \hold, if (useHold) {
                Pfunc({ |ev|
                    var stepSec;
                    stepSec = ev[\dur].asFloat / TempoClock.default.tempo.max(0.2);
                    if (isKeys) {
                        (stepSec * 0.22).clip(0.08, 1.4);
                    } {
                        (stepSec * 0.28).clip(0.12, 2.5);
                    };
                })
            } { 0.1 },
            \pan, Pwhite(spread.neg, spread)
        );

        startFn = {
            var stream = EventStreamPlayer(p.asStream);
            // Offset by +2ms so ~blocks/+0ms and ~chords/+1ms always update state first on shared beats
            TempoClock.default.sched(0.002, { stream.play(TempoClock.default, quant: 0); nil });
            stream;
        };

        if (~pendingMotifFns.notNil) {
            ~pendingMotifFns.add(startFn);
            nil;
        } {
            var pl = startFn.value;
            ~activePlayers.add(pl);
            pl;
        };
    };

    ~chords = { |progression, durs, level=0.09, tone=0.45, attack=2.2, release=4.0, followBass=false, voice=\swell|
        var inst, holdFrac, progList, dList, baseAmp, baseTone, firstInfo, chordStep, p, startFn;
        progList = (progression ?? { [[57, 64, 69], [53, 60, 67]] });
        if (progList.isCollection.not or: { progList.isEmpty }) {
            progList = [[57, 64, 69]];
        };
        dList = ~sanitizeDurs.value(durs, [8.0, 8.0]);
        baseAmp = level.asFloat.clip(0.0, 0.35);
        baseTone = tone.asFloat.clip(0.0, 1.0);
        inst = ~resolveVoice.value(voice, \space_swell);
        holdFrac = if (inst == \space_keys) { 0.36 } { 0.45 };
        chordStep = if (~resumePos) { ~savedChordStep } { 0 };

        ~followBassActive = followBass;
        firstInfo = ~detectChordInfo.value(progList.wrapAt(chordStep));
        if (firstInfo.notNil) {
            ~currentChordRootPc = firstInfo[\rootPc];
            ~currentChordPool = firstInfo[\pool];
        };
        if (~pendingSynths.notNil) {
            ~updateLayerStates.value(~pendingSynths);
        };

        p = Pbind(
            \instrument, inst,
            \out, ~masterBus,
            \group, ~layerGroup,
            \rawChord, Pseq(progList.rotate(chordStep), inf),
            \midinote, Pfunc({ |ev|
                var ch, info;
                ch = ev[\rawChord];
                ~savedChordStep = chordStep;
                chordStep = chordStep + 1;
                ("SPACE_CHORD: " ++ ((~savedChordStep % progList.size) + 1) ++ "/" ++ progList.size).postln;
                info = ~detectChordInfo.value(ch);
                if (info.notNil) {
                    ~currentChordRootPc = info[\rootPc];
                    ~currentChordPool = info[\pool];
                    if (~followBassActive) {
                        ~updateLayerStates.value(~activeSynths);
                    };
                };
                ch;
            }),
            \ctranspose, Pfunc({ if (~blockShiftChords) { ~blockSemi } { 0 } }),
            \dur, Pseq(dList.rotate(chordStep), inf),
            \amp, Pfunc({
                if (~arcActive) {
                    (baseAmp * ~currentArcEnergy.value.linlin(0.0, 1.0, 0.42, 1.05)).clip(0.0, 0.35);
                } {
                    baseAmp;
                };
            }),
            \tone, Pfunc({
                if (~arcActive) {
                    (baseTone * ~currentArcEnergy.value.linlin(0.0, 1.0, 0.60, 1.15)).clip(0.0, 1.0);
                } {
                    baseTone;
                };
            }),
            \attack, attack.asFloat.clip(0.01, 6.0),
            \hold, Pkey(\dur) * Pfunc({ holdFrac / TempoClock.default.tempo.max(0.2) }),
            \release, release.asFloat.clip(0.5, 10.0),
            \pan, Pseq([[-0.38, 0.0, 0.38], [0.38, 0.0, -0.38]], inf)
        );

        startFn = {
            var stream = EventStreamPlayer(p.asStream);
            // Offset by +1ms so ~blocks/+0ms updates first and ~motif/+2ms reads the new chord
            TempoClock.default.sched(0.001, { stream.play(TempoClock.default, quant: 0); nil });
            stream;
        };

        if (~pendingMotifFns.notNil) {
            ~pendingChordFn = startFn;
            nil;
        } {
            var pl = startFn.value;
            ~activePlayers.add(pl);
            pl;
        };
    };

    ~blocks = { |semis, motifOcts, blockBeats=16, shiftLayers=true, shiftChords=true, shiftMotif=true|
        var sList, oList;
        sList = (semis ?? { [0, 0, -5, 0] }).asArray;
        if (sList.isEmpty) { sList = [0]; };
        oList = (motifOcts ?? { [0, -12, -12, 0] }).asArray;
        if (oList.isEmpty) { oList = [0]; };
        ~blocksActive = true;
        ~blockSemisList = sList;
        ~blockOctsList = oList;
        ~blockBeats = blockBeats.asFloat.clip(4.0, 256.0);
        ~blockShiftLayers = shiftLayers;
        ~blockShiftChords = shiftChords;
        ~blockShiftMotif = shiftMotif;
        ~blockSemi = sList[0];
        ~blockMotifOct = oList[0];
        if (~pendingSynths.notNil) {
            ~updateLayerStates.value(~pendingSynths);
        } {
            ~updateLayerStates.value(~activeSynths);
        };
    };

    ~arc = { |energy, glide=6.0|
        var eList;
        eList = (energy ?? { [0.68, 1.0, 0.44, 0.84] }).asArray;
        if (eList.isEmpty) { eList = [1.0]; };
        eList = eList.collect({ |x|
            var v = try { x.asFloat } { 1.0 };
            if (v.isNil or: { v.isNaN }) { 1.0 } { v.clip(0.05, 1.0) };
        });
        ~arcActive = true;
        ~arcEnergyList = eList;
        ~arcEnergyPrev = eList[0];
        ~arcEnergy = eList[0];
        ~arcStepTime = Main.elapsedTime;
        ~arcGlide = glide.asFloat.clip(0.5, 60.0);
        if (~pendingSynths.notNil) {
            ~updateLayerStates.value(~pendingSynths);
        } {
            ~updateLayerStates.value(~activeSynths);
        };
    };

    ~startMacroRoutine = { |startIdx=0|
        var idx = startIdx;
        Routine({
            var blockCount;
            loop {
                ~savedMacroIdx = idx;
                if (~blocksActive) {
                    ~blockSemi = ~blockSemisList.wrapAt(idx);
                    ~blockMotifOct = ~blockOctsList.wrapAt(idx);
                };
                if (~arcActive) {
                    ~arcEnergyPrev = if (idx == startIdx) {
                        ~arcEnergyList.wrapAt(idx);
                    } {
                        ~currentArcEnergy.value;
                    };
                    ~arcEnergy = ~arcEnergyList.wrapAt(idx);
                    ~arcStepTime = Main.elapsedTime;
                    if (~masterSynth.notNil) {
                        ~masterSynth.set(\arcSpace, ~arcEnergy, \arcGlide, ~arcGlide);
                    };
                };
                blockCount = ~blockSemisList.size.max(~arcEnergyList.size).max(1);
                ("SPACE_STATE: block=" ++ ((idx % blockCount) + 1) ++ "/" ++ blockCount ++ " semi=" ++ ~blockSemi ++ " oct=" ++ ~blockMotifOct ++ " energy=" ++ ~arcEnergy.round(0.01)).postln;
                ~updateLayerStates.value(~activeSynths);
                ~blockBeats.wait;
                idx = idx + 1;
            }
        }).play(TempoClock.default);
    };

    // --- Safe Hot-Reload ---
    patchPath = "SPACE_PATCH".getenv;
    if (patchPath.isNil or: { patchPath.isEmpty }) {
        patchPath = (Platform.userHomeDir +/+ "audio-as-code/patch.scd");
    };

    ~loadPatch = { |preservePos=false|
        var compiled, ok, oldSynths, oldPlayers, prevState, newPlayers;
        if (File.exists(patchPath).not) {
            "SPACE_PATCH_ERROR: file not found (keeping previous sound)".postln;
            false;
        } {
            compiled = try {
                thisProcess.interpreter.compileFile(patchPath);
            } { |err|
                ("SPACE_PATCH_ERROR: " ++ err.errorString ++ " (keeping previous sound)").postln;
                nil;
            };

            if (compiled.isNil) {
                "SPACE_PATCH_ERROR: syntax error (keeping previous sound)".postln;
                false;
            } {
                prevState = (
                    tempo: TempoClock.default.tempo,
                    blocksActive: ~blocksActive,
                    blockSemisList: ~blockSemisList,
                    blockOctsList: ~blockOctsList,
                    blockBeats: ~blockBeats,
                    blockShiftLayers: ~blockShiftLayers,
                    blockShiftChords: ~blockShiftChords,
                    blockShiftMotif: ~blockShiftMotif,
                    blockSemi: ~blockSemi,
                    blockMotifOct: ~blockMotifOct,
                    arcActive: ~arcActive,
                    arcEnergyList: ~arcEnergyList,
                    arcEnergy: ~arcEnergy,
                    arcEnergyPrev: ~arcEnergyPrev,
                    arcStepTime: ~arcStepTime,
                    arcGlide: ~arcGlide,
                    followBassActive: ~followBassActive,
                    currentChordRootPc: ~currentChordRootPc,
                    currentChordPool: ~currentChordPool
                );

                TempoClock.default.tempo = 1.0;
                ~blocksActive = false;
                ~blockSemisList = [0];
                ~blockOctsList = [0];
                ~blockBeats = 24.0;
                ~blockShiftLayers = false;
                ~blockShiftChords = true;
                ~blockShiftMotif = true;
                ~blockSemi = 0;
                ~blockMotifOct = 0;
                ~arcActive = false;
                ~arcEnergyList = [1.0];
                ~arcEnergy = 1.0;
                ~arcEnergyPrev = 1.0;
                ~arcStepTime = Main.elapsedTime;
                ~arcGlide = 6.0;
                ~followBassActive = false;
                ~currentChordRootPc = nil;
                ~currentChordPool = nil;

                ~pendingSynths = List.new;
                ~pendingChordFn = nil;
                ~pendingMotifFns = List.new;
                ~pendingSpace = ~defaultSpace.copy;
                ok = true;
                ~resumePos = preservePos;
                try {
                    compiled.value;
                } { |err|
                    ok = false;
                    ("SPACE_PATCH_ERROR: " ++ err.errorString ++ " (keeping previous sound)").postln;
                };
                ~resumePos = false;

                if (ok) {
                    oldSynths = ~activeSynths;
                    oldPlayers = ~activePlayers;
                    if (preservePos.not) {
                        ~savedMacroIdx = 0;
                        ~savedChordStep = 0;
                        ~savedMotifSteps = Dictionary.new;
                    };
                    if (~blocksActive) {
                        ~blockSemi = ~blockSemisList.wrapAt(~savedMacroIdx);
                        ~blockMotifOct = ~blockOctsList.wrapAt(~savedMacroIdx);
                    };
                    if (~arcActive) {
                        ~arcEnergy = ~arcEnergyList.wrapAt(~savedMacroIdx);
                        ~arcEnergyPrev = ~arcEnergy;
                        ~arcStepTime = Main.elapsedTime;
                    };
                    ~activeSynths = ~pendingSynths;
                    ~updateLayerStates.value(~activeSynths);
                    ~applySpace.value(~pendingSpace);

                    ~macroRoutine = nil;
                    newPlayers = List.new;
                    if (~blocksActive or: { ~arcActive }) {
                        ~macroRoutine = ~startMacroRoutine.value(~savedMacroIdx);
                        newPlayers.add(~macroRoutine);
                    };
                    if (~pendingChordFn.notNil) {
                        newPlayers.add(~pendingChordFn.value);
                    };
                    ~pendingMotifFns.do({ |fn|
                        newPlayers.add(fn.value);
                    });
                    ~activePlayers = newPlayers;

                    ~pendingSynths = nil;
                    ~pendingChordFn = nil;
                    ~pendingMotifFns = nil;
                    ~pendingSpace = nil;

                    oldPlayers.do({ |pl|
                        try { pl.stop; } {};
                    });
                    oldSynths.do({ |item|
                        try { item[\synth].set(\gate, 0); } {};
                    });
                    ("SPACE_PATCH_LOADED: " ++ patchPath).postln;
                    true;
                } {
                    TempoClock.default.tempo = prevState[\tempo];
                    ~blocksActive = prevState[\blocksActive];
                    ~blockSemisList = prevState[\blockSemisList];
                    ~blockOctsList = prevState[\blockOctsList];
                    ~blockBeats = prevState[\blockBeats];
                    ~blockShiftLayers = prevState[\blockShiftLayers];
                    ~blockShiftChords = prevState[\blockShiftChords];
                    ~blockShiftMotif = prevState[\blockShiftMotif];
                    ~blockSemi = prevState[\blockSemi];
                    ~blockMotifOct = prevState[\blockMotifOct];
                    ~arcActive = prevState[\arcActive];
                    ~arcEnergyList = prevState[\arcEnergyList];
                    ~arcEnergy = prevState[\arcEnergy];
                    ~arcEnergyPrev = prevState[\arcEnergyPrev];
                    ~arcStepTime = prevState[\arcStepTime];
                    ~arcGlide = prevState[\arcGlide];
                    ~followBassActive = prevState[\followBassActive];
                    ~currentChordRootPc = prevState[\currentChordRootPc];
                    ~currentChordPool = prevState[\currentChordPool];

                    ~pendingSynths.do({ |item|
                        try { item[\synth].free; } {};
                    });
                    ~pendingSynths = nil;
                    ~pendingChordFn = nil;
                    ~pendingMotifFns = nil;
                    ~pendingSpace = nil;
                    false;
                };
            };
        };
    };

    // --- Render Mode vs Live Edit/Play Mode ---
    renderSecStr = "SPACE_RENDER_SEC".getenv;
    renderOut = "SPACE_RENDER_OUT".getenv;

    if (renderSecStr.notNil and: { renderSecStr.isEmpty.not } and: { renderOut.notNil } and: { renderOut.isEmpty.not }) {
        var renderSec = renderSecStr.asFloat.max(4.0);
        s.recHeaderFormat = "wav";
        s.recSampleFormat = "int16";
        s.prepareForRecord(renderOut, 2);
        s.sync;
        s.record;
        ("SPACE_RENDER_START: " ++ renderOut ++ " (" ++ renderSec ++ "s)").postln;
        ~loadPatch.value;
        (renderSec - 2.5).max(1.0).wait;
        ~activePlayers.do({ |pl| try { pl.stop; } {}; });
        ~activeSynths.do({ |item| try { item[\synth].set(\gate, 0); } {}; });
        3.0.wait;
        s.stopRecording;
        0.5.wait;
        s.quit;
        0.5.wait;
        "SPACE_RENDER_DONE".postln;
        0.exit;
    } {
        renderReqPath = "SPACE_RENDER_REQ".getenv;
        ctrlReqPath = "SPACE_CTRL_REQ".getenv;
        ~loadPatch.value(false);
        lastContent = try { File.readAllString(patchPath); } { nil };
        "SPACE_ENGINE_READY".postln;

        pollRoutine = Routine({
            loop {
                var curContent, reqRaw, reqLines, recSec, recOut, ctrlCmd;
                0.35.wait;
                if (recActive.not and: { ctrlReqPath.notNil } and: { ctrlReqPath.isEmpty.not } and: { File.exists(ctrlReqPath) }) {
                    ctrlCmd = try { File.readAllString(ctrlReqPath).stripWhiteSpace; } { "" };
                    try { File.delete(ctrlReqPath); } {};
                    switch(ctrlCmd,
                        "resetpos", {
                            ~savedMacroIdx = 0;
                            ~savedChordStep = 0;
                            ~savedMotifSteps = Dictionary.new;
                        },
                        "pause", {
                            if (~paused.not) {
                                ~paused = true;
                                ~activePlayers.do({ |pl| try { pl.stop; } {}; });
                                ~activeSynths.do({ |item| try { item[\synth].set(\gate, 0); } {}; });
                                ~activePlayers = List.new;
                                ~activeSynths = List.new;
                                ~macroRoutine = nil;
                                "SPACE_PAUSED".postln;
                            };
                        },
                        "resume", {
                            if (~paused) {
                                ~paused = false;
                                ~loadPatch.value(true);
                                "SPACE_RESUMED".postln;
                            };
                        },
                        "restart", {
                            ~paused = false;
                            ~savedMacroIdx = 0;
                            ~savedChordStep = 0;
                            ~savedMotifSteps = Dictionary.new;
                            lastContent = try { File.readAllString(patchPath); } { lastContent };
                            ~loadPatch.value(false);
                            "SPACE_RESTARTED".postln;
                        },
                        "nextblock", {
                            ~paused = false;
                            ~savedMacroIdx = ~savedMacroIdx + 1;
                            ~savedChordStep = 0;
                            ~savedMotifSteps = Dictionary.new;
                            ~loadPatch.value(true);
                            "SPACE_NEXT_BLOCK".postln;
                        }
                    );
                };
                if (recActive.not and: { File.exists(patchPath) }) {
                    curContent = try { File.readAllString(patchPath); } { nil };
                    if (curContent.notNil and: { curContent.isEmpty.not } and: { curContent != lastContent }) {
                        lastContent = curContent;
                        if (~paused.not) {
                            ~loadPatch.value(true);
                        };
                    };
                };
                if (renderReqPath.notNil and: { renderReqPath.isEmpty.not } and: { File.exists(renderReqPath) } and: { recActive.not }) {
                    reqRaw = try { File.readAllString(renderReqPath); } { nil };
                    try { File.delete(renderReqPath); } {};
                    if (reqRaw.notNil) {
                        reqLines = reqRaw.split($\n).collect({ |l| l.stripWhiteSpace }).select({ |l| l.isEmpty.not });
                        if (reqLines.size >= 2) {
                            recSec = reqLines[0].asFloat.clip(4.0, 3600.0);
                            recOut = reqLines[1];
                            recActive = true;
                            Routine({
                                var fadeSec, holdSec;
                                ~paused = false;
                                ~activePlayers.do({ |pl| try { pl.stop; } {}; });
                                ~activeSynths.do({ |item| try { item[\synth].set(\gate, 0); } {}; });
                                ~activePlayers = List.new;
                                ~activeSynths = List.new;
                                ~macroRoutine = nil;
                                if (~masterSynth.notNil) {
                                    try { ~masterSynth.set(\level, 0.0); } {};
                                };
                                0.15.wait;
                                try { ~layerGroup.freeAll; } {};
                                try { ~masterSynth.free; } {};
                                ~masterSynth = Synth(\space_master, [\inBus, ~masterBus], ~fxGroup);
                                ~savedMacroIdx = 0;
                                ~savedChordStep = 0;
                                ~savedMotifSteps = Dictionary.new;
                                lastContent = try { File.readAllString(patchPath); } { lastContent };
                                s.recHeaderFormat = "wav";
                                s.recSampleFormat = "int16";
                                s.prepareForRecord(recOut, 2);
                                s.sync;
                                s.record;
                                ("SPACE_REC_START: " ++ recOut ++ " (" ++ recSec ++ "s)").postln;
                                ~loadPatch.value(false);
                                fadeSec = if (recSec >= 6.0) { 2.0 } { 0.8 };
                                holdSec = (recSec - fadeSec).max(1.0);
                                holdSec.wait;
                                ~activePlayers.do({ |pl| try { pl.stop; } {}; });
                                ~activeSynths.do({ |item| try { item[\synth].set(\gate, 0); } {}; });
                                if (~masterSynth.notNil) {
                                    try { ~masterSynth.set(\level, 0.0); } {};
                                };
                                (recSec - holdSec).max(0.2).wait;
                                s.stopRecording;
                                s.sync;
                                0.2.wait;
                                ("SPACE_REC_DONE: " ++ recOut).postln;
                                ~loadPatch.value(false);
                                recActive = false;
                            }).play(AppClock);
                        };
                    };
                };
            }
        }).play(AppClock);
    };
});
