# 证据账本

用于登记**检查器无法自己从来源里找到**的关键事实。账本是写稿人对读者的承诺：每条都能被别人复核，而不是「我看过了」。格式和来源状态契约见 [narration-and-formatting.md](narration-and-formatting.md) 与 [youtube-transcript-fallback.md](youtube-transcript-fallback.md)，本文件只定义账本。

## 1. 什么必须登记，什么不用

最小账本原则：口播或原文里**原样可查**的数字和专名，不用登记，`check_evidence.py` 会直接在来源文件里找。只有下面几类需要一条账本记录：

| 情形 | basis | 为什么检查器找不到 |
| --- | --- | --- |
| 幻灯片、图表、画面上的数字或名称 | `slide` | 不在字幕里；口播常只说「约 95%」，画面才是精确值 |
| 文章里进入正文的**译文直接引语** | `spoken` / `document` | 引语是中文，来源是英文，需要登记原文才可核对 |
| 由来源数字算出来的数字（倍数、比率、差值） | `derived` | 来源里没有这个值 |
| 来源之外补充的数字、专名、全称（招股书、官方文档、论文） | `external` | 不在任务来源文件中 |
| 为说明而构造的假设数字（「只拿到 80 分时……」） | `illustrative` | 不是事实；登记是为了让它在文中被写成假设 |

口播与画面数值不一致，或自动字幕疑误经回听更正时，不论上表哪一类都要加 `conflict`。

## 2. 文件与字段

文件名 `evidence.json`，放在任务目录；画面证据放 `evidence/`。

```json
{
  "version": 1,
  "claims": [
    {
      "id": "n1",
      "type": "number",
      "text": "94.8%",
      "basis": "slide",
      "locator": "16:33",
      "evidence_file": "evidence/frame-993.jpg",
      "conflict": {"other": "口播约 95%", "resolution": "采用画面精确值 94.8%"}
    },
    {"id": "n2", "type": "number", "text": "3.13", "basis": "derived",
     "derived_from": ["n3", "n4"], "formula": "6.23 / 1.99"},
    {"id": "q1", "type": "quote", "text": "我们一周内把成本降了九成", "zh": "我们一周内把成本降了九成",
     "basis": "spoken", "locator": "12:03",
     "source_text": "we cut our costs by ninety percent in a week"},
    {"id": "e1", "type": "entity", "text": "WarpBench", "basis": "external",
     "source_ref": "https://example.com/warpbench 第 3 节"}
  ]
}
```

- `type`：`number`、`entity`、`quote`。因果、归属、条件不进账本，由 [claims-audit.md](claims-audit.md) 核对。
- `text`：写成文章里出现的样子。`quote` 的 `zh` 是文章中的引语，`source_text` 是来源原文，保留来源语言。
- `basis` 为 `spoken`、`slide`、`document` 时必须有 `locator`（时间戳、页码或章节）。
- `external` 必须有 `source_ref`，写到能点进去复核的程度（URL 加页码或小节）。
- `derived` 只用于数字，`derived_from` 必须是账本里已有的 id，`formula` 写出算式和口径（分子、分母、单位）。
- `conflict` 必须写 `resolution`：采用哪个值，依据是什么。

## 3. 画面证据要落盘

幻灯片和图表上的数字，把截图存成 `evidence/frame-<秒>.jpg` 并在账本里指向它，不要只在笔记里留一个远程图片地址（会失效，也无法离线复核）。存完要**实际看图**，确认数字、单位、图例和样本量，再写账本。取图方法见 [visual-capture.md](visual-capture.md)。

遇到口播与画面冲突时先回看原视频段落，再裁决。通常画面上的精确值优于口头的概数，但画面是预测图、旧版本或口头已更正时不适用。把裁决写进 `conflict`，不要悄悄选一个。

## 4. 检查器验证什么、不验证什么

```bash
python /实际技能目录/scripts/check_evidence.py /任务目录/article.md --stage awaiting-title
```

验证（只读，不改文件）：

- 文章里每个需要核对的数字、直接引语是否在来源文件或账本里有出处；
- 账本里 `spoken` / `document` 的数值、专名、`source_text` 是否真的出现在来源里；
- `slide` 的 `evidence_file` 是否存在于任务目录内；`derived` 的输入和算式是否齐全；`conflict` 是否有裁决。

不验证：含义是否被翻译或概括歪了、归属是否正确、因果是否成立、`illustrative` 是否在文中被写成假设、画面数字是否与图片一致。这些交给 [claims-audit.md](claims-audit.md) 的独立核验。**通过只表示有出处，不表示正确。**

自动忽略：年份、日期、时间戳、`第 N`、1 到 10 的整数、版本号（GPT-5.6）、「约 15 分钟处」这类视频定位，以及代码、链接和「内容来源」行。专名未在来源中出现只给警告，因为编辑补充和英文全称很常见；补充内容登记为 `external` 可消除警告。

旧任务没有账本时，用 `--also 旧底稿.md` 把当时的笔记当作来源，只用于补查历史稿件，新任务不要依赖。

## 5. 常见误用

- 把 `illustrative` 用在真实数据上来躲过检查。核验者会逐条核对这类数字在文中是否被明确写成假设。
- 为通过检查把笔记当作来源。笔记是写稿人自己的理解，不是证据。
- 为凑齐账本把每个口播数字都登记一遍。账本越短越容易被复核。
