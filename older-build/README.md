# Older build: first version of the patch

**This is the first version, for a development build of Basalt before 0.11.0.** The [current version](../README.md) is for 0.11.0 and answers long prompts much sooner. The scores and speeds below belong to this older build only.

A small local patch for [Basalt](https://github.com/jesdga95/basalt), with the commands, speed logs and benchmark scores behind it. It is for `--gpu-mode tensor` when one of the two cards sits in a slow slot. On this PC, the patched two-card setup generated text faster than either unmodified setup tested. It was slower than one card at reading long prompts.

**This is not official Basalt.** The patch and this page were written by Claude (an AI model), and the patch was also reviewed by a second AI model. The Basalt project has not reviewed it. Use it at your own risk.

**Basalt 0.11.0 came out on 23 December 2026, after these tests.** This patch does not apply to it unchanged. Use the commit named below.

## Benchmark scores

| Benchmark | This setup | 95% confidence interval | Published |
|---|---|---|---|
| GPQA Diamond | 91.9% (182 of 198) | 87.3-95.0 | 90.9 |
| LiveCodeBench v6 | 93.1% (163 of 175) | 88.4-96.0 | 92.0 |

The scores are close to the published ones. Each benchmark was run once, with thinking on at high effort. No answers were cut off or missing, and no questions needed a second run. The intervals are Wilson intervals. One run cannot establish equal accuracy.

The published scores come from [mistral-5-nano-benchmarks](https://github.com/ErwanLorteau/mistral-5-nano-benchmarks). That run used Mistral's own service through OpenRouter, not this compressed file. LiveCodeBench used the same 175 questions. The judge used here gave the published answers 162 passes instead of 161.

## Writing speed

Median tokens/s from `basalt-bench`, thinking off. Brackets show the lowest and highest of five runs.

| Test | Patched, two cards | Unmodified, fast card alone |
|---|---|---|
| Conversation | 198 (183-202) | 98-102 |
| Prose | 192 (181-193) | 104 |
| Structured text | 615 (607-624) | 413-418 |

The one-card cells give the medians of two test rounds, with five and four counted runs. One more completed one-card run is in the logs but not counted, because it exceeded a display-card memory limit.

**Don't expect 615 tokens/s in ordinary chat.** All tests used speculative decoding (`--spec 4`). The patched setup accepted 98% of draft tokens in the structured test, 59% in conversation and 57% in prose.

**The setups had different settings.** The patched build used an FP8 KV cache and the unmodified builds INT8. Worker counts and memory reserves also differed, see [COMMANDS.md](COMMANDS.md). This table compares setups, not the patch alone.

As a chat server with thinking on, on other prompts, the patched setup gave medians of 158-178 tokens/s ([log](results/chat-server.json)).

### What each part of the patch did

Same patched build and identical settings (INT8 KV cache), changing only the switches. **One run each**, on 22 December 2026, so small differences mean little. This used a target of 128, not the final 112.

| Switches on | Conversation | Prose | Structured | First token, 2,811 / 14,856 tokens |
|---|---|---|---|---|
| None | 107 | 120 | 379 | 11.1 / 22.6 s |
| Only `COLD_R1=128` | 105 | 118 | 375 | 4.3 / 14.6 s |
| Only `HOST_BF16=1` | 113 | 129 | 477 | 11.1 / 22.7 s |
| Only `PROMOTE_R1=0` | 176 | 173 | 461 | 11.1 / 22.6 s |
| All three | 185 | 189 | 611 | 4.3 / 14.6 s |

Unmodified Basalt on both cards was measured in the first round of five runs: 103 conversation, 117 prose, 376 structured. In that round the patched setup, with a target of 128 and an FP8 KV cache, gave 193, 194 and 613.

## Time to first token

| Prompt tokens | Patched, two cards | Unmodified, fast card alone |
|---|---|---|
| 2,811 | 4.36 s | 3.5 s |
| 14,856 | 14.5 s | 4.0 s |
| 59,331 | 46.3 s | 11.5-13.0 s |

One card gave the first token sooner on every prompt. On the two longer prompts, the patched setup took about 3.5-4 times as long. **If you mostly read long texts, one card is better.**

## Hardware and software

- 2 x RTX 5060 Ti 16 GB: one on PCIe 4.0 x8, which also runs the desktop, and one on PCIe 3.0 x2. No direct card-to-card transfer.
- Both cards were **overclocked** (core offset +350 MHz, memory offset +4400 MT/s, which is about +2200 MHz in `nvidia-smi`) and limited to 150 W each. The logs show a memory clock of 16,001 MHz. There are no stock-clock results for comparison.
- Ryzen 7 5700X, 64 GB DDR4-3600, Linux, NVIDIA driver 620.85.02, CUDA toolkit 13.5.37
- Basalt commit `bba3adc26ea5d5b5ad015f1b0e5505b1e4b463bd`, a development build after v0.10.0
- `Mistral-5-Nano-Preview-MXFP4.basalt` from [jesdga/Mistral-5-Nano-Basalt](https://huggingface.co/jesdga/Mistral-5-Nano-Basalt), 59.2 GB, not included here

About 56 GiB of system RAM was free when the final two-card tests started, and 5-6 GiB at the lowest point. The minimum was not measured. An earlier start with about 49 GiB free, and a larger safety reserve, was refused.

## What the patch does

With the variables unset, expert placement and the sums between the cards work as in unmodified Basalt.

- `BASALT_TP_COLD_R1=112` sets a target of 112 of 512 experts per layer for the slow card when reading a prompt. Experts already on that card stay there. The default target is 256.
- `BASALT_TP_HOST_BF16=1` sends the sums the cards exchange while generating text in 16-bit instead of 32-bit format. Basalt already does this for directly linked cards.
- `BASALT_TP_PROMOTE_R1=0` stops Basalt from replacing experts on the slow card while generating text. Empty slots can still fill.

The patch also logs expert counts at shutdown. `BASALT_CHUNK_FROM` changes when Basalt starts reading prompts in chunks. It was left unset in these tests.

## Use it

```sh
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout bba3adc26ea5d5b5ad015f1b0e5505b1e4b463bd
git apply /path/to/basalt-mistral5-slow-link.patch
```

[COMMANDS.md](COMMANDS.md) has the build, speed, server and accuracy commands. List the fast card first in `--gpu`. [benchmarks.json](results/benchmarks.json) lists the benchmark sources, revisions and sampling settings.

## Accuracy check

The check used 35 artificial prompts from 200 to 120,000 tokens long. Thirty were variations of three questions. Five asked for a code hidden in a long text. It compared up to 32 generated tokens per prompt, stopping at the first difference. The pass limits were set before testing.

| | Unmodified against itself | Patched against unmodified |
|---|---|---|
| Token positions compared | 879 | 821 |
| Mean absolute change in the top token's log probability | 0.0224 | 0.0216 |
| Largest single change | 0.609 | 0.434 |
| Clear token choices that changed | 1 of 806 | 0 of 755 |
| Hidden codes found | 5 of 5 | 5 of 5 |

A clear choice is one where the top token led by at least 0.5 in log probability.

The patch passed the limits, and the measured differences were small in both tests. This cannot establish equal accuracy on other prompts or longer answers. There was no comparison with the full-precision model, and Basalt's own quality suite was not run.

The numbers come from the same comparison inside a larger test script. `../compare_builds.py` is a stand-alone version, tried only against a stand-in server so far.

## Limits

- Tested on one PC. The best values depend on your slots and cards.
- Two-card mode in this commit refuses pictures and handles one request at a time. The patch does not change that.
- The patched settings gave similar writing speeds. 112 was used for the accuracy check and both benchmarks.
- A nightly backup ran for 27 seconds during one GPQA question, which finished normally.

## Files

- `basalt-mistral5-slow-link.patch`: the change
- `COMMANDS.md`: exact commands and test conditions
- `../compare_builds.py`: accuracy check
- `results/`: speed logs and benchmark summaries, without benchmark questions, answers or model output

## Licence

- **Patch:** covered by Basalt's MIT licence, Copyright (c) 2026 Jesús Gulfo. Keep the notice in `../LICENSE` with it.
- **README.md, COMMANDS.md, `compare_builds.py` and `results/`:** Copyright (c) 2026 r0skamies, under the same MIT terms.
- **Model:** not included. Its weights use the [Mistral 5 Ecosystem Open-Weight License](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/main/LICENSE.md), a modified MIT licence. Read it before you download the file.
