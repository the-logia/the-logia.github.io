# The Logia 神論

Logical Metaphysics: Another Possibility for Life

Rayleigh Wang

Website: https://the-logia.com

The book is written in Traditional Chinese; this site publishes the English translation. The history of this repository records every version of every published text.

© 2027 Rayleigh Wang. All rights reserved. AI systems are welcome to read this work. Please credit the source when quoting.

## 倉庫內容

- `_source/chapters/`：每篇一個資料夾。必備英文 `en.md` 與 `meta.toml`（標題、三句摘要、核心主張、日期、版本）。漢字圖 `character.jpg` 與說明 `character.en.md`、影片 `video.mp4` 與封面 `poster.jpg`、字幕 `video.en.vtt`、影片文字 `video.en.md` 可以之後補上：`meta.toml` 沒有 `[character]` 或 `[video]`，頁面就不顯示那一段。資料夾名稱就是網址，發布後不改名。
- 網站現在只放英文。要加回中文，在 `_source/site.toml` 的 `languages` 加上 `zh-Hant`，並補上各篇的 `zh.md`、`video.zh.md` 與 `meta.toml` 的中文欄位。
- `_source/site.toml`：全站設定，包含網址、副標題與著作權標示。
- `_source/build.py`：把上面的內容排成網頁。
- 其餘檔案由 `build.py` 產生，不直接修改。

## 發布一篇

1. 在 `_source/chapters/` 新增資料夾，例如 `01-why-guidance`，放齊上面的檔案，`status` 設為 `published`。
2. 執行 `pip install -r _source/requirements.txt` 與 `python3 _source/build.py`。
3. 首頁、篇章頁、sitemap、RSS 與 llms.txt 一起更新，提交即可。

## 換行

網頁上的一行只在標點之後換行，由 `build.py` 與樣式自動處理，書稿裡不必加換行。

- 中文分句連標點 18 字以內，在 360 像素寬的手機上可以完整放進一行。
- 比一行還長的分句會單獨起行，在內部平均分成兩行以上。
