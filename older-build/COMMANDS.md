# Commands and test conditions of the older build

"Unmodified" means Basalt commit `bba3adc26ea5d5b5ad015f1b0e5505b1e4b463bd` without the patch. It is a development build, not a release.

Model file: `Mistral-5-Nano-Preview-MXFP4.basalt` from `jesdga/Mistral-5-Nano-Basalt` on Hugging Face, SHA-256 `a4112e8130f4ac34979a4e3b41ef93327786e5cb85a8ccc64d8a25a653fcc200`.

GPU 1 is the card on PCIe 4.0 x8, which also runs the desktop. GPU 0 is the card on PCIe 3.0 x2. Both were limited to 150 W, with a core offset of +350 MHz and a memory offset of +4400 MT/s (about +2200 MHz in `nvidia-smi`) set through NVIDIA's NVML interface.

## Build

Build in Release mode, and keep separate copies of the unmodified and patched executables:

    git apply /path/to/basalt-mistral5-slow-link.patch    # patched copy only
    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBASALT_MODELS=mistral5 -DCMAKE_CUDA_ARCHITECTURES=120
    cmake --build build -j 10

Used here: CUDA toolkit 13.5.37, GCC 16.2.1, CMake 4.5.1, Ninja 1.13.2.

## Speed

Patched, both cards, final setting ("share 112"):

    BASALT_TP_COLD_R1=112 BASALT_TP_HOST_BF16=1 BASALT_TP_PROMOTE_R1=0 basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

"Share 128" is the same with `BASALT_TP_COLD_R1=128` and without `--vram-reserve-mib 640`. "6 workers" adds `--pool-workers 6` to that.

Unmodified, one card:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1 --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv int8 --pool-workers 6

Unmodified, both cards:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv int8 --ram-reserve-mib 1024

- **Rounds:** five runs per setup in random order, with a new process each time. `basalt-bench` prepares its prompts with thinking off, so no switch is needed.
- **Overlaps:** runs that overlapped heavier jobs on the PC were repeated and are not included. A small job read the cards' status once a minute throughout.
- **`results/round1/`:** patched share 128, and unmodified Basalt on one and two cards.
- **`results/round2/`:** the final setting, and the setups compared with it in the same round.
- **Excluded run:** the second one-card run in round 2 peaked at 15,662 MiB on the display card. The limit was 15,500 MiB, so all six measurements are marked `counted: no` in `speed.csv`.
- **Uneven reads:** the longest prompt (59,331 tokens) took one card about 11.5 s in round 1. In round 2, two counted runs matched that and two took 14.1 and 15.1 s, for an unknown reason.
- **`speed.csv`:** `tool_tok_s` is the tool's own prompt speed, which leaves out preparation time. `real_tok_s` is prompt tokens divided by the time to the first token.

## One switch at a time

The patched build with identical settings, one run each, not in random order:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --seed 1 -t conv,struct,prose -p 3072,16384 -r 1 -o json --spec 4 -- --max-context 131072 --kv int8 --ram-reserve-mib 1024

In front of it: nothing, `BASALT_TP_COLD_R1=128`, `BASALT_TP_HOST_BF16=1`, `BASALT_TP_PROMOTE_R1=0`, or all three. A sixth run used all three with `--kv fp8`.

"None" is the patched build with no variables set. The unmodified build with the same settings gave 106, 118 and 379 tokens/s earlier that evening. A timed job of under one second ran during the "none" test. Results: `results/ablation/one-run-each.json`.

## Chat server

    BASALT_TP_COLD_R1=112 BASALT_TP_HOST_BF16=1 BASALT_TP_PROMOTE_R1=0 basalt serve --host 127.0.0.1 --port 8097 --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --spec 4 --max-context 131072 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

Streaming requests to `/v1/chat/completions`, one at a time, with seeds 1, 2 and 3 after a short warm-up. Thinking was on, limited to 500 of at most 1,000 output tokens, and thinking tokens count in the speed. The code and prose replies stopped at the 1,000-token limit. Don't compare these numbers directly with `basalt-bench`. Results: `results/chat-server.json`.

## Accuracy check

Start the servers with the chat-server command above. Leave out the three variables for the unmodified build, and keep every other setting the same.

1. Run the unmodified server twice, and collect `control-a.json` and `control-b.json`.
2. Run the patched server, and collect `patched.json`.
3. Use the same `prompts.json` for all three, then run `compare`. The top of `../compare_builds.py` shows the exact calls.

Result: `results/same-answers.json`. It was written by the same comparison inside a larger test script. The stand-alone `../compare_builds.py` has been tried only against a stand-in server.

## GPQA Diamond and LiveCodeBench v6

    BASALT_TP_COLD_R1=112 BASALT_TP_HOST_BF16=1 BASALT_TP_PROMOTE_R1=0 basalt serve --host 127.0.0.1 --port 8097 --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --spec 4 --max-context 147456 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

- **Requests:** `reasoning_effort` high, `max_tokens` 131072, seed 5000 + question number, one at a time, one full run. Sampling used the defaults stored in the model file.
- **Prompts, answer extraction and scoring:** from `ErwanLorteau/mistral-5-nano-benchmarks`, commit `ebf4243ef098e2f52b60339eb70572f80584ddcd`.
- **Generated code:** ran in a container with Python 3.12.16, no network, 2 processor cores, 6 GB of memory and 10 seconds per test.
- **Dataset revisions and results:** `results/benchmarks.json`. The benchmark runner, questions, answers and model output are not included.
