# 作业3　复现实验

以下命令均在仓库根目录运行。实验环境为 Windows、WSL 2、Ubuntu 22.04 x86-64、Python 3.12 和 TuGraph 4.5.2。数据库启动脚本适用于 Linux 或 WSL。建议 Python 3.10 至 3.12，验证时保留 Python 断言。

## 一、离线复核

```bash
python3 lab/src/replay.py
python3 lab/src/annotation.py
python3 lab/src/supplement.py
```

只依赖 Python 标准库。脚本按问答编号、类别和规范名称核对 120 条问答的抽取指标与错项，输出表 3 的交叉计数和正反向改写题的错题编号。脚本读取 [脱敏边表](results/edges.json)，重建 8 张导入表与 import.json，复算 120 题的参考结果，核对 [四组逐题输出](results/runs.json) 及 [分组统计](results/comparison.json)。输出目录为 lab/private。原始短语定位需要本地问答原文，离线复核采用 [建图时的核验记录](results/verified.json)。按课件权重计算的结果见 [quality.json](results/quality.json)。

## 二、本地图数据库与问答页

在隔离的本机环境运行，不把数据库端口映射到公网。预留 7070、7687、8000 端口和约 4 GB 磁盘。启动脚本缺省下载并校验 TuGraph 与 libgfortran4 安装包，只解压到 lab/private/runtime，数据库每次建在新的临时目录中。若已备好包含 usr/local 和运行库的解包目录，可把绝对路径作为第一个参数传给 run.sh。

```bash
bash run.sh
```

浏览器打开 [TuGraph Browser](http://127.0.0.1:7070/)，连接本机 Bolt 7687，选择 medical。初次登录参照 [TuGraph 部署说明](https://tugraph-db.readthedocs.io/zh-cn/latest/3.quick-start/1.preparation.html) 设置口令。TuGraph 此版本的 Bolt 可能监听全部网卡，仅在隔离环境开启。只运行 REST 时可将脚本中的 bolt_port 设为 0。远端方案仅作设计，报告中实测结果来自本机。

第二个终端执行下列命令。首次安装依赖时须有 Python venv 与 pip。首次回放以及应用启动时分别在隐藏提示中输入本机图数据库口令。

```bash
python3 -m venv lab/private/venv
source lab/private/venv/bin/activate
python -m pip install -r lab/requirements.txt
python lab/src/replay.py --db
python lab/src/supplement.py --db
python lab/src/app.py --rules-only
```

[问答页](http://127.0.0.1:8000/) 支持中文查询、连接验证、统计与逐题回放。去掉 `--rules-only` 后可在启动时输入 DeepSeek 密钥，切换实时模型查询。密钥也可由进程环境 DEEPSEEK_API_KEY 提供。图数据库读取 TUGRAPH_USER 与 TUGRAPH_PASSWORD，未设置时使用本机 admin 和隐藏口令提示。请勿输入个人信息。模型模式调用官方服务，会产生 API 费用。

[接口测试页](http://127.0.0.1:8000/docs) 中，POST /api/disease/symptoms 接收 `{"name":"糖尿病"}`，POST /api/ask 接收 `{"question":"哪些疾病的问答把胃镜列为检查？","mode":"rule"}`。GET /health 返回实时计数。对比实验、单题回放、补充测试和知识抽取页显示保存的实验结果。结束后在两个服务终端分别按 Ctrl+C。

## 三、从原始问答重新抽取

使用独立副本完成本节，避免将新模型输出与已核验的快照混用。数据集见 [Chinese Medical Dialogue Dataset](https://tianchi.aliyun.com/dataset/90163)，CSV 来自 [作者固定版本](https://github.com/Toyhom/Chinese-medical-dialogue-data/tree/26724a4357fcd142f0cab81188cacf1a2dd8a827)。脚本校验文件摘要，按 GB18030 解码，固定随机种子 42。原文件也可预置到 lab/private/sample.csv。

```bash
python3 lab/src/source.py
python3 lab/src/extract.py
python3 lab/src/build.py
bash run.sh
```

第二条命令会将本次筛选的脱敏短文本发给 DeepSeek。重新抽取前应检查 lab/private/dialogs.json 的脱敏效果。抽取器逐条检查原文字符位置。规则法与模型共用规范化、边界和去重检查。初评采用 [36 条问答](src/reference.txt)，全样本评价采用 [120 条记录](results/annotation.csv)。两者仅用于本批语料的内部比较，未经医学专家核验。S、M、E、D 分别指症状、药名、检查和疾病，前缀减号表示识别实体但不应连边。评分以问答为单位去重，不要求预测短语的起止位置与标注完全一致。共同给定的主题不计入实体和关系目标。词典、别名与复核剔除表均为本次语料编制，参考集限于内部对照。建图阶段的筛选规则作用在抽取计分之后。

在第二个终端对新图运行以下命令。

```bash
python3 lab/src/suite.py
python3 lab/src/evaluate.py
python3 lab/src/replay.py
python3 lab/src/plot.py
```

套件在发送模型请求时只传递测试编号和问题，参考结果来自本地边表。模型调用采用 [DeepSeek 官方 API](https://api-docs.deepseek.com/zh-cn/)，模型名和本次词元统计见 [抽取记录](results/extraction_run.json) 与 [生成记录](results/generation_run.json)。每批结果按请求摘要在本地缓存。服务端模型可能更新，新图的节点及答案可能变化。若指定的反查目标不再存在，套件会中止并提示检查覆盖范围。重绘图表需微软雅黑或 Noto Sans CJK SC。原始 CSV、文本片段、私有缓存和口令均不随仓库发布。

## 四、标注复核与补充测试

表 2、表 3、图 6 和图 7 均采用全部 120 条问答。表 4 还保留原 36 条的初评结果，便于区分评价标准和样本范围变化的影响。表 5 的关系精确率取自表 2，按未舍入的数值计算总分。入库边表和问答测试集未随复核变动。

[标注记录](results/annotation.csv)中，S 表示症状，M 表示药品，E 表示检查，D 表示其他疾病。空白表示该项没有符合条件的记录。比如 Q005 的两种药名属于回复举例，计入实体识别，不计入关系抽取。

| 列名 | 含义 |
| --- | --- |
| id、sample | 问答编号。original 为初评的 36 条，added 为其余 84 条 |
| first、second | 两轮原始关系集合，用于定位分歧 |
| reference、mention_only | 最终计分的关系目标、仅计实体的名称。实体参考集取两列的并集 |
| decision、note | 规范化后与两轮标注的对应情况及取舍依据 |
| rule、model | 两种方法入库前的关系预测，保留统一计分前的词形 |
| selected、unlinked | 复核选定的关系目标和仅提及项，尚未执行本轮的名称归并 |
| rule_other、model_other | 两种方法识别到但未连边的其他实体 |

**判定方法**

- 当事人或代述者明确描述的症状才连边。区分既往否认、当前表现、回复举例和他人病史。标题与正文冲突时优先取完整的正文描述。
- 具体药品须在本例中使用、被问及或直接回应所问的用药和治疗问题。泛举的药名单列为提及，食物、原料、药品大类和残缺名称不计。同一对象在括号内外重复出现时只计一次。
- 检查须有明确项目，已查、直接问及或明确建议均可。仅有“复检”等动词不计。未满足前提的条件性检查只计提及。
- 其他疾病须明确为本例并存疾病，或回复明确描述其与主题的病因、演变关系。只作比较、推测或既往背景时不连边。标注反映原文表述，不验证医学结论。

[计分程序](src/annotation.py) 中的 ALIAS 统一异写，LOCAL 仅处理特定问答内的同指和短语边界，对参考集和两套预测使用同一套规则。Q006 的括号同指只在该问答中归并。Q101 的“咳嗽白痰”展开为两项。先在每条问答内去重，再汇总 TP、FP 和 FN 计算微平均指标。分歧按初始两列比较，共 68 条，其中 7 条经规范化后相同，46 条与第一轮相同，5 条与第二轮相同，另 10 条重新确定。两轮结果和抽取实验使用同一批文本，参考集不作为独立临床验证。

[分类型统计](results/by_relation.json)中的 original、rechecked、added 对应表 4 的前三行。后三行固定 120 条问答和两种方法的抽取结果，按相同的名称归并与去重规则，分别用第一轮标注（sensitivity.first）、第二轮标注（sensitivity.second）和最终复核结果（full）计分。entities 和 full 分别统计实体和关系，overlap 给出共同命中、各自命中及共同漏报的数量。直接运行 annotation.py 可校验数据，添加 --save 可刷新统计与错项。重新抽取时，build.py 用新结果更新预测列和评价文件，参考列与原两轮记录保持不变。

原 120 题与新增 24 题单独计分。[supplement.py](src/supplement.py) 把同一套别名放在规则匹配之前，核验[补充题原始输出](results/extra_predictions.json)和[逐题记录](results/supplement.json)。默认模式在边表上回放，--db 还向 medical 子图发送通过校验的只读查询。图 14 的提示词和图 16 的补充测试分别位于问答页的连接验证和补充测试选项卡。

若需重新请求 24 题，在独立副本中运行 python3 lab/src/supplement.py --generate --db --save。该命令仅发送补充题编号与问句，会产生 API 费用。复现本次统计应使用原有快照，重新抽取的图可能不再满足补充题的非空和空集条件。

## 五、结果解释

- [抽取指标](results/metrics.json) 与 [错误明细](results/errors.json) 保存入库复核前的 TP、FP、FN 及偏差项目。参考集与图谱来自同一批数据。
- [测试题](results/questions.json) 的 expected 是名称、来源编号配对后的有序集合。type 为空表示应拒答。非拒答题必须通过只读检查并成功执行，空集和拒答分开计分。strict 另核对关系类型、实体值与方向，四组的严格得分均与结果集得分一致。
- 管理界面的字号和对比度经过本地阅读适配，查询和返回值来自实际运行。课堂语料未经临床审核，问答页只检索语料，不提供诊疗建议。
