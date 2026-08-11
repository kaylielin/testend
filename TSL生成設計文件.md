# 臺灣手語生成(中文 → TSL 動畫)設計文件

日期:2026-07-05
狀態:研究完成、設計待使用者審閱
前置文件:`docs/text-to-sign.md`(v1 設計)

## 0. 一句話結論

2025–2026 的公開證據(SLRTP 挑戰賽冠軍、Spoken2Sign、所有上線商業
系統)一致顯示:**「詞級手語庫檢索拼接 + 翻譯層(規則/LLM)+ 聾人
審核」是低資源手語生成的最強實用路線**——我們 v1 的架構方向正確,
投資應放在:(1) 用文化部語料庫建詞級詞庫、(2) 中文→TSL 語序轉換、
(3) 拼接自然度、(4) 非手部文法,而非急著上端到端神經生成。

## 1. 問題定義

輸入中文句子,SignAvatar 的 VRM 虛擬人輸出對應的臺灣手語動作。
拆解成五個子問題:

1. **詞彙庫**:單一手語詞級別的動作片段庫(現況:11 個句級詞條)。
2. **翻譯層**:中文 → TSL gloss 序列(語序、文法轉換)。
3. **動作合成**:gloss 序列 → 連續自然動作(過渡、協同發音)。
4. **非手部訊號(NMM)**:句型驅動的表情文法(挑眉、搖頭、口型)。
5. **評估**:可量化指標 + 聾人社群回饋。

## 2. 現況盤點(專案內部)

- 動作管線已通:MediaPipe(手21+姿勢33+臉52 blendshapes)→ JSON
  (schema v2)→ 2D/3D 檢視器 → VRM 虛擬人(IK 手臂、掌向、
  kalidokit 手指、blendshape 臉)。
- v1 合成(M4):`recordings/lexicon.json`(11 個財神到句段)、
  貪婪最長匹配、0.28s 固定線性交叉過渡。限制見 `docs/text-to-sign.md`。
- 素材:財神到 MV(句段級)、聽我說謝謝你手語歌(未標註)。
  皆有版權疑慮,repo 維持 private。

## 3. 研究總結(2026-07-05,三路網路調查)

### 3.1 學術與開源:字典拼接就是 SOTA

- **SLRTP 2025 手語生成挑戰賽**(CVPR workshop, arXiv:2508.06951,
  33 隊、231 份提交)**冠軍 USTC-MoE 是檢索式**:XLM-R 做
  text→gloss,之後 gloss→pose 字典查找 + 平滑轉場拼接,在資料充足
  的 PHOENIX-2014T 上擊敗所有 diffusion / gloss-free 生成式方法。
- **Spoken2Sign**(HKUST×MSRA, arXiv:2401.04730, 代碼開源
  github.com/FangyunWei/SLRT):口語→gloss→字典→3D avatar 三段式,
  用小型 MLP 預測詞間過渡時長;勝過 diffusion 的 SignDiff。
  **與本專案架構最接近、可直接參考代碼的學術系統。**
- **Sign Stitching**(BMVC 2024, arXiv:2405.07663)給出拼接品質的
  完整配方:每個 sign 正規化到 canonical pose → 裁掉首尾中立段 →
  拼接 → 頻域濾波 → 依 prosody 調整時長。
- **開源基線**:spoken-to-signed-translation(Moryossef et al.,
  MIT license, `pip install spoken-to-signed`)= text→gloss→字典
  →拼接平滑;**pose-format**(arXiv:2310.09066)原生支援 MediaPipe,
  支援互轉即可沿用該生態的平滑與 **pose-evaluation** 評估工具。
- **神經式生成(方案 C)的資料門檻**:標準訓練集 PHOENIX-2014T
  約 11 小時/7,096 句(限天氣領域)、How2Sign 80 小時——TSL 完全
  沒有此規模的句子級平行語料。SignLLM(arXiv:2405.10718)預訓練
  模型未釋出。
- **評估新結論**(arXiv:2510.07453,人評驗證):DTW-MJE 等骨架
  距離指標與人類判斷相關性差;back-translation 與 embedding 指標
  較可靠。聾人使用者研究(arXiv:2508.05358;CHI N=317)一致指出
  **口型、臉部表情、自然身體動作是理解度關鍵**。
- **商業系統全部同構**:Signapse(BSL,聾人錄影+GAN+LLM 文法+
  人工 QC)、SiMAX(3D avatar+3,000 動畫庫+人工微調)、Kara
  (mocap 10,000+ 手語庫)、Hand Talk(3D 卡通 avatar+38,000 詞)
  ——精選手語庫+拼接+規則/LLM 文法+聾人審核,限定應用領域;
  沒有一家用端到端神經生成上線。

### 3.2 台灣與鄰近地區

- **公視 × 工研院「蕎蕎」AI 手語氣象主播**(2025-12 上線,台灣目前
  最重要的手語生成系統):2D 影像生成(非 3D avatar);管線=氣象署
  資料 → 口播稿 AI 轉「**手播稿**」(手語語序稿)→ 公視手語新聞
  語料+聾人示範訓練 → 骨架估測+影片生成。品質把關:聾人顧問共同
  制定打法、聾聽委員會審核、1 個月封閉測試、限氣象領域。
- **NHK(日本)**:天気防災手話CG(氣象電報→固定版型 JSL CG)、
  KIKI(mocap JSL 詞庫+超寫實 3D 虛擬人,2024 能登地震警報實戰)。
  TSL 與 JSL 同源(共享約 70% 詞彙),NHK 的詞庫組織方式特別值得
  參考——但語序不可照搬(見 §7)。
- **中國的負面教訓**:央視×百度、騰訊聆語規模最大,但北師大 2012
  調查顯示**僅 8% 聾人看懂電視手語新聞**——主因是「手勢漢語」
  (照漢語詞序逐詞打)而非自然手語。**語序轉換做不對=整個產品
  失效**。2019 年《國家通用手語常用詞表》改由 3/4 聾人組成的課題
  組制定。
- **vivo 手語數字人**(CCL 2024 人工評測冠軍):中文→gloss 翻譯 →
  動作融合 → 表情/唇形驅動,三段式與本計畫幾乎同構。
- **台灣學術先行者**:成大吳宗憲 2004–2007——中文–TSL 對齊語料 +
  詞對齊與 **epenthesis(詞間過渡)聯合最佳化**(IEEE TPAMI 2007)、
  PCFG transfer 句法轉換(ACM TALIP 2007)。詞間過渡正是 v1 拼接
  最大的品質缺口。中正大學手語語言學台灣研究中心(戴浩一、蔡素娟)
  是 TSL 語言學知識最權威來源(Lngsign@ccu.edu.tw)。
- **香港方法可借鑑**:TVB-HKSL-News(LREC 2024)示範「從電視手語
  新聞建語料」(16 小時、6,515 glosses)——同法可套用公視手語新聞。
- **空白區=機會**:查無任何「中文→TSL gloss」的 LLM 公開研究,
  也沒有開源的中文→TSL 語序規則表;整理一份是高價值貢獻。

### 3.3 資源盤點:文化部語料庫是關鍵資產 ★

- **文化部「臺灣手語語料庫」**(tslcorpus.moc.gov.tw,2025-04 上線):
  - 18 主題、64 篇章、185 段對話;API 實測回傳 **407 筆語料單元**;
    演繹者 4 位(單人乾淨畫面)。
  - **公開 REST API、無需認證**(實測):`getCorpusList` 全清單、
    `findCorpusDetailByUuid` 回傳 MP4 路徑 + 逐句中文 `Text` +
    逐句 gloss `Hand` + **`wordList` 每詞毫秒時間戳**;影片可直接
    下載(支援 Range);robots.txt 不禁止爬取。
  - **六面向標註**:詞彙(gloss+詞類)、語意(中文)、音韻(手形/
    掌向/位置/動作)、語法(動詞類型/語意角色/時貌/**臉部表情
    眉眼頭嘴舌頰**)、篇章(回指)。
  - **對本專案的意義**:詞級時間戳 → 切單詞片段 → 自家 MediaPipe
    管線萃取 landmark → **帶對齊的詞級詞庫**;`Text`↔`Hand` 配對
    = **中文→TSL 語序轉換的天然平行語料**;臉部標註 = NMM 生成的
    訓練/規則依據。等於可自建全台第一份 TSL pose 資料集。
  - ⚠️ **授權未確認**(著作權頁動態載入未能擷取)——使用前必查;
    政府資料常見開放授權但**未證實**,勿假設可商用。
  - ⚠️ 站上已有「虛擬人應用」專區,官方已在做重疊方向,值得研究
    其定位差異。
- **中正大學台灣手語線上辭典**(twtsl.ccu.edu.tw):約 3,500 詞條、
  每條有影片、可依手形/位置檢索,最權威的單詞級參考;無開放授權、
  調查時連線失敗——定位為人工校對參考,不建議爬取。
- **教育部常用手語辭典**(special.moe.gov.tw/signlanguage):
  有詞彙教學影片,但學者分析指出其中不少為**人造/文法手語**,
  違反手語音韻規範比例高於自然 TSL——不宜作自然 TSL 唯一依據。
- **TASLI 臺灣手語新詞數位學習網**(newtsl.taslifamily.org):524+
  支新詞影片(2017–2025、14 主題、聾人示範)——補時事詞。
- **影片來源**(供 MediaPipe 萃取):公視手語新聞 YouTube(量大但
  文法手語傾向+需自行對齊字幕)、SignTube、TASLI 模擬考、慈濟
  Sky Academy。YouTube 素材有平台條款限制,需審慎。
- **現成機器可讀 TSL 資料集:不存在**(GitHub/HuggingFace/arXiv
  皆查無 gloss 標註的 TSL pose 資料集)。

## 4. 技術路線比較

### 方案 A:規則式翻譯 + 詞庫拼接(強化版 v1)

- CKIP/jieba 斷詞 + 同義詞映射 → 規則式中文→TSL 語序轉換 →
  詞級詞庫檢索 → 改良拼接。
- 優點:無需平行語料;每步可檢查除錯;與現有架構完全相容。
- 缺點:規則覆蓋有限;需聾人顧問驗證。
- 佐證:spoken-to-signed-translation(MIT)同路線;全部商業系統
  同構。

### 方案 B:LLM 翻譯層 + 詞庫拼接(混合式)★ 推薦

- LLM(Claude API)做中文→TSL gloss:prompt 內含 TSL 文法規則
  摘要 + 詞庫可用詞彙表 + 文化部語料庫的中文↔gloss 平行例句
  (few-shot),要求輸出**受限於詞庫的 gloss 序列 + 句型標記**
  (疑問/否定/主題)。動作合成同方案 A;規則式作 fallback。
- 優點:繞過規則工程;受限輸出保證可播放;句型標記直接驅動 NMM
  層;文化部語料庫提供現成 few-shot 例句。
- 缺點:LLM 對 TSL 文法知識有限,需人工校對;API 依賴。
- 佐證:pseudo-gloss few-shot prompting 已被證明可行
  (arXiv:2505.15438);AulSign(arXiv:2508.18183)顯示 LLM
  few-shot + 外掛詞典可大幅降低平行語料需求;Signapse 生產環境
  即「商用 LLM 出文法 + 人工審核」;「中文→TSL gloss LLM」目前
  是研究空白,做出來本身有貢獻價值。

### 方案 C:神經式 SLP(text→pose 直接生成)

- Progressive Transformer / diffusion / 自回歸 token(T2S-GPT、
  SignLLM、SOKE)直接從文字生成姿勢序列。
- 缺點:需數十小時句子級平行語料 + gloss 標註,TSL 不存在;
  且 2025 公開評測中仍輸給好的拼接系統(SLRTP 2025)。
- 定位:長期選項。詞庫累積到數千 signs 後,SOKE 式「檢索增強
  生成」(ICCV 2025)是拼接→神經的平滑過渡,字典資產不浪費。

### 推薦與理由

**方案 B(含 A 的規則式 fallback)**。三路研究證據收斂:
(1) 檢索拼接在 2025 仍是 SOTA 與全部生產系統的選擇;
(2) TSL 資料量只夠字典路線,但文化部語料庫恰好提供詞級字典 +
平行語料;(3) 中國 8% 可懂度教訓證明翻譯層是核心功能,LLM 是
規則工程之外最務實的翻譯層實作;(4) 每階段都能單獨交付價值。

## 5. 系統架構(推薦方案資料流)

```text
中文輸入
  → 斷詞(CKIP)+ 正規化
  → 翻譯層:LLM gloss 翻譯(受限詞彙 + 句型標記)⇄ 規則式 fallback
  → gloss 序列 + NMM 標記(疑問/否定/主題)
  → 詞庫檢索(recordings/lexicon.json,詞級)
  → 動作合成:中立段修剪 → canonical 正規化 → epenthesis 過渡
    (距離感知時長)→ 濾波平滑
  → NMM 疊加軌:句型 → 眉/頭/口型 blendshape
  → 既有 loadRecording() → 2D 骨架 / 3D VRM 虛擬人播放
```

新增模組全部落在「翻譯層 + 合成改良 + NMM 軌」,錄製/檢視/
虛擬人管線不動。詞庫 schema 需擴充:gloss ID、詞類、來源、
變體/方言標記(南北兩系打法有別)。

## 6. 分階段路線圖

| 階段 | 內容 | 依賴 |
|---|---|---|
| **P0 授權確認** | 查證文化部語料庫著作權條款(/copyright 頁或去函文化部);確認可否重製/衍生 | 無 |
| **P1 詞庫建置** | 文化部語料庫 API 批次抓取(407 筆:gloss+時間戳+MP4)→ 自家 extract 管線 → 依 wordList 切詞級片段 → 詞級 lexicon(含 gloss ID/詞類/來源 metadata);標註工具強化(批次、瀏覽、匯出);TASLI 新詞補充 | P0 |
| **P2 斷詞與檢索** | CKIP 斷詞、同義詞表、覆蓋率報告、缺詞回報 UI | P1 |
| **P3 翻譯層** | 規則式語序轉換(規則檔:SVO 基底、主題化、疑問句尾+NMM、時間詞前置、動結式倒序)+ LLM gloss 翻譯(few-shot 用語料庫平行例句);AB 並行比較 | P2 |
| **P4 動作合成改良** | Sign Stitching 配方:首尾中立段修剪、canonical pose 正規化、距離感知 epenthesis 時長、濾波;評估 pose-format 互轉 | P1 |
| **P5 非手部文法** | 句型標記 → 眉/頭/口型 blendshape 疊加軌(疑問皺眉、主題揚眉、否定搖頭、mouthing);對映語料庫眉眼頭嘴舌頰標註 | P3 |
| **P6 評估** | 聾人顧問審查流程(公視模式);「口型/表情有無」列一級指標;中期 back-translation | P3–P5 |
| **P7+ 學習式** | 平行資料累積 → SOKE 式檢索增強生成評估 | P6 |

**切入策略**(公視/NHK 共同路徑):優先做**樣板化限定領域**
(問候、天氣、固定句型教育內容),不做開放式翻譯——工程可達成,
也落在 WFD 對「預錄/樣板內容」的容許範圍。

## 7. TSL 語法要點(翻譯層規則依據)

- **語系**:源自日本手語(日治時期),共享約 70% 詞彙;與中國
  手語不互通。南北兩系方言(台北/中南部)同詞打法有別。
- **基本語序:SVO**(Fischer 2014 分類,head-initial)——與母語
  JSL 的 SOV 不同(受國語影響的近期演變)。**不可照搬 JSL 的 SOV**。
- **主題優先(topic-prominent)**:主題可前置,表面常呈 OSV
  (「我喜歡你」→「你‧我‧喜歡」);零代詞普遍。
- **呼應/方向動詞**:「打、追、告訴」用空間位置(loci)與移動
  方向表主受語;語序可為 OSV/SOV 配合空間指涉。生成時需在 3D
  空間布置指涉點(長期功能)。
- **分類詞述語**:手形代表物類與移動;需先建立名詞指涉。
- **NMM**:wh 疑問伴隨**皺眉**(wh 詞可 in-situ 或句末);主題
  伴隨**揚眉**;否定伴隨**搖頭**+句末否定詞;疑問句尾可加類
  「嗎」手勢(五指伸直掌心朝上)。
- **動結式倒序**:「滅火」自然手語先打「火」再打「滅」。
- **三種手語體系要分清**:自然手語(聾人母語,本計畫目標)、
  文法手語(按漢語詞序的人工混合語,教育部系統傾向)、文字手語
  (逐字,用於專有名詞)。素材與規則都要標明體系。
- 詳細規則查閱:戴浩一/蔡素娟團隊著作、吳宗憲 PCFG transfer
  論文;**所有規則需經聾人顧問驗證**。

## 8. 評估方法

- **不要只用骨架距離**:DTW-MJE 與人類判斷相關性差
  (arXiv:2510.07453);優先語意等價(back-translation、embedding
  指標)。工具:pose-evaluation。
- **一級指標:口型/表情有無**——聾人研究一致指出 NMM 是理解度
  關鍵,而 face blendshapes 是本專案既有優勢。
- **聾人審核迴圈**(公視模式):顧問共同制定打法 → 委員會審核 →
  封閉測試。TASLI(手譯員培訓、乙/丙級證照)是顧問人脈來源。

## 9. 風險與開放問題

1. **文化部語料庫授權未確認**——P0 必查,整個 P1 依賴它。
   備案:自行錄製 + TASLI 新詞 + 人工標註現有素材。
2. **文法手語 vs 自然手語定位**:教育部素材偏文法手語;若混用,
   會重蹈中國「8% 可懂度」覆轍。詞庫 metadata 必須標明來源體系。
3. **倫理底線**(WFD/WASLI 2018 聲明):不宣稱取代真人手譯員;
   限預錄/樣板內容;及早納入聾人審核。台灣社群未見公開反對
   avatar,但高度重視手譯員專業(2025 預算抗議);公視聾人主播
   牛暄文的期待是「打好很自然的手語」。
4. **Uncanny valley**:卡通化(Hand Talk)或極度擬真(Kara)都
   可行,半吊子擬真最差;VRM 動漫風落在安全側。
5. **官方重疊**:文化部語料庫站上已有「虛擬人應用」專區——需
   研究其定位,找差異化(本專案優勢:開放工具鏈、VRM 生態、
   瀏覽器即用、可自訂虛擬人)。
6. **授權地雷**:sign.mt 客戶端 CC BY-NC-SA(禁商用,參考架構
   可、抄碼不可);spoken-to-signed-translation 是 MIT 可用;
   ECCV 2024 有同名 SignAvatars 資料集(非商業授權,注意混淆)。
7. **現有 MV 素材有版權**:repo 維持 private;正式詞庫應改以
   授權乾淨的來源重建。

## 10. 參考資料

### 學術(SLP)

- SLRTP 2025 SLP Challenge:https://arxiv.org/html/2508.06951v1
- spoken-to-signed-translation(MIT):https://github.com/sign-language-processing/spoken-to-signed-translation / arXiv:2305.17714
- Sign Stitching(BMVC 2024):https://arxiv.org/abs/2405.07663
- Spoken2Sign:https://arxiv.org/abs/2401.04730 / https://github.com/FangyunWei/SLRT
- SOKE(ICCV 2025):https://arxiv.org/abs/2411.17799 / https://github.com/2000ZRL/SOKE
- T2S-GPT(ACL 2024):https://arxiv.org/abs/2406.07119
- SignLLM:https://arxiv.org/abs/2405.10718(模型未釋出)
- Ham2Pose(CVPR 2023):https://arxiv.org/abs/2211.13613
- AulSign:arXiv:2508.18183;LLM pseudo-gloss:https://arxiv.org/abs/2505.15438
- pose-format:https://github.com/sign-language-processing/pose / arXiv:2310.09066
- pose-evaluation:https://github.com/sign-language-processing/pose-evaluation
- 評估指標人評研究:https://arxiv.org/pdf/2510.07453
- 聾人 avatar 評估:https://arxiv.org/abs/2508.05358
- Wolfe《The myth of signing avatars》:https://aclanthology.org/2021.mtsummit-at4ssl.4.pdf
- sign.mt:https://github.com/sign/translate(CC BY-NC-SA)/ https://research.sign.mt/
- 論文追蹤:https://github.com/VIPL-SLP/awesome-sign-language-processing

### 商業系統

- Signapse:https://www.signapse.ai/post/how-does-our-ai-technology-work
- SiMAX:https://cordis.europa.eu/project/id/778421
- Kara Technologies:https://www.vicon.com/resources/case-studies/a-new-language-of-motion-capture/
- Hand Talk:https://www.handtalk.me/en/blog/how-were-hugo-and-maya-created/

### TSL 資源

- 文化部臺灣手語語料庫:https://tslcorpus.moc.gov.tw/(API:`/api/corpus/getCorpusList`、`findCorpusDetailByUuid`、`getCorpusStatistic`;站上有操作手冊與《語料標記說明書》PDF)
- 中正大學台灣手語線上辭典:https://twtsl.ccu.edu.tw/(約 3,500 詞條)
- 手語語言學台灣研究中心:https://taiwansign.ccu.edu.tw/(Lngsign@ccu.edu.tw)
- 教育部常用手語辭典:https://special.moe.gov.tw/signlanguage(偏文法手語,音韻分析見 https://www.tcda.org.tw/675)
- TASLI 新詞網:https://newtsl.taslifamily.org/(524+ 新詞);協會:https://taslifamily.org/
- 國家語言數位資源網彙整:https://ntlgportal.moc.gov.tw/NTLGPortal/RelatedLinks?nodeId=43
- 公視手語新聞:https://www.youtube.com/@slnewsptsTaiwan;SignTube:https://www.youtube.com/@tslsigner
- TSL 語法:Fischer (2014) Constituent Order in Sign Languages;Tai & Tsay (2009) Taiwan Sign Language and Beyond;https://www.mirrormedia.mg/story/20200820cul007
- 唯一 TSL 工具 repo(無資料):https://github.com/qavit/SLR

### 台灣/鄰近地區系統

- 公視×工研院「蕎蕎」:https://news.pts.org.tw/article/783667 、https://www.cna.com.tw/news/amov/202412090284.aspx
- 公視×NHK KIKI 合作:https://about.pts.org.tw/pr/latestnews/article/5271
- NHK 手話CG:https://news.web.nhk/kishou-shuwacg/;KIKI:https://www.tokyoforward2025.metro.tokyo.lg.jp/en/content/tokyo-2025-deaflympics-ambassador-kiki/
- 成大吳宗憲 中文→TSL:IEEE TPAMI 2007 https://pubmed.ncbi.nlm.nih.gov/17108381/;ACM TALIP 2007(PCFG transfer)
- CSL-Daily:https://ustc-slr.github.io/datasets/2021_csl_daily/
- vivo 手語數字人(CCL 2024):https://aclanthology.org/2024.ccl-3.43/
- TVB-HKSL-News(LREC 2024):https://tvb-hksl-news.github.io/
- 中國可懂度教訓:https://www.huxiu.com/article/303489.html
- WFD/WASLI 聲明:https://wfdeaf.org/resources/statement-on-use-of-signing-avatars/
- 台灣聾人協會手譯員預算抗議:https://news.pts.org.tw/article/735149
