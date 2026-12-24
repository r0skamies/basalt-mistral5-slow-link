# Mistral 5 Nano on two GPUs with unequal PCIe links

A local patch for [Basalt 0.11.0](https://github.com/jesdga95/basalt), with the commands, speed logs and benchmark scores behind it. It is for `--gpu-mode tensor` when one of the two cards sits in a slow slot.

On this PC, the patched two-card setup generated text about 1.5-1.8 times as fast as the official release on the fast card alone in `basalt-bench`, and about 1.4 times as fast as a chat server. The official release on one card still starts answering long prompts a little sooner.

**This is not official Basalt.** The patch and this page were written by Claude (an AI model). A second AI model reviewed the patch, and no person has read the code. The Basalt project has not reviewed it. Use it at your own risk.

## Benchmark scores

| Benchmark | This setup | 95% confidence interval | Published |
|---|---|---|---|
| GPQA Diamond | 91.4% (181 of 198) | 86.7-94.6 | 90.9 |
| LiveCodeBench v6 | 92.6% (162 of 175) | 87.7-95.6 | 92.0 |

The scores are close to the published ones. Each benchmark was run once, with thinking on at high effort. No answers were cut off or missing, and no questions needed a second run. The intervals are Wilson intervals. One run cannot establish equal accuracy.

The published scores come from [mistral-5-nano-benchmarks](https://github.com/ErwanLorteau/mistral-5-nano-benchmarks). That run used Mistral's own service through OpenRouter, not this compressed file. LiveCodeBench used the same 175 questions, from January to April 2025. The judge used here gave the published answers 162 passes instead of 161, the same as this setup.

An [older version of this patch](older-build/README.md) scored 91.9% and 93.1% the night before. All these differences are within chance.

## Speed

`basalt-bench`, thinking off, medians of five runs with the lowest and highest in brackets. All builds are Basalt 0.11.0.

| Writing, tokens/s | This patch, two cards | Official, fast card alone | Official, two cards |
|---|---|---|---|
| Conversation | 194 (187-196) | 110 (109-112) | 105 (104-107) |
| Prose | 190 (186-195) | 118 (115-119) | 117 (116-119) |
| Structured text | 619 (564-623) | 419 (415-421) | 375 (359-378) |

| Seconds to the first token | This patch, two cards | Official, fast card alone | Official, two cards |
|---|---|---|---|
| 2,811 prompt tokens | 3.08 (3.06-3.08) | 3.49 (3.48-3.50) | 11.1 (11.1-11.2) |
| 14,856 prompt tokens | 4.75 (4.75-4.77) | 3.97 (3.97-3.98) | 22.5 (22.5-22.7) |
| 59,331 prompt tokens | 11.83 (11.82-11.88) | 11.41 (11.40-11.46) | 55.1 (55.0-55.3) |

**Don't expect 619 tokens/s in ordinary chat.** All tests used speculative decoding (`--spec 4`). This patch accepted a median of 98% of draft tokens in the structured test, 61% in conversation and 56% in prose.

**The setups had different settings.** Official two cards used an INT8 KV cache and the others FP8. Memory reserves also differed, see [COMMANDS.md](COMMANDS.md). Official two cards was measured the same afternoon, the other two in the evening. With the patch's own settings, official two cards gave 101 tokens/s in conversation, but only two runs counted.

### As a chat server

Thinking on, one request at a time, measured by the client. The patched setup wrote at medians of 171 tokens/s in conversation, 169 in code and 152 in prose. Official Basalt on one card gave 119, 119 and 107 in a separate pass that afternoon. These are medians of four tries for the patch and three for one card. The table shows four tries per row, two for the longest prompt.

| Seconds to the first token | This patch | First version of the patch on 0.11.0 |
|---|---|---|
| About 300 new tokens in a running chat | 0.56-0.81 | 0.50-0.67 |
| About 420 new tokens | 0.62-0.68 | 2.60-2.63 |
| About 1,400 new tokens | 1.77-1.80 | 3.41-3.45 |
| New prompt, 14,587 tokens | 4.39-4.40 | 14.2-14.3 |
| New prompt, 58,234 tokens | 11.4 | 45.5 |

The first version is a separate build with only `BASALT_TP_COLD_R1`, `BASALT_TP_HOST_BF16` and `BASALT_TP_PROMOTE_R1`. Its patch for 0.11.0 is not included. Official one card took 3.3 s for about 420 new tokens, 4.0-4.1 s for the 14,587-token prompt and 11.1-11.2 s for the longest one.

## What the patch does

18 files, +839 / -104 lines against v0.11.0. It uses no code from open Basalt pull requests. The settings are environment variables. Those that change how the engine works are off unless set.

- **Fewer transfers over the slow link.** When both cards read a prompt, the slow card fetches fewer experts. While writing, experts already on it are not replaced by others, and the cards exchange the larger sums in 16-bit instead of 32-bit format.
- **Short additions are read like writing.** Up to 2,304 new tokens go through in small windows, so few experts have to be fetched. The official limit is 320.
- **Medium prompts overlap work and transfers.** From 2,305 to 4,999 new tokens, two pieces of the text are worked on at once. The larger sums between the cards travel in Basalt's own 8-bit block format, the smaller ones in 16-bit.
- **Long prompts are read by the fast card alone.** From 5,000 new tokens, the slow card's half of the always-needed weights is copied to the fast card while it reads. If there is no room, both cards read the prompt. Writing continues on both cards.
- **Experts return in the background.** Those pushed out during a read come back while the reply is being written.

[COMMANDS.md](COMMANDS.md) lists every variable.

## Use it

```sh
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout v0.11.0
git apply /path/to/basalt-0.11.0-mistral5-unequal-links.patch
```

[COMMANDS.md](COMMANDS.md) has the build, speed, server and accuracy commands. List the fast card first in `--gpu`. The limits of 2,304 and 5,000 tokens were measured on this PC and will differ elsewhere.

## Hardware and software

- 2 x RTX 5060 Ti 16 GB: one on PCIe 4.0 x8, which also runs the desktop, and one on PCIe 3.0 x2. No direct card-to-card transfer.
- Both cards were **overclocked** (core offset +350 MHz, memory offset +4400 MT/s, which is about +2200 MHz in `nvidia-smi`) and limited to 150 W each. There are no stock-clock results for comparison.
- Ryzen 7 5700X, 64 GB DDR4-3600, Linux, NVIDIA driver 620.85.02, CUDA toolkit 13.5.37
- Basalt v0.11.0, commit `14a54d72362ff3c92d15acc19fd3054cf20bc3b6`
- `Mistral-5-Nano-Preview-MXFP4.basalt` from [jesdga/Mistral-5-Nano-Basalt](https://huggingface.co/jesdga/Mistral-5-Nano-Basalt), 59.2 GB, not included here

About 56 GiB of system RAM was free when the speed tests started. The lowest point was 6.2 GiB with this patch and 5.3 GiB with official Basalt on two cards. The minimum needed was not measured.

## Checks

**Accuracy.** 59 artificial prompts from 200 to 120,000 tokens long, up to 32 generated tokens each, compared until the first difference. The control is official 0.11.0 on two cards with the same server options and none of the patch's variables, run twice. The pass limits were set the day before.

| | Official against itself | This patch against official |
|---|---|---|
| Token positions compared | 1,471 | 1,408 |
| Mean absolute change in the top token's log probability | 0.0247 | 0.0254 |
| Largest single change | 0.477 | 0.466 |
| Clear token choices that changed | 0 of 1,339 | 0 of 1,284 |
| Hidden codes found in long texts | 5 of 5 | 5 of 5 |

A clear choice is one where the top token led by at least 0.5 in log probability. The patch passed the limits. This cannot establish equal accuracy on other prompts or longer answers. There was no comparison with the full-precision model, and Basalt's own quality suite was not run.

**Edge cases.** 46 of 46 replies were right in growing chats of up to about 112,000 tokens, including reads stopped halfway.

**Mixed run.** 91 requests from two callers in 15 minutes, with no errors and 89 right answers. Both wrong answers were in the same tool task. Repeated 46 times, that task was right 45 times, and the one miss came from a flaw in the test. The steps of the first two were not saved, so their cause is not proven.

## Limits

- Tested on one PC with one model.
- Two-card mode refuses pictures and handles one request at a time, with or without the patch. Official Basalt on one card also ran two requests at once here.
- A short reply right after a long read is written more slowly than with the first version: about 151 instead of 170 tokens/s for 300 tokens after a new 16K text. The whole reply still finished sooner (6.5 instead of 17.2 s).
- If a card error interrupts a long read, that request fails and the engine stops. `basalt serve` starts it again at the next request. In forced-failure tests that took about 55 s.
- **Open review finding:** in long reads, both halves write the same values to the same memory without waiting for each other. By the rules that is a race. No effect was seen, but it was not proven harmless.
- **Open review finding:** a 192 MiB transfer buffer is missing from the engine's RAM estimate. It is allocated at the first long read, so a PC with little RAM to spare could run short then.
- A few small clean-up changes are always active. With all switches off, the patched build should otherwise behave like official Basalt, but that was not measured.

## Files

- `basalt-0.11.0-mistral5-unequal-links.patch`: the change
- `COMMANDS.md`: exact commands, variables and test conditions
- `compare_builds.py`: a shorter stand-alone version of the accuracy check
- `results/`: speed logs and test summaries, without benchmark questions, answers or model output
- `older-build/`: the first version, for a development build before 0.11.0, with its own results

## Licence

- **Patches:** covered by Basalt's MIT licence, Copyright (c) 2026 Jesús Gulfo. Keep the notice in `LICENSE` with them.
- **Everything else here:** Copyright (c) 2026 r0skamies, under the same MIT terms.
- **Model:** not included. Its weights use the [Mistral 5 Ecosystem Open-Weight License](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/main/LICENSE.md), a modified MIT licence. Among other terms, it asks for a separate commercial licence if you offer the model as a service, or if your revenue passes 1 billion US dollars in 12 months. Read it before you download the file.
