# Mistral 5 Nano on two GPUs with unequal PCIe links

A small local patch for [Basalt](https://github.com/jesdga95/basalt), with the settings, speed logs and benchmark scores behind it. It makes `--gpu-mode tensor` faster when one of the two cards sits in a slow slot.

**This is not official Basalt.** The change was written by Claude (an AI model) as a local experiment, and AI-reviewed. The Basalt project has not reviewed it. Use it at your own risk.

## Results

| Benchmark | This setup | 95% margin | Published, same model |
|---|---|---|---|
| GPQA Diamond | 91.9% (182 of 198) | 87.3-95.0 | 90.9 |
| LiveCodeBench v6 | 93.1% (163 of 175) | 88.4-96.0 | 92.0 |

The scores match the published ones; the differences are within the margin of error. One full run of each, thinking on at high effort, no answers cut off or repeated. The published scores are from [mistral-5-nano-benchmarks](https://github.com/ErwanLorteau/mistral-5-nano-benchmarks), and LiveCodeBench used the same 175 questions. Scoring the published LiveCodeBench answers here gave the same verdict on 174 of 175 and one extra pass.

Writing speed in tokens/s, `basalt-bench`, thinking off, medians. Patched: five rounds, lowest-highest in brackets. One card: the medians of two rounds of testing, with five and four counted runs.

| Test | Patched, two cards | Official, fast card alone |
|---|---|---|
| Conversation | 198 (183-202) | 98-102 |
| Prose | 192 (181-193) | 104 |
| Structured text | 615 (607-624) | 413-418 |

As a chat server on other prompts, the patched setup gave 158-178 tokens/s.

Time to first token:

| Prompt tokens | Patched, two cards | Official, fast card alone |
|---|---|---|
| 2,811 | 4.36 s | 3.5 s |
| 14,856 | 14.5 s | 4.0 s |
| 59,331 | 46.3 s | 11.5-13.0 s |

**If you mostly read long texts, one card is better.** The patched setup is about 3.5-4 times slower there.

Official Basalt on two cards was measured only in an earlier round: 103 conversation, 117 prose, 376 structured. In that round, an almost identical patched setting gave 193, 194 and 613.

## Hardware and software

- 2 x RTX 5060 Ti 16 GB: one on PCIe 4.0 x8, one on PCIe 3.0 x2, no direct card-to-card transfer
- 150 W limit per card, **overclocked**: core +350, memory +4400
- Ryzen 7 5700X, 64 GB DDR4-3600, Linux, NVIDIA driver 620.85.02, CUDA 13.5
- Basalt commit `bba3adc26ea5d5b5ad015f1b0e5505b1e4b463bd`, a development build after v0.10.0
- `Mistral-5-Nano-Preview-MXFP4.basalt` from [jesdga/Mistral-5-Nano-Basalt](https://huggingface.co/jesdga/Mistral-5-Nano-Basalt), 59.2 GB. Model files are not included here.

## What the patch does

All three parts are off unless their variable is set.

- `BASALT_TP_COLD_R1=112`: the card on the slow link takes 112 of 512 experts per layer when reading a prompt, not 256.
- `BASALT_TP_HOST_BF16=1`: the sums the cards exchange while writing travel in 16-bit instead of 32-bit format. Basalt already does this for directly linked cards.
- `BASALT_TP_PROMOTE_R1=0`: while writing, no expert is swapped onto the slow card.

It also adds one log line at shutdown and an unused test variable, `BASALT_CHUNK_FROM`.

## Use it

```sh
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout bba3adc26ea5d5b5ad015f1b0e5505b1e4b463bd
git apply /path/to/basalt-mistral5-slow-link.patch
```

Build Basalt as its own documentation describes. The exact commands are in [COMMANDS.md](COMMANDS.md). List the fast card first in `--gpu`. Two-card mode needed about 56 GB of free RAM on this PC.

## Accuracy check

The patched build was compared with unpatched Basalt on 35 made-up texts of 200 to 120,000 tokens. The limits were fixed beforehand.

| | Official against itself | Patched against official |
|---|---|---|
| Mean change in log probability | 0.0224 | 0.0216 |
| Clear token choices that changed | 1 of 806 | 0 of 755 |
| Hidden codes found in long texts | 5 of 5 | 5 of 5 |

This shows only that the patch differs from official Basalt no more than two official runs differ from each other. It is not a comparison with the full-precision model, nor Basalt's own quality suite. `compare_builds.py` is a stand-alone version of the check; that version has been tried only against a stand-in server, not a real model.

## Limits

- Tested on one PC. The best values depend on your slots and cards.
- The patched two-card mode can't read pictures.
- Several patched settings were equal within the noise. 112 was the one checked and benchmarked.
- One official one-card run ran short of display-card memory; it is marked as not counted in the logs.
- A nightly backup ran for 27 seconds during one GPQA question, which finished normally.

## Files

- `basalt-mistral5-slow-link.patch`: the change
- `COMMANDS.md`: exact commands
- `compare_builds.py`: accuracy check
- `results/`: raw speed logs and benchmark summaries, without benchmark questions or answers

## Licence

MIT, like Basalt. `LICENSE` is Basalt's own licence text with its copyright line.
