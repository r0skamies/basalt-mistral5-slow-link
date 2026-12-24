# Fix for Mistral 5 Nano on two GPUs when one is in a slow PCIe slot

An unofficial patch for [Basalt 0.11.0](https://github.com/jesdga95/basalt) that makes a second GPU useful for NemoChonk Nano (Mistral 5 Nano, 95B), even in a slow slot.

**TL;DR:** I have a bit of a wonky setup with uneven PCIe slots (4.0 x8 and 3.0 x2), and my second GPU did nothing for this model. With this patch it finally helps: I went from 110 to 194 tok/s in Basalt's speed test, and from 119 to 171 as a chat server.

## My problem

I have two RTX 5060 Ti 16GB cards and 64 GB of RAM. One card is stuck in the 3.0 x2 slot, which is about 8 times slower than the other. The model (a 59 GB file) doesn't fit in 32 GB of VRAM, so parts of it sit in RAM and keep moving over those slots.

Basalt's two-card mode splits the work about evenly, so my slow slot held everything back. Two cards were no faster than the fast one alone, and long prompts took about five times as long to get going.

## What fixed it

Basically, giving the slow slot less to do:

- **While writing**, the experts already on the slow card stay put, and the bigger sums between the cards go in 16-bit instead of 32-bit.
- **Long prompts** (5,000+ new tokens) are read by the fast card alone. Then both cards write.
- **Short additions to a chat** are read in small windows, so there's not much to fetch.

## What I got

| | Official, fast card alone | Official, two cards | **Patched, two cards** |
|---|---|---|---|
| Writing, Basalt's speed test | 110 tok/s | 105 tok/s | **194 tok/s** |
| Writing, chat server, thinking on | 119 tok/s | not measured | **171 tok/s** |
| First token, 15K prompt | 3.97 s | 22.5 s | 4.75 s |
| First token, 59K prompt | 11.41 s | 55.1 s | 11.83 s |

Did it get dumber? Doesn't look like it, but I only ran each benchmark once, at high effort:

| | Patched | [Published](https://github.com/ErwanLorteau/mistral-5-nano-benchmarks), Mistral's hosted model |
|---|---|---|
| GPQA Diamond | **91.4%** | 90.9% |
| LiveCodeBench v6 | **92.6%** | 92.0% |

## The catches

- I didn't write the code myself: Claude did, and GPT-6.3 Astra reviewed it. No human has gone through it, and the Basalt project hasn't reviewed it. Use it at your own risk.
- Two [known issues](DETAILS.md#limits) are still open: a possible race in long reads (no effect seen so far), and a RAM estimate that is 192 MiB too low.
- One card alone still starts answering long prompts a bit sooner.
- You need plenty of RAM: about 6 GiB of my 64 GB was left.
- Two-card mode does one request at a time and no images.
- My cards are overclocked and limited to 150 W. Memory settings varied a bit between setups, and official two-card mode used an INT8 KV cache instead of FP8.

## Use it

```sh
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout v0.11.0
git apply /path/to/basalt-0.11.0-mistral5-unequal-links.patch
```

Then build it, set the variables and list the fast card first, as shown in [COMMANDS.md](COMMANDS.md).

**Quant:** MXFP4, from [jesdga/Mistral-5-Nano-Basalt](https://huggingface.co/jesdga/Mistral-5-Nano-Basalt). The experts are Mistral's own released 4-bit weights, unchanged. Attention and the output head are MXFP8.

**More:** [full results and checks](DETAILS.md) · [logs](results/) · [first version of the patch](older-build/README.md)

## Licence

Patches: Basalt's MIT licence, Copyright (c) 2026 Jesús Gulfo. Everything else: MIT, Copyright (c) 2026 r0skamies. See [LICENSE](LICENSE). The model is not included and has [its own licence](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/main/LICENSE.md).
