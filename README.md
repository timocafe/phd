# Isothermal Gas Flows in Microchannels

PhD thesis by **Timothée Ewart**.

Official thesis record: [theses.fr/2007AIX11053](https://theses.fr/2007AIX11053).

## French edition

The original French thesis is the authoritative edition. Its entry point is `main.tex`, with source chapters and assets under `French/`. The Publications appendix containing full research-paper PDFs is intentionally omitted from the compiled thesis.

Build locally with TeX Live:

```sh
make pdf
```

The PDF is written to `French/main.pdf`.

## License

Original material created by Timothée Ewart is licensed under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/). Third-party and publisher-owned material is excluded; see [LICENSE](LICENSE).

## Formatting

Run `make format` to format the root entry points and TeX sources under `French/` and `English/`. Prose is wrapped at 100 columns where possible; generated figure-coordinate commands may remain longer.

## English translation

The English edition is experimental and incomplete. `translate_thesis.py` uses the local MLX-LM Mistral Nemo Instruct 12B 4-bit model and writes separate UTF-8 files under `English/`. Machine output requires review and is not ready to be treated as a finished thesis.