# 資料來源登記簿(Data Provenance)

本專案所有外部資料的出處、取得方式與授權狀態都記錄在此。
機器可讀的逐筆出處:

- `recordings/lexicon.json` — 每個詞條的 `source` 欄位(如 `moc:G2D1P1`)
- `recordings/tsl_pairs.json` — 每個平行句的 `source` 欄位
- `recordings/moc_manifest.json` — 每個語料單元的來源 URL、主題、
  演繹者屬性、影片路徑、抓取時間(由 `signavatar corpus ingest|pairs`
  自動維護)

## 使用原則

- **非商用研究用途**(使用者 2026-07-05 裁示)。文化部語料庫的
  著作權聲明已確認**明文允許**此用途(見下),使用時必須註明出處:
  > 張榮興(主編)(2025)。《臺灣手語語料庫》。臺北:中華民國文化部。
- 下載素材(影片、大 JSON)**不入版控、不散布**
  (`.gitignore: recordings/*`);repo 維持 private。
- 每一筆進入詞庫/平行句的資料都必須帶 `source` 欄位,無來源不收。

## 來源清單

### 1. 文化部臺灣手語語料庫 ★ 主要來源

- **URL**:https://tslcorpus.moc.gov.tw/(2025-04-01 上線,
  國家語言整體發展方案產出)
- **取得方式**:公開 REST API,無需認證
  - `POST /api/corpus/getCorpusList` — 407 個單元
    (207 敘事 type=1 單簽者;200 對話 type=2 雙簽者同框)
  - `POST /api/corpus/findCorpusDetailByUuid` — 逐句中文 `Text` +
    gloss `Hand` + 逐詞毫秒時間戳 `wordList`;`film_url` 可直接下載 MP4
  - robots.txt 不禁止;著作權條款已確認(見下方授權狀態)
- **我們取用**(2026-07-05 現況):
  - **詞級詞庫**:23 個 type=1 單元影片 → MediaPipe 萃取 → 依
    wordList 切出 **549 個詞條**(對話類雙人同框,單人追蹤管線
    不適用,不取影片);gloss 已去除語料庫附帶的句讀標點
  - **平行句**:全部 407 單元的 Text↔Hand 配對 = **5,066 句**
    (不需影片),作為 LLM 翻譯的 few-shot 例句
  - 逐單元出處:`recordings/moc_manifest.json`(407 單元全記錄)
- **授權狀態:已確認(2026-07-05,自 /copyright 頁前端 bundle 逐字
  擷取)**。著作權聲明第三條:
  > 「本語料庫檢索結果,以及本語料庫明示同意提供下載之相關資料,
  > 僅提供使用者進行研究、學術、教育等非商業性質用途,且不得為任何
  > 超出著作權法有關合理使用之規定。依上述規定利用時,應註明出處」
  引用格式:張榮興(主編)(2025)。《臺灣手語語料庫》。臺北:
  中華民國文化部。另不得侵害著作人格權、不得惡意變更資訊。
  → **與本專案(非商業研究)完全相容**;README 已載明出處。
  客服信箱:corpus.tsl@gmail.com。

### 2. 教育部常用手語辭典(高價值候選,調查完成 2026-07-05)

- **URL**:https://special.moe.gov.tw/signlanguage
- **規模(實測)**:辭彙 14 大類、**15,770 個詞條、17,087 筆打法
  (變體)記錄**;另有基礎(60 基本手勢、音標、部首、字母)與會話。
- **機器取得**:未公開文件但完全開放、無需驗證的 REST API
  (自頁面 JS 逆向,已實測):
  - `GET /signlanguage/api/contentTypes?type=vocabulary` → 14 大類
  - `GET /signlanguage/api/contentTypes?type=vocabulary%2F01` →
    該類全部詞條(title、英文釋義、isCommon、**youtubeKey 影片鍵**)
  - `GET /signlanguage/api/contents?type=vocabulary%2F01` → 打法層
    (打法A/B、手形圖)
  - 影片:`https://www.youtube.com/embed/<youtubeKey>`,掛在 YouTube
    頻道「全國特教資訊網教育部」(標準 YouTube 授權、非 CC)
- **授權證據**:該站「政府網站資料開放宣告」(逐字):
  > 「教育部全球資訊網上刊載之所有資料與素材……以無償、非專屬,
  > 得再授權之方式提供公眾使用,使用者得不限時間及地域,重製、
  > 改作、編輯、公開傳輸……應註明出處。」
  注意:(a) 條文為 gov.tw 通用範本,與辭典子站的涵蓋關係未逐字明示;
  (b) 頁尾另有 All Right Reserved 字樣;(c) 影片本體在 YouTube 為
  標準授權——**JSON 詞條資料可依開放宣告使用(註明出處);影片
  下載重製建議先去函教育部確認**。
- **取用狀態(2026-07-05 起,使用者指示試點)**:
  - `signavatar moe fetch` 已抓全詞表 metadata → `recordings/moe_dict.json`
    (**8,710 個有影片的獨特詞**,其中 5,785 常用)
  - `signavatar moe ingest <詞>` 逐詞下載影片(yt-dlp)→ 萃取 →
    詞條**強制標 `system: 文法手語`**,且**絕不覆蓋**已存在的
    自然手語(MOC)詞條——只補缺詞
  - 逐筆出處記錄於 `recordings/external_manifest.json`
  - **偏「文法手語」**(李信賢音韻分析,https://www.tcda.org.tw/675)
    ——與自然手語詞條以 system 欄位區隔,避免混用毀掉可懂度。

### 3. 中正大學台灣手語線上辭典(參考,未取用)

- **URL**:https://twtsl.ccu.edu.tw/(蔡素娟、戴浩一團隊,約 3,500 詞條)
- **狀態**:版權保護學術資源、無開放授權——僅作人工比對參考,
  不爬取。學術合作聯絡:Lngsign@ccu.edu.tw。

### 4. TASLI 臺灣手語新詞數位學習網(候選,未取用)

- **URL**:https://newtsl.taslifamily.org/(524+ 支新詞影片,聾人示範)
- **狀態**:授權未確認,取用前需詢問台灣手語翻譯協會。

### 5. 線上手語教室 YouTube 頻道(CC-BY!高價值候選)

- **URL**:https://www.youtube.com/@線上手語教室
  (channelId `UCnqptEcnbKHkg5bQq2aPzFA`)
- **規模**:76 部影片(2015–2022,每集一個生活主題會話單元)。
  營運:國立臺灣師範大學特殊教育中心;聾人老師陳濂僑(公視聽聽看
  金鐘主持人)、聽人老師魏如君(台灣手語翻譯協會理事長)。
- **授權證據**:抽驗影片 watch 頁 metadata 明載
  「創用 CC 姓名標示授權(允許再利用)」= **CC-BY**(YouTube 官方
  授權欄位)——目前唯一明確 CC 授權的成段 TSL 會話影片來源。
- **用途**:連續手語(非單詞)素材;無 gloss 標註,需自行切分,
  適合過渡動作(epenthesis)研究與未來連續手語資料。
- **取用狀態(2026-07-05 起,使用者指示試點)**:
  `signavatar yt <url> <name> --license-note "CC-BY(...)"` 下載+萃取
  入影片庫;出處與授權記於 `recordings/external_manifest.json`。
  首支試點:pGR_xt-BeQs(該支已逐字驗證 CC-BY 標示)。
  CC-BY 要求署名:國立臺灣師範大學特殊教育中心「線上手語教室」。

### 6. 其他影片來源(候選/死路)

- 臺灣手語教材資源網(國教署委辦,張榮興主編):
  https://jung-hsingchang.tw/twsl/index.html — 18 冊教材 PDF+影片;
  **未標示授權**,聯絡 tw.slt.digi@gmail.com(政府委辦,可去函)。
- 台灣手語地名電子資料庫:https://jung-hsingchang.tw/placenames.php
  — 1,000 個地名手語;「版權所有 All Rights Reserved」→ 需洽談。
- 公視手語新聞 YouTube:https://www.youtube.com/@slnewsptsTaiwan
  — 標準授權、無開放跡象 → 死路(法律意見:非商用仍應取得授權)。
- SignTube:https://www.youtube.com/@tslsigner — 標準授權。
- TASLI 新詞網:https://newtsl.taslifamily.org — Google Sites 動態頁
  無法批次;頁尾 All rights reserved → 需洽談(窗口與線上手語教室
  的魏如君重疊)。
- 彙整入口:國家語言數位資源網
  https://ntlgportal.moc.gov.tw/NTLGPortal/RelatedLinks?nodeId=43

### 7. 已確認的死路(2026-07-05 調查)

- **data.gov.tw**:全站 74,259 筆掃描,「手語」僅 8 筆地方政府
  手譯服務行政統計(政府資料開放授權第 1 版),無任何 TSL 語料。
- **HuggingFace / Zenodo / GitHub**:無 TSL 資料集(sign-language-
  processing/datasets 的 28 個手語資料集皆無 TSL)——自建資料集
  在國際上仍是空白,本專案的詞庫+平行語料有獨特價值。
- twtsl.ccu.edu.tw:主機連線被拒(多次),日後再試。

### 8. 專案內既有素材(里程碑 1-4 測試用)

- 財神到 MV、聽我說謝謝你手語歌(SignTube)——**有版權**,
  僅本地測試,repo 必須維持 private;正式詞庫已改用語料庫來源。

### 規則檔與 few-shot

- `src/signavatar/data/tsl_rules.json` — 語序規則,依據中正大學
  手語語言學研究中心公開文獻與 Fischer (2014) 整理,需聾人顧問驗證。
- `src/signavatar/translate.py` `_STATIC_EXAMPLES` — 取自語料庫
  G2D1P1(備援 few-shot)。

## 建置優先序(開放性 × 有用性,2026-07-05 調查結論)

| 名次 | 來源 | 開放性 | 用途 |
|---|---|---|---|
| 1 | 文化部語料庫(已在用) | 非商業研究明文允許+註明出處 | 詞庫+平行語料主幹 |
| 2 | 教育部辭典 API | 政府開放宣告(JSON 資料) | 詞條 metadata 15,770 詞;影片先緩 |
| 3 | 線上手語教室 | CC-BY 逐支標示 | 連續會話影片 |
| 4 | 教材資源網/TASLI/地名庫 | 未標示或版權所有 | 去函洽談後才用 |
