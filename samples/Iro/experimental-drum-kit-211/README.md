# IRO Experimental Drum Kit

Seed: 211
Assets: 96 · instruments: 12

Source audio was indexed and SHA-256 verified before and after generation. Original source samples are read-only inputs; new audio lives in this directory.

| Instrument        |     MIDI | Variants | Main method                                                               |
| ----------------- | -------: | -------: | ------------------------------------------------------------------------- |
| kick              |  36 (C2) |        8 | Sub oscillator + descending pitch/FM + transient noise + soft clipping    |
| sub_kick          |  35 (B1) |        8 | Long sub body + two-stage pitch dive + boundary click                     |
| snare             |  38 (D2) |        8 | Filtered noise + detuned membrane body + inharmonic resonances            |
| rim_click         | 37 (C#2) |        8 | Impulse burst + high inharmonic partials + sample-rate reduction          |
| closed_hat        | 42 (F#2) |        8 | Spectrally tilted noise + inharmonic partial spray + short gated envelope |
| open_hat          | 46 (A#2) |        8 | Open noise wash + metallic sidebands + evolving spectral tilt             |
| metallic_ping     | 51 (D#3) |        8 | Stiff-string ratios + beating partials + noisy excitation                 |
| glitch_tom        |  45 (A2) |        8 | FM tom body + phase resets + fractional sub partial                       |
| phase_click       | 39 (D#2) |        8 | Phase discontinuity + short carrier burst + quantization residue          |
| granular_shaker   | 70 (A#4) |        8 | Source-derived micrograins + stochastic envelope + fine noise             |
| residue_snap      | 75 (D#5) |        8 | Quantization-error impulse + sample-and-hold bursts                       |
| hybrid_percussion |  60 (C4) |        8 | Cross-family composite: resonator + grain cloud + phase tear + residue    |

Articulations: core, ghost, hard_hit, metallic, phase_fracture, granular_hybrid, quantized_residue, reverse_tail, long_decay, noise_mutation.

Files: drum-kit.json (equations and provenance), drum-kit-index.csv (flat sample index), drum-map.json (MIDI-note and articulation mapping), source-assets-index.json/csv (hashes of the protected original library).
