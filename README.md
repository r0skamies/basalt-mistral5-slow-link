# Fix for Mistral 5 Nano on two GPUs when one is in a slow PCIe slot

An unofficial patch for [Basalt 0.11.0](https://github.com/jesdga95/basalt).

## The problem

The model file is 59 GB and my two graphics cards have 32 GB together. Parts of the model stay in system RAM and move to the cards while it runs.

One card sits in a PCIe 3.0 x2 slot, about 8 times slower than the other slot. Basalt's two-card mode splits the work about evenly, so the slow slot holds it back. Two cards were no faster than one.

## The solution

The patch gives the slow slot less to carry:

- **Writing:** model parts already on the slow card stay there, and the cards send each other about half as much data.
- **Reading long prompts:** the fast card reads alone, then both cards write.
- **Reading short additions to a chat:** read in small pieces, so little has to be fetched.

## The results

| | Official, one card | Official, two cards | **Patch, two cards** |
|---|---|---|---|
| Writing, conversation | 110 tokens/s | 105 tokens/s | **194 tokens/s** |
| First word, 15,000-token prompt | 4.0 s | 22.5 s | 4.8 s |
| First word, 59,000-token prompt | 11.4 s | 55.1 s | 11.8 s |

Medians of five runs in Basalt's own speed test. As a chat server: 171 tokens/s, against 119 on one card. One card still starts long prompts slightly sooner.

Quality held up. One run each gave **91.4% on GPQA Diamond** and **92.6% on LiveCodeBench v6**, within chance of the [published](https://github.com/ErwanLorteau/mistral-5-nano-benchmarks) 90.9% and 92.0%.

## Before you use it

- Claude (an AI model) wrote the patch and this page. A second AI model reviewed the patch. No person has read the code, and the Basalt project has not reviewed it.
- Tested on one PC: 2 x RTX 5060 Ti 16 GB, overclocked, 150 W each, 64 GB of RAM.
- Two-card mode reads no pictures and handles one request at a time.
- Two [open findings](DETAILS.md#limits): a possible race in long reads, and a RAM estimate 192 MiB too low.

```sh
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout v0.11.0
git apply /path/to/basalt-0.11.0-mistral5-unequal-links.patch
```

Then build it, set the variables and list the fast card first, as shown in [COMMANDS.md](COMMANDS.md).

[Full results and checks](DETAILS.md) · [Logs](results/) · [First version](older-build/README.md)

## Licence

Patches: Basalt's MIT licence, Copyright (c) 2026 Jesús Gulfo. Everything else: MIT, Copyright (c) 2026 r0skamies. See [LICENSE](LICENSE). The model is not included and has [its own licence](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/main/LICENSE.md).
