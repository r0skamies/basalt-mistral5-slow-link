# Commands

Basalt built from commit `bba3adc26ea5d5b5ad015f1b0e5505b1e4b463bd`, a development build, without and with the patch.
Apply it with `git apply basalt-mistral5-slow-link.patch` in the Basalt folder. "Official" below means unmodified code.
Model file: `Mistral-5-Nano-Preview-MXFP4.basalt` from `jesdga/Mistral-5-Nano-Basalt` on Hugging Face, SHA-256 `a4112e8130f4ac34979a4e3b41ef93327786e5cb85a8ccc64d8a25a653fcc200`.
GPU 1 is the card on PCIe 4.0 x8 (it also runs the desktop), GPU 0 the card on PCIe 3.0 x2. Both are limited to 150 W and run with clock offsets of +350 (core) and +4400 (memory).

## Speed

Patched, both cards, final setting ("share 112"):

    BASALT_TP_COLD_R1=112 BASALT_TP_HOST_BF16=1 BASALT_TP_PROMOTE_R1=0 basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

"Share 128" is the same with `BASALT_TP_COLD_R1=128` and without `--vram-reserve-mib 640`; "6 workers" adds `--pool-workers 6` to that.

Official, one card:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1 --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv int8 --pool-workers 6

Official, both cards:

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --seed 1 -t conv,struct,prose -p 3072,16384,65536 -r 1 -o json --spec 4 -- --max-context 131072 --kv int8 --ram-reserve-mib 1024

Five rounds in random order, a new process each time, thinking off. Runs that overlapped another job on the PC were repeated and are not included.
The two-card setups need about 56 GB of free RAM to start.

`results/round2/` holds the final setting and the setups it was compared with in the same rounds. `results/round1/` holds the official setups from the round before; official Basalt on both cards was only measured there.
One official one-card run in round 2 used more display-card memory than I allowed; it is marked `counted: no`. The 64K prompt was slower for that setup in round 2 than in round 1, for an unknown reason, so compare with both.
In `speed.csv`, `tool_tok_s` is the tool's own prompt speed, which leaves out preparation time. `real_tok_s` is prompt tokens divided by the time to the first token.

## Same answers?

`compare_builds.py` compares next-token probabilities between two builds. Start each build as a server with the same settings, run `collect`, then `compare` (see the top of the script). The control was official Basalt with the patched setup's other settings, run twice. Result: `results/same-answers.json`.
The numbers come from the same comparison inside my own test script; this stand-alone version was only tried against a stand-in server.

## GPQA Diamond and LiveCodeBench v6

    BASALT_TP_COLD_R1=112 BASALT_TP_HOST_BF16=1 BASALT_TP_PROMOTE_R1=0 basalt serve --host 127.0.0.1 --port 8097 --model Mistral-5-Nano-Preview-MXFP4.basalt --gpu 1,0 --gpu-mode tensor --spec 4 --max-context 147456 --kv fp8 --ram-reserve-mib 1024 --vram-reserve-mib 640

Each request: `reasoning_effort` high, `max_tokens` 131072, seed 5000 + question number, one at a time, one full run.
Prompts, answer extraction and scoring come from `ErwanLorteau/mistral-5-nano-benchmarks`. Generated code ran in a container without network, with limits on time and memory.
Result: `results/benchmarks.json`. Questions, answers and model output are not included.
