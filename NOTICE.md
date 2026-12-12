# Licences and sources

Noor Wallpaper is made of three kinds of material, each under its own licence.

## 1. Source code: MIT
All `.py`, `.pyw` and `.bat` files. See [LICENSE](LICENSE).

## 2. Quran text and content: CC BY-SA 4.0
- **`quran.json`**: the Uthmani Arabic text of the Qur'an, from
  [risan/quran-json](https://github.com/risan/quran-json) by Risan Bagja Pradana, licensed
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). That project takes the
  Arabic text from [The Noble Qur'an Encyclopedia (quranenc.com)](https://quranenc.com).
- **`content.json`** is built from `quran.json` by `build_content.py`. Because it contains
  that Arabic text, it is shared under the same CC BY-SA 4.0 licence. The English meanings
  and the plain-English hadith renderings in `build_content.py` are original to this project
  and are released under CC BY-SA 4.0 as well.
- Hadith references follow [sunnah.com](https://sunnah.com) numbering. The renderings are
  paraphrased for a wallpaper and are not a substitute for the full narration. Please check
  with a teacher before relying on them.

If you redistribute `quran.json` or `content.json`, credit the sources above and keep the
same licence.

## 3. Fonts: SIL Open Font License 1.1
In `fonts/`, each with its licence file alongside:
- Amiri and Amiri Quran: Khaled Hosny (`OFL-Amiri.txt`)
- Cormorant Garamond: Christian Thalmann (`OFL-cormorant-garamond.txt`)
- Inter: Rasmus Andersson (`OFL-inter.txt`)

## Photos
No photos are included. See [backgrounds/README.md](backgrounds/README.md) for the set the
author uses and links to the photographers.
