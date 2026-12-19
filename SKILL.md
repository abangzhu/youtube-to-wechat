---
name: youtube-to-wechat
description: 将演讲、课程、播客、访谈、网页和文档等来源整理为中文微信公众号文章，涵盖翻译与本地化、改写、修订、配图和发布准备。用于明确要求公众号稿或基于来源的中文文章；普通问答、仅摘要或仅翻译不自动触发。明确调用本技能时可只执行用户指定的步骤。
---

# 内容到微信公众号

让没看过原作的中文读者也能理解作者的发现、思考过程和判断依据，知道这些认识能用在哪里。压缩口语重复，保留独立观点、关键例子、分歧与限制。局部改稿复用已有材料，只执行相关步骤。

## 规则优先级

- 用户明确要求决定范围、读者、稿型、交付物和已授权操作；不能为风格偏好改变来源事实。
- 事实保真是内容底线：保留主体、归属、因果、概率、比较口径和适用条件。来源观点、事实与编辑推论需要可区分。
- **正文与审稿分开。** 正文直接讲人、事、观点和依据。用准确的主语、动词和范围限定结论。查证过程、缺证清单、取舍理由和整理者对材料的自评留在底稿或审稿记录。删去某项限制会误导读者时，把它写在相关判断旁。修订同样遵循[正文与编辑记录](references/narration-and-formatting.md#正文与编辑记录)。
- 在上述边界内，优先读者理解和当前稿型的用途，其次采用默认文风。例句和禁词提示只供诊断，不是必须复刻的答案。
- 格式、引号与术语拼写以 [narration-and-formatting.md](references/narration-and-formatting.md) 为唯一规范；来源与素材状态以各专项指南的契约为准。冲突时采用更具体的适用规则，不反复改回去。

## 先确定稿型和交付范围

从用户请求推断目标读者、已有知识水平和阅读用途。信息足够就执行；只有会显著改变成稿的重要歧义才询问。可在工作底稿中简记选择，不强制用户填表。

| 稿型 | 取舍 |
| --- | --- |
| 解释型公众号，默认 | 结论、必要原因、关键证据与适用边界。现场演示先讲发现，省去点击、接线和重复排错过程。 |
| 可复现教程 | 保留前提、必要步骤、代码、预期结果与关键失败处理。 |
| 忠实整理或译稿，明确要求时 | 保留约定范围内的原文结构、信息、归属和限定条件。 |

按信息价值决定篇幅，不凭视频时长套字数。原作有多个独立议题时，按约定范围分别处理。专题选编要让读者看得出所选范围。

默认交付正文、来源注记与标题候选。完整双语、深入人物背景、封面、摘要图和发布是按需产物；用户已选择的归档或发布配置继续有效。封面与摘要图在标题和正文确认后生成，避免重复制作。

## 1. 获取并核验来源

新任务目录用 YYYY-MM-DD-来源ID或slug，放在用户工作区，不能放入技能安装目录。原始来源只读保存；已有任务继续使用原目录。

| 来源 | 处理 |
| --- | --- |
| YouTube | 读取 [字幕获取与回退](references/youtube-transcript-fallback.md)。优先原声人工字幕，其次原声自动字幕；译文另存。 |
| 网页 | 提取完整正文、代码、表格和元信息。按原文顺序清点图文块，保留图与案例的对应关系。普通抓取不完整时使用当前可用浏览器工具，排除导航和广告。 |
| PDF、DOCX、Markdown、TXT | 用适合格式的工具读取全文；表格、扫描页和图片承载论点时检查原页，不能把抽取文本当作完整视觉内容。 |
| 用户粘贴文本 | 保存来源文本或放入底稿的原文段，不添加原文没有的作者、日期或 URL。 |

工具选择见 [tool-adapters.md](references/tool-adapters.md)。一次工具失败只说明本次获取失败，不等于来源不存在。区分获取状态与内容完整性；信息不足时明确限制，不把片段冒充完整来源。

视频和长来源保存原始文件与 source.json；字幕元数据、覆盖范围与 complete / partial / unknown / unavailable 状态遵循 [字幕契约](references/youtube-transcript-fallback.md)。关键数字、引用和论点要能定位回原文时间戳、页码或章节。

字幕完整只说明口语覆盖情况。遇到「看这里」、无口述的演示、图表或板书，按[信息覆盖指南](references/content-coverage.md)检查画面，即使正文不配图。

VTT 可运行：

~~~bash
python /实际技能目录/scripts/parse_vtt.py --keep-timestamps /任务目录/source.vtt
~~~

输出时间戳阅读文本与无损 cue JSON，原 VTT 保留。脚本默认拒绝覆盖；只有确认是要重新生成的派生文件时使用 --overwrite。不要把普通 TXT 当 VTT 输入。

## 2. 建立证据底稿

在 `transcript.md` 记录读者、稿型、主旨和待核查点。按[信息覆盖指南](references/content-coverage.md)从原作梳理各议题的观点、证据、例子与限制，再决定合并或取舍。短文用几条笔记即可。

引用原话保持准确，自动字幕的修订与编辑注和原始记录分开。事实核查优先针对影响主旨的数字、实体、归属和因果；发现来源本身有误时说明核查依据，不悄悄改成讲者说过正确答案。

口播里原样可查的数字和专名不必另记。幻灯片或图表上的数字、译文直接引语、推导出的数字、来源之外补充的内容，以及口播与画面不一致之处，登记到任务目录的 `evidence.json`，画面证据存成 `evidence/` 下的本地图片，规则见 [evidence-ledger.md](references/evidence-ledger.md)。写稿时数字只引用来源或账本里有的值。

外语来源或机器译文首次整理时读 [translation-quality.md](references/translation-quality.md)。先还原概念和语境，按中文习惯重组，定稿时回查关键表达。普通改写保留关键原话与译文即可；用户要求完整双语或归档配置需要时生成 bilingual-transcript.md，不能用概述替代忠实翻译。

人物背景只调查解释其观点所需的身份、相关经历或利益关系。资料不足时保持简短，不设人物小传最低字数。

## 3. 写稿

动笔前按[读者与文章价值](references/reader-resonance.md)在底稿顶部写下读者处境和全文带走点，留给冷读对照。按读者需要依次弄懂的问题安排章节。新稿读结构与叙述指南，其他材料按需选读。

| 文件 | 使用时机 |
| --- | --- |
| [fidelity-checklist.md](references/fidelity-checklist.md) | **写稿前按来源类型对号入座，写稿时遇到触发信号就核对**：对谈的发言人、数字坐实、专名补全、倍数基数、人物身份、加戏动词、因果与强度、课程讲座细节 |
| [article-structure.md](references/article-structure.md) | 选择结构、开头、记忆点，处理多议题、案例和演示 |
| [narration-and-formatting.md](references/narration-and-formatting.md) | 去口语化、保留人物声音、分开正文与审稿，处理归因、格式和术语 |
| [sentence-level-errors.md](references/sentence-level-errors.md) | 面向非专业读者写技术解释稿，或用户反馈「读不懂」时，先查[读者卡点](references/sentence-level-errors.md#6-技术解释与读者卡点)。单句问题按主语、因果或搭配定向精修 |
| [ai-voice-prohibitions.md](references/ai-voice-prohibitions.md) | 发现空泛、套话或重复转折时诊断，不要求禁词清零 |

解释型文章采用连续段落，必要时用 H2；教程可以用步骤、列表、表格和代码。结构服务理解，不以禁止某个 Markdown 元素代替编辑判断。代码保留原语法，中文说明放块外或合法注释内，不能将译文塞进可执行代码破坏语法。

公众号默认保留原作讲解案例、比较和推理所用的每张图，随对应段落编排。按[原图保留与验收](references/visual-capture.md#1-什么值得配图)逐图核对。遮住图片后，读者仍应理解关键结论。演示重点写具体条件、动作和结果，原因有据才写。过程能解释判断变化或帮助复现时保留。

## 4. 自审与修订

按 [self-review.md](references/self-review.md) 检查事实、读者理解、表达与格式。事实层有三道关口，证明力不同，顺序做：

1. 写稿人自查并登记账本。这只算自述，不能作为通过依据。
2. 可追溯性检查，要求 0 error：

~~~bash
python /实际技能目录/scripts/check_evidence.py /任务目录/article.md --stage awaiting-title
~~~

它只检查数字、直接引语和专名在来源或账本里**有没有出处**，不证明正确。

3. 独立核验由不参与写作的新上下文按 [claims-audit.md](references/claims-audit.md) 执行。从原作检查遗漏，再从成稿逐条回查断言，两项都记入 `claims-audit.md`。账本仅供定位。修订后按该指南第 5 节验收。

事实层是否过关由这三道关口的结果决定，不由写稿人读完觉得没问题决定。

读者层同样不能自评。事实关口通过后做一次[冷读测试](references/cold-read.md)：让没见过来源的新上下文只读 `article.md`，复述发现，试着用它判断类似问题或解释人物立场，标出理解障碍、自带知识和多余的编辑旁白，产出 `cold-read.md`，再与动笔前写下的带走点对照。

表达与格式层再用只读辅助命令：

~~~bash
python /实际技能目录/scripts/check_article.py /任务目录/article.md --stage awaiting-title
~~~

`check_article.py` 只扫格式错误和少量固定短语，**0 命中不是质量证据**，不要把它写进事实或表达的结论。改完复查受影响内容；改动涉及数字、引语或归属时，重新过相应关口。表达层的风格提示允许判断后保留，重要理解障碍消除即可，不规定每轮必须改几处。

## 5. 标题、素材与交付状态

按 [title-and-publishing.md](references/title-and-publishing.md) 拟 3–5 个标题。用户未指定标题时保留候选，确认后再写正式 H1；用户已明确授权自行定稿时直接选择并完成。已有标题的局部修订不重新触发选择。对照正文做一次[手机扫读](references/reader-resonance.md#4-全文验收)，候选标题也不能夸大。

| 状态 | 验收 |
| --- | --- |
| draft | 正在整理或修订；标出未解决的来源限制。 |
| awaiting-title | `check_evidence.py` 0 error，`claims-audit.md` 满足[双向核验交付条件](references/claims-audit.md#5-写稿人如何处理)；新稿另有 `cold-read.md`，其中的卡点已修改或写明保留理由；标题候选可供选择；允许无 H1，最终封面不要求存在。 |
| ready | 用户已选定、指定标题或授权自行定稿，H1 与正文一致，事实关口仍然成立（改标题或正文后重过受影响部分）；请求的封面、配图等交付物已完成。只写稿的任务不要求生成图片。 |

状态是稿件交付状态，独立于 source.json 的来源完整性状态。部分来源只有在用户明确接受该范围、正文准确说明限制时，才可作为该范围的完整交付。

原作有说明图或稿件需要配图时，按 [visual-capture.md](references/visual-capture.md) 的 assets.json 契约记录素材。需要封面时读 [cover-art-guide.md](references/cover-art-guide.md)，使用模板再读 [cover-card-template.md](references/cover-card-template.md)。摘要图仅在帮助理解时使用，见 [article-summary-image.md](references/article-summary-image.md)。

[外部引用与来源行](references/narration-and-formatting.md#图片链接与来源行)默认用纯文字署名。正文、图注、文末来源与公众号排版稿不加外部引用超链接，网址保存在底稿。

用户要求发布到 Notion 时再读 [publish-to-notion.md](references/publish-to-notion.md)。根据当前连接器能力执行已授权操作，记录结果与缺项；准备好本地稿不等于发布成功。

## 维护与回归

每条规则只在一个文件中定义；其他文件链接过去。新增反馈先成为案例，只有确认共同错误机制与适用边界后才提升为规则。精选对照见 [editorial-cases.md](references/examples/editorial-cases.md)。

新规则入库前先分级：问「这样改，读者得到的事实会不会不同」。会的是 **F 类失真**，写进 [fidelity-checklist.md](references/fidelity-checklist.md)，必须有触发信号、核对动作和真实错例；只是难懂的是 C 类，放 [sentence-level-errors.md](references/sentence-level-errors.md)；词汇偏好和句式品味是 T 类，只留案例，不增加规则。

修改脚本运行 python -m unittest discover -s tests；`check_evidence.py` 的行为契约以 tests/test_check_evidence.py 为准，先改测试再改实现。修改内容规则读取 [evals/evals.json](evals/evals.json)，按改动选对应固定材料做独立 forward-test；不要给测试者预期答案或诊断结论。来源获取与发布用 integration case 单独验证，不把网络可用性混入文字质量分数。

完整重构至少验证本地化、长指南、中文改写、演示与教程取舍、归属与数字、受保护内容，以及标题确认的多轮交付。事实忠实、独立可理解、取舍和自然度分别判断，不合并为禁词数量或一个总分。记录测试版本、输入、结果与未验证范围。
