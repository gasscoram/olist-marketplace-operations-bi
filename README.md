# Olist 多商家电商平台全过程经营诊断、履约原因分析与可视化监控看板

![CI](https://img.shields.io/badge/CI-unittest%20Passing-1B8A6B?style=flat-square) ![MySQL](https://img.shields.io/badge/MySQL-8.4%20Anti--Fanout-16697A?style=flat-square) ![Python](https://img.shields.io/badge/Python-3.11%20%7C%20QuantReg-102A2C?style=flat-square) ![PowerBI](https://img.shields.io/badge/Power%20BI-7%20Pages%20%7C%2083%20DAX-C85A32?style=flat-square) ![Web](https://img.shields.io/badge/GitHub%20Pages-Control%20Tower-1B8A6B?style=flat-square) ![License](https://img.shields.io/badge/License-MIT-52696B?style=flat-square)

> 基于巴西 Olist 真实多商家电商运营数据的数据仓库建设、履约原因分析、外文评论情感治理与 Power BI 可视化决策报表项目（2016 年 9 月 – 2018 年 10 月）

本项目基于多商家电商平台 **8 张核心业务表、99,441 笔真实订单、112,650 条商品交易明细、99,224 条客户评价（含 4.2 万余条葡萄牙语评论）** 展开端到端商业智能分析。

工作流程涵盖 **MySQL 8.4 防放大数仓清洗与口径统一**、**Python 葡萄牙语评价情感打分与差评原因分类、消费价值分层、动态送达期预测、卖家盈亏仿真与多因素风险评估**，以及 **Power BI 七页全宽顶部导航可视化数据报表与交互网页平台**（支持 `python python/run_all.py` 一键复现全部内容）。

> **工作流程**：先导入 `8` 张原始 CSV 业务表，由 MySQL 完成防放大清洗与专题核查（`sql/01~11`），再经 Python 执行文本原因分析、动态预计送达预测与统计建模（`python/01~07`），最终输出 Power BI 七页控制塔（`powerbi/olist_marketplace_bi.pbip`）、交互式控制塔网页（[docs/index.html](docs/index.html)）与一页简报（[executive_summary.pdf](assets/executive_summary.pdf)）。**完整企业级正式报告见 [05_executive_project_report.md](docs/05_executive_project_report.md)**，另附 [方法论与核心问题说明](docs/04_methodology_and_faq.md) 与 [自动化校验测试](tests/test_project_integrity.py)。

---

## 一、核心结论总览

| 分析模块 | 核心发现 | 业务启示 |
| :--- | :--- | :--- |
| **多表防放大与北极星口径** | 治理一单多付（2,961 笔多流水订单）、同单多评（547 笔）与缺失葡语类目，将主订单视图严格收敛至 `99,441` 单（零膨胀）。全站累计商品总额 `13,591,643.70 R$`，其中准时签收且评分 ≥ 4 星的**健康合格销售额达 `9,771,742.43 R$`（合格率 `71.90%`）**。 | 管理层考核应以健康合格销售额替代单纯名义下单额，挤出近三成因逾期与差评带来的隐性损耗。 |
| **履约时效悬崖与责任拆分** | 订单准时签收时 1–2 星差评率仅 `10.5%`，一旦逾期 `8–14` 天差评率升至 `80.2%`；在已签收逾期订单中，**`72.81%`（5,697 单）源于承运商干线慢**，`27.19%`（2,128 单）源于商家超时交运。 | 履约改善须商家发运预警与承运商干线调度及承诺期调整双轨并行。 |
| **区域物流、送达缓冲与集中度** | 核心州 `SP` 逾期率 `5.89%`，高单量州 `RJ`（`12,350` 单）达 `13.47%`，东北北部州 `MA` 达 `19.67%`；全站系统承诺平均比实际提前 **`+11.88` 天**，但 `17/71` 个核心类目贡献 `80%` 销售额，卖家销售额集中度指数达 **`0.7915`**。 | 收紧高冗余核心州承诺期增强体验，把缓冲天数定向加厚至高跨州走廊；重点整治头部家具类大件包材损耗。 |
| **外文评论情感与原因分析** | 清洗去重 `98,673` 条评价，对 `10,943` 条 1–2 星文字差评完成六大一级原因分类（配 200 条分层人工抽检调整样本 `nlp_qa_sample_200.csv`）：物流延迟或未送达占比达 **`57.56%`（6,299 条）**，其次为其他综合不满（`17.29%`）与错发漏发少件（`9.89%`）。 | 客户主观负向口碑与事实表物流逾期高度吻合，需在签收异常前主动介入预警与赔付安抚。 |
| **自然人复购与卖家风险结构** | 按 `customer_unique_id` 归并 `96,096` 位自然人，一次性买家占 `96.88%`，次月留存仅 `0.23%–0.69%`，而复购 2 单客户累计消费达一次性买家的近 `1.8` 倍（`245.08` 对比 `137.63 R$`）；供给侧前 50 名商家贡献 `32.9%` 销售额，活跃卖家中 `55` 家被列为高风险商家（均差评率 `30.0%`）。 | 平台高度依赖一次性拉新且尾部劣化明显，应优先重配高风险尾部商家流量，并建立高潜复购类目老客提醒。 |
| **年化合格销售额增收测算** | 基于近 12 个月（`2017-09` 至 `2018-08`）实测基线，协同落地商家交运预警（第一优先 `11.1 万`）、高逾期州干线分流（第二优先 `8.9 万`）与高风险卖家流量重配（第三优先 `8.1 万`），基准情景年化可挽回 **`+28.1 万 R$` 合格销售额**（区间 `16.1 万 ~ 40.2 万 R$`）。 | 为平台运力管理、商家治理与类目运营提供明确投入优先级与量化收益边界。 |
| **价值分层与分期运费特征** | 归并 `95,560` 位非取消单自然人后，核心高价值复购与高客单新客/沉睡客群合计占 `24.4%` 客户数却贡献 **`60.5%` 销售额**；信用卡 `10` 期以上订单平均消费达 `322 R$`（`1` 期 `83 R$` 的 `3.9` 倍）；运费占商品价比 `>=50%` 时差评率升至 `13.6%`。 | 对 `13,646` 名沉睡高客单客户实行精准礼券唤醒，并对高运费比低客单商品优化满减包邮凑单门槛。 |
| **多因素差评风险模型** | 基于 `95,127+` 已签收已评订单开展多因素风险评估（区分准确度 `72.6%`）：控制其余条件后，**签收逾期送达（风险倍数 `4.97`）与多件商品订单（风险倍数 `3.46`）**为最重要独立致差评因素；预测风险前 `10%` 订单实测差评率高达 **`49.0%`**。 | 履约系统可在出库与揽收阶段实时拦截高风险延迟单与多件拆包单，提前触发物流催派或客服安抚。 |
| **空间物流走廊与拆单风险** | 计算 27 州直线距离发现，`SP -> RJ` 虽仅 `361` 公里却出现 **`15.49%`** 高逾期率（`20.12%` 差评），远高于 `852` 公里的 `SP -> RS`（`7.59%`）；同时 **跨卖家拆单（`1,275` 单）逾期仅 `1.41%` 却爆发 `47.26%` 差评**（均分跌至 `2.85` 星），且 `<=0.5kg` 轻小件运费占比达 `19.76%`。 | 优化 `SP -> RJ` 核心拥堵干线分流，将拆单评价邀请推迟至全部子包裹签收后触发，并对轻小件推行组合凑单包邮。 |
| **动态送达天数预测与卖家盈亏** | 基于时间先后严格切分训练与验证集（历史 `64,248` / 后续 `32,145`）：以 85% 稳健把握推算的动态送达模型在缩短承诺期 `1.89` 天的同时将平均误差降至 **`10.80` 天**（官方 `12.76` 天，误差降 `15.4%`）且逾期率压低至 **`5.20%`**（官方 `6.01%`）；平台 `3,056` 家卖家盈亏仿真显示剔除尾部 `275` 家亏损卖家可净增利润 **`+25.24 万 R$`（`+17.93%`）**（清理最差 50 家即可挽回 `85.6%` 亏损）。 | 用 85% 把握动态送达模型替代固定长缓冲天数，并优先清退或整改最差 50 家高差评亏损商家。 |

---

## 二、数仓表结构与工程数据流

```mermaid
flowchart LR
    A["Bronze 原始层<br/>8 张 Olist CSV"] --> B["Silver 防放大数仓<br/>MySQL sql/01~11<br/>收敛 99,441 唯一订单"]
    B --> C["Gold 建模与仿真<br/>Python 01~07<br/>NLP/Haversine/QuantReg/P&L"]
    C --> D["BI 控制塔交付<br/>Power BI 7 页 83 DAX<br/>Web 控制塔 & 一页简报 PDF"]
```

```mermaid
erDiagram
    olist_customers ||--o{ olist_orders : "1:N 客户归属"
    olist_orders ||--|{ olist_order_items : "1:N 商品明细"
    olist_orders ||--|{ olist_order_payments : "1:N 支付流水"
    olist_orders ||--o{ olist_order_reviews : "1:N 客户评价"
    olist_products ||--o{ olist_order_items : "1:N 商品档案"
    product_category_translation ||--o{ olist_products : "1:N 类目英译"
    olist_sellers ||--o{ olist_order_items : "1:N 卖家归属"
    olist_order_reviews ||--o| olist_review_nlp_enriched : "1:0..1 NLP回写"
```

---

## 三、分析图表展示

### 1. 客户差评一级根因与配送逾期悬崖效应

近六成文字差评直指物流配送环节；当订单逾期超过 8 天时，1–2 星差评率由准时段的约 10.5% 急剧恶化至 80.2%。

![1至2星文字差评一级原因分布](assets/fig01_nlp_complaint_reasons.png)

![配送提前与逾期梯度对评分的悬崖冲击](assets/fig02_sla_cliff_impact.png)

### 2. 全周期月度销售规模与北极星合格率走势

2018 年 3 月受物流延误高峰影响，全站逾期率冲高至 21.4%，直接拖累合格 GMV 占比下探至 60.0%；履约稳定月份合格率可达 79.7%。

![全周期月度GMV与合格GMV走势](assets/fig03_qualified_gmv_trend.png)

### 3. 逾期订单责任拆解与重点州属履约表现

承运商干线延误占全部逾期单的 72.8%，且跨州履约逾期率显著高于同州履约；东北北部州属及里约州履约压力最为突出。

![逾期责任归属与重点州属履约差异](assets/fig04_delivery_attribution_states.png)

### 4. 核心商品类目履约与口碑四象限诊断

办公家具、家居装饰与床浴家纺处于右上角高逾期与高差评风险象限，而运动休闲、健康美容整体稳健处于左下象限。

![重点类目履约与口碑风险矩阵](assets/fig05_category_quality_matrix.png)

### 5. 真实自然人月度留存矩阵与复购贡献

按自然人归并后月度次月留存仅 0.2%–0.7%，仅 3.12% 的复购客户贡献了 5.73% 销售额，老客复购留存是全站长期增长短板。

![自然人月度留存热力图与复购结构](assets/fig06_cohort_retention_heatmap.png)

### 6. 供给侧卖家集中度与尾部高风险预警

全站前 50 名商家贡献 32.9% 销售额；在 ≥ 30 单的 634 家活跃卖家中，55 家高风险卖家以 7.1% 的销售额占比制造了高达 30.0% 的平均差评率。

![卖家集中度与高风险卖家暴露敞口](assets/fig07_seller_concentration_risk.png)

### 7. 三大重点措施年化合格销售额挽回测算

优先实施商家交运时效监管（第一优先）与高逾期州干线治理（第二优先），叠加高风险卖家流量重配（第三优先），年化基准合计可新增 28.1 万雷亚尔合格销售额。

![重点措施年化合格销售额增量测算](assets/fig08_business_impact_sizing.png)

### 8. 自然人价值分层、分期消费与运费负担口碑效应

三类高客单价值群体贡献 60.5% 全站销售额；高分期期数显著拉高平均订单金额，而极高运费比例持续推升低星差评风险。

![自然人价值分层与分期运费分析](assets/fig09_rfm_payment_freight.png)

### 9. 差评风险多因素排查与核验测试

签收逾期（风险倍数 4.97）与多件包裹订单（风险倍数 3.46）显著推升差评概率，风险评分最高前 10% 订单实测差评率达 49.0%（综合准确度 72.6%）。

![差评驱动多因素风险评估与校验](assets/fig10_bad_review_driver_model.png)

### 10. 巴西 27 州空间物流走廊、跨卖家拆单与商品重量运费结构

`SP -> RJ` 短途干线出现 15.5% 高逾期瓶颈；跨卖家拆单因未全部签收即邀评导致 47.3% 差评；轻小件面临 19.8% 高运费负担、超重件差评达 18.9%。

![巴西27州空间物流走廊与干线风险排行](assets/fig11_brazil_logistics_corridors.png)

![跨卖家拆单差评反差与商品重量运费分析](assets/fig12_split_order_and_weight_risk.png)

### 11. 基于历史预测后续订单的动态送达期与卖家净盈亏曲线

85% 稳健把握动态送达模型实现更快（承诺缩 1.89 天）且更准（逾期率降 0.81 个百分点、预测误差降 15.4%）；清退最差 50 家负贡献卖家即可拿回 85.6% 平台亏损，最优可达 `+25.2 万 R$`。

![动态预计送达模型预测与卖家净盈亏改善曲线](assets/fig13_eta_quantreg_and_seller_pnl.png)

---

## 四、项目结构

```text
olist-marketplace-operations-bi/
├── assets/                                   # Python 生成的 13 张高清中文分析图表（冰瓷雾灰 + 深云杉墨绿主题）与 1 页管理层简报 PDF
├── data/
│   ├── README.md                             # 原始 8 张 CSV 字典、脏数据清单与 MySQL 导入说明
│   ├── raw/                                  # 存放 8 张 Olist 原始 CSV 数据（不上传仓库）
│   └── processed/                            # NLP 回写表、抽检样本、汇总 CSV 与 20-Sheet Excel 控制塔数据包
├── docs/
│   ├── 01_business_problem.md                # 项目背景与业务分析目标说明
│   ├── 02_kpi_dictionary.md                  # 防连表放大规则与全链路 KPI 口径字典
│   ├── 03_business_insights_report.md        # 经营诊断核心结论与分优先级治理报告
│   ├── 04_methodology_and_faq.md             # 分析方法论说明与核心业务问题解答
│   ├── 05_executive_project_report.md        # 项目二完整正式经营报告与 90 天落地路线图
│   └── index.html                            # GitHub Pages 零依赖交互式 Web 控制塔（含 P&L 与 ETA 模拟器）
├── powerbi/
│   ├── olist_marketplace_bi.pbip             # Power BI 控制塔工程（21 张 TMDL 表、2 条星型关系、83 项 DAX 度量值、7 页全宽看板）
│   ├── olist_marketplace_bi.SemanticModel/   # TMDL 语义模型与中文指标度量值定义
│   ├── olist_marketplace_bi.Report/          # 全宽顶部导航控制塔布局（84 个原生组件）、7 套冰瓷深云杉底图与主题
│   └── POWERBI_BUILD_GUIDE.md                # Power BI 建模规范与页面说明手册
├── python/
│   ├── chart_style.py                        # 冰瓷雾灰 + 深云杉墨绿控制塔视觉样式与居中排版模块
│   ├── 01_nlp_review_enrichment.py           # 葡萄牙语评价情感打分、六大差评归因、200 条抽检样本及 fig01-02 绘制
│   ├── 02_generate_bi_exports_and_charts.py  # 防放大宽表重建、基础 BI Sheet 导出与 fig03-08 绘制
│   ├── 03_build_powerbi_pbip.py              # 自动构建全宽顶部控制塔 PBIP 模型、底图与 7 页驾驶舱
│   ├── 04_rfm_freight_bad_review_drivers.py  # RFM 分层、ETA 缓冲、Gini 系数与 Logistic 回归（回写 Excel 并出 fig09-10）
│   ├── 05_geospatial_corridors_and_split_orders.py # 27 州 Haversine 物流走廊、跨卖家拆单及商品重量分级分析（出 fig11-12）
│   ├── 06_eta_quantreg_and_seller_pnl.py     # QuantReg 动态 ETA 建模、卖家 P&L 净利仿真、fig13 出图与一页简报 PDF
│   ├── 07_build_interactive_web_app.py       # 生成零外部依赖交互式 Web 控制塔平台（docs/index.html）
│   └── run_all.py                            # 一键顺序运行全链路分析、图表生成与 Power BI 控制塔构建
├── sql/                                      # MySQL 8.4 全小写可重跑分层脚本
│   ├── 01_ddl.sql                            # 建库、9 张表结构、主键及索引
│   ├── 02_load_data.sql                      # 批量导入 8 张原始 CSV 并校验行数
│   ├── 03_data_quality_audit.sql             # 脏数据体检并创建 5 张防连表放大清洗视图
│   ├── 04_north_star_gmv_trends.sql          # 北极星合格 GMV 月度趋势与订单履约结构分析
│   ├── 05_delivery_sla_attribution.sql       # 配送延迟悬崖效应、阶段耗时与责任归因拆解
│   ├── 06_cohort_seller_risk.sql             # 自然人同期群留存、卖家集中度与高风险预警清单
│   ├── 07_bi_views.sql                       # 构建 4 张面向 BI 与 Python 联动的标准汇总视图
│   ├── 08_load_nlp_enriched.sql              # 将 Python 输出的 NLP 评价增强结果回写 MySQL
│   ├── 09_rfm_freight_payment_economics.sql  # 自然人 RFM 价值分层、信用卡分期与运费比影响分析
│   ├── 10_corridor_split_order_and_product_weight.sql # 跨州走廊、拆单结构、物理重量运费与关联组合分析
│   └── 11_seller_pnl_and_eta_features.sql    # 卖家 P&L 损益仿真与动态 ETA 无泄露特征提取
├── tests/                                    # 工程完整度、数据保真与合规则自动化单元测试（配 CI 工作流）
│   └── test_project_integrity.py
├── LICENSE                                   # MIT 开源许可协议
├── requirements.txt                          # Python 运行依赖清单
└── README.md                                 # 项目总览报告
```

---

## 五、本地运行步骤

### 1. MySQL 8.4 数仓清洗与分析
1. 将 Olist 8 张原始 CSV 放入 `data/raw/` 目录（Windows 下如使用 Navicat 本地路径导入遇到权限限制，请参照 [data/README.md](data/README.md) 完成授权或目录设置）。
2. 按编号依次在客户端运行 `sql/01_ddl.sql` 至 `sql/07_bi_views.sql`，以及专题分析脚本 `sql/09` 至 `sql/11`；全部脚本支持重复执行且不产生重复记录。

### 2. Python NLP 处理、BI 导出与统计建模
在项目根目录安装依赖后，推荐一键全量顺序复现：

```bash
pip install -r requirements.txt
python python/run_all.py
```
运行完成后，可将 `data/processed/olist_review_nlp_enriched.csv` 通过 `sql/08_load_nlp_enriched.sql` 回写至 MySQL，打通 `vw_bi_reviews_with_nlp` 联动视图。

### 3. Power BI Desktop 交互看板查看
使用 **Power BI Desktop** 打开 [powerbi/olist_marketplace_bi.pbip](powerbi/olist_marketplace_bi.pbip)，在主页点击刷新按钮加载 `data/processed/olist_bi_reporting_pack.xlsx`，即可交互浏览全部 7 个控制塔分析专题页面。

### 4. 打开交互式网页控制塔与自动化测试
- 浏览器直接打开 [docs/index.html](docs/index.html)（推送至 GitHub 并开启 Pages `main /docs` 后即可在线访问），支持跨州走廊筛选、动态送达模型对照及卖家净盈亏亏损治理滑块模拟。
```bash
python -m unittest discover -s tests -v
```
