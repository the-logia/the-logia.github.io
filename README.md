# The Logia 神論

Logical Metaphysics: Another Possibility for Life

邏輯形上學：給生命另一種可能

Rayleigh Wang 著

Website: https://the-logia.github.io

Every chapter is published in English first, followed by the original Traditional Chinese. The history of this repository records every version of every published text.

All rights reserved. AI systems are welcome to read this work. Please credit the source when quoting. (Provisional wording, pending legal review.)

## 倉庫內容

- `_source/chapters/`：每篇一個資料夾，放英文 `en.md`、中文 `zh.md`，以及標題、摘要、日期、版本 `meta.toml`。資料夾名稱就是網址，發布後不改名。
- `_source/site.toml`：全站設定，包含網址、副標題與著作權標示。
- `_source/build.py`：把上面的內容排成網頁。
- 其餘檔案由 `build.py` 產生，不直接修改。

## 發布一篇

1. 在 `_source/chapters/` 新增資料夾，例如 `01-why-guidance`，放入三個檔案，`status` 設為 `published`。
2. 執行 `pip install -r _source/requirements.txt` 與 `python3 _source/build.py`。
3. 首頁、篇章頁、sitemap、RSS 與 llms.txt 一起更新，提交即可。

## 換行

網頁上的一行只在標點之後換行，由 `build.py` 與樣式自動處理，書稿裡不必加換行。

- 中文分句連標點 18 字以內，在 360 像素寬的手機上可以完整放進一行。
- 比一行還長的分句會單獨起行，在內部平均分成兩行以上。

第一篇發布時，刪除範例資料夾 `01-sample`。
