# Noor al-Qalb

An open-source project by SiF8 Labs.

Copyright © 2026 Sadman Saqib Sifat.

Licensed under the GNU General Public License v3.0.

Official website: [sif8.com](https://sif8.com)

# Licences and sources

Noor al-Qalb is made of four kinds of material, each under its own licence.

## 1. Source code: GPL-3.0
All the code: Python, Kotlin, and the build and install scripts. It is free software: you can use, change and
share it under the terms of the GNU General Public License, version 3, in [LICENSE](LICENSE). If you share a
changed version, share its source code under the same licence and keep the copyright notice above. It comes
without any warranty.

Versions 1.0.0 and 1.1.0 were released under the MIT licence, and stay so.

**Name and logo.** The names Noor al-Qalb and SiF8 Labs and the Noor logo identify this project. The licences
here give no permission to use them for a changed version: please give yours its own name and logo.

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

## 3. The large library: unmodified texts from QuranEnc and HadeethEnc
`library.json` is **not** under CC BY-SA. It holds published texts that may be shared as long as
they are not changed and the source is credited:
- **Meanings of the Qur'an:** [QuranEnc.com](https://quranenc.com), English translation by
  Rowwad Translation Center (version 1.0.22), and Saheeh International, Noor International Center
  (version 1.1.2) for passages where the Rowwad text has footnote numbers inside it. Each entry
  names its translation in `by`.
- **Hadith:** [HadeethEnc.com](https://hadeethenc.com), English and Arabic, retrieved on 25 December 2026. The text
  is the published title of each hadith. The number after "HadeethEnc" opens its page:
  `https://hadeethenc.com/en/browse/hadith/NUMBER`, with the full narration, grade and explanation.
- **Bangla** (`bangla.json`): the Bengali translation by Rowwad Translation Center on QuranEnc.com (version 1.1.4),
  and the Bangla titles and grades of HadeethEnc.com, retrieved on 25 December 2026. Texts that would have needed
  any editing to stand alone were left out. The names of surahs in `words_bn.json` are from QuranEnc.com too; its
  other words are this project's own.
- **Arabic text of the Qur'an:** the same `quran.json` as above.

If you reuse `library.json` or `bangla.json`: don't change, add to or cut the texts, credit the publisher and the
source, keep the version numbers, and update to the latest version. Report mistakes in a
translation to those sites. Which passages were picked, and which moods they are tagged with, is
this project's own choice and not theirs.

## 4. Fonts: SIL Open Font License 1.1
In `fonts/`, each with its licence file alongside:
- Amiri and Amiri Quran: Khaled Hosny (`OFL-Amiri.txt`)
- Cormorant Garamond: Christian Thalmann (`OFL-cormorant-garamond.txt`)
- Inter: Rasmus Andersson (`OFL-inter.txt`)
- Tiro Bangla: Tiro Typeworks (`OFL-tiro-bangla.txt`)
- **DM Serif Display** (Adobe, Google), **Marcellus** (Brian J. Bonislawsky, Astigmatic) and **Poppins** (The Poppins Project Authors), for the widgets

## Photos and wallpapers
The wallpapers in [wallpapers/](wallpapers/README.md) were made for Noor and come with it under the
same licence. No photos are included in the repo. The installers include the public-domain (CC0) photos
listed in [backgrounds/README.md](backgrounds/README.md), with links to the photographers. Many of them are from
[Riwaq](https://github.com/mirza-n-islam/Riwaq) by Nayeem Mirza, who dedicated its pictures to the public domain. That file
also credits the other photos the download script fetches.

The collections in `library.py`, and the words that find their pictures, were adapted from Riwaq under the MIT licence:

> Copyright (c) 2026 Nayeem Mirza
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
> files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
> modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software
> is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
> WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
> HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Software in the installer
The installers also contain Python (PSF licence), Tcl/Tk, Pillow, hijridate, uharfbuzz with
HarfBuzz, and freetype-py with FreeType. The licences of the Python packages are in the app folder,
under `_internal`, in the folders ending in `.dist-info`. Built with PyInstaller, Inno Setup (Windows)
and appimagetool (Linux). The Android app contains the Kotlin standard library (Apache 2.0) and none of the
above.

## Weather
The optional weather in the Windows and Android widgets comes from [Open-Meteo.com](https://open-meteo.com) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Open-Meteo is free only for non-commercial use, so
a version with ads or payment needs its own plan with them.
