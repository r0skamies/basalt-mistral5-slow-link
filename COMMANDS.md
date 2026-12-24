# Commands and test conditions

"Official" means Basalt v0.11.0 without a patch, commit `14a54d72362ff3c92d15acc19fd3054cf20bc3b6`. "First patch" means the idea of the [older build](older-build/README.md) carried over to v0.11.0. It has only the first three variables below.

Model file: `Mistral-5-Nano-Preview-MXFP4.basalt` from `jesdga/Mistral-5-Nano-Basalt` on Hugging Face, SHA-256 `a4112e8130f4ac34979a4e3b41ef93327786e5cb85a8ccc64d8a25a653fcc200`.

GPU 1 is the card on PCIe 4.0 x8, which also runs the desktop. GPU 0 is the card on PCIe 3.0 x2. Both were limited to 150 W, with a core offset of +350 MHz and a memory offset of +4400 MT/s (about +2200 MHz in `nvidia-smi`). `CUDA_DEVICE_ORDER=PCI_BUS_ID` was set. The fast card goes first in `--gpu`, because long prompts are read on the first card listed.

## Build

    git checkout v0.11.0
    git apply /path/to/basalt-0.11.0-mistral5-unequal-links.patch    # patched copy only, once
    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBASALT_MODELS=mistral5 -DCMAKE_CUDA_ARCHITECTURES=120
    cmake --build build -j 6 --target basalt basalt-bench

Before `basalt serve`, run `uv sync` in the same folder. These two build targets do not set up the server's Python environment. Use the programs you just built, in `bin/`.

Used here: CUDA toolkit 13.5.37, GCC 16.2.1, CMake 4.5.1. The official and first-patch builds have the same options. A build tuned for this processor (host tuning and PGO) gave no gain and was dropped.

## Variables

The patched setup runs with all twelve:

    export BASALT_TP_COLD_R1=112 BASALT_TP_HOST_BF16=1 BASALT_TP_PROMOTE_R1=0
    export BASALT_TP_HOST_PACK=1 BASALT_TP_CHUNK_FROM=2304 BASALT_TP_LAZY_R1=4 BASALT_TP_LAZY_R0=16
    export BASALT_TP_LANES=2 BASALT_TP_PASS_MAX=32 BASALT_TP_CHUNK_MAX=2048
    export BASALT_TP_SOLO_FROM=5000 BASALT_TP_SOLO_SP=1

| Variable | Value | Effect |
|---|---|---|
| `BASALT_TP_COLD_R1` | 112 | When both cards read a prompt, target of 112 of 512 experts per layer for the slow card, instead of 256. Experts already on it count |
| `BASALT_TP_HOST_BF16` | 1 | While writing, the cards exchange the larger sums in 16-bit instead of 32-bit format. The smaller expert sums stay 32-bit |
| `BASALT_TP_PROMOTE_R1` | 0 | While writing, experts on the slow card are not replaced by others. Empty places are still filled |
| `BASALT_TP_CHUNK_FROM` | 2304 | Up to 2,304 new tokens are read in small windows. The official limit is 320 |
| `BASALT_TP_HOST_PACK` | 1 | When both cards read a prompt, they exchange the larger sums in Basalt's 8-bit block format and the smaller ones in 16-bit, through RAM |
| `BASALT_TP_LANES` | 2 | From 2,305 to 4,999 tokens, two pieces of the text are worked on at once |
| `BASALT_TP_PASS_MAX` | 32 | More pieces allowed in one pass |
| `BASALT_TP_CHUNK_MAX` | 2048 | Largest piece, in tokens, when both cards read. The fast card alone uses `BASALT_TP_SOLO_CHUNK` |
| `BASALT_TP_LAZY_R1` | 4 | Experts pushed off the slow card during a read return 4 at a time while the reply is written |
| `BASALT_TP_LAZY_R0` | 16 | The same on the fast card, 16 at a time |
| `BASALT_TP_SOLO_FROM` | 5000 | From 5,000 new tokens the fast card reads alone, if there is room |
| `BASALT_TP_SOLO_SP` | 1 | In that mode, the two halves share the work by rows |

`BASALT_TP_SOLO_CHUNK` (4096) and `BASALT_TP_SOLO_AHEAD` (3) stayed at their defaults. The patch also contains switches that brought no gain or exist for tests, and they were left unset: `BASALT_TP_DOC`, `BASALT_TP_STEADY`, `BASALT_TP_COLD_LONG`, `BASALT_TP_LONG_FROM`, `BASALT_TP_STAGE_PIECE`, `BASALT_TP_LAZY_R0_FIRST`, `BASALT_TP_TIMING` and `BASALT_TP_SOLO_TEST`.

Most values were chosen on single probes, and several alternatives were equal within the noise.

## Speed

This patch, both cards, with the twelve variables:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

- **First patch:** the same command on its own build, with only the first three variables.
- **Official, two cards, same settings:** the same command without variables.
- **Official, two cards, INT8:** without variables, with `--kv int8 --ram-reserve-mib 1024` and no `--vram-reserve-mib`.

Official, one card:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1 --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv fp8

This was the best one-card setting in a short screening beforehand. It sets no reserve options, so Basalt's defaults apply: 2,048 MiB of RAM and 512 MiB of VRAM.

- **Rounds:** five runs per setup in random order, with a new process each time. The exception is official two cards with the patch's settings, where two runs counted.
- **`results/rounds-evening/`:** this patch, the first patch and official one card. The `basalt-bench` tables in README.md and DETAILS.md use these, except the official two-card column, which comes from the afternoon rounds.
- **`results/rounds-afternoon/`:** the official two-card setups, and earlier rounds of official one card, the first patch and the older build. Medians of the setups measured both times agree within 1-2%.
- **Repeated runs:** one evening one-card run and one afternoon two-card run with the patch's settings overlapped a timed job. Both are marked `counted: no` and were repeated. The evening repeat counts, although it overlapped a timed job too.
- **`speed.csv`:** `tool_tok_s` is the tool's own prompt speed, which leaves out preparation time. `real_tok_s` is prompt tokens divided by the time to the first token.

## Chat server

With the twelve variables:

    basalt serve --host 127.0.0.1 --port 8080 --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --spec 4 --max-context 131072 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

Official, one card:

    basalt serve --host 127.0.0.1 --port 8080 --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1 --spec 4 --max-context 131072 --kv fp8

`results/first-word-evening.json` has two passes of this patch and the first patch, in turn. `results/first-word-afternoon.json` has one pass with official one card, with other addition sizes. Thinking was on, so don't compare these writing speeds directly with `basalt-bench`. `results/whole-reply.json` has the time to the last token.

## Accuracy check

Run the server with the command above, twice without variables on the official build and once with them on the patched build. The top of `compare_builds.py` shows the calls.

Result: `results/same-answers.json`. It was written by the same comparison inside a larger test script that used more prompt lengths (59 prompts). The stand-alone `compare_builds.py` has 35 prompts and has been tried only against a stand-in server.

## GPQA Diamond and LiveCodeBench v6

The chat-server command and the twelve variables, with `--max-context 147456`.

- **Requests:** `reasoning_effort` high, `max_tokens` 131072, seed 5000 + question number, one at a time, one full run. Sampling used the defaults stored in the model file.
- **Prompts, answer extraction and scoring:** from `ErwanLorteau/mistral-5-nano-benchmarks`, commit `ebf4243ef098e2f52b60339eb70572f80584ddcd`.
- **Dataset revisions and results:** `results/benchmarks.json`. The benchmark runner, questions, answers and model output are not included.
- **Time:** 2.1 hours of answering for GPQA Diamond and 4.5 hours for LiveCodeBench.
