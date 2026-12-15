# Olist 全宽顶部导航供应链控制塔 Power BI 说明文档

## 1. 打开与一键刷新说明

1. 使用 **Power BI Desktop（2024 及以上版本，支持 PBIP 项目格式）** 双击打开：
   - [olist_marketplace_bi.pbip](./olist_marketplace_bi.pbip)
2. 看板数据源指向本地 `20-Sheet` 集成 Excel 汇报工作簿：
   - `data/processed/olist_bi_reporting_pack.xlsx`
3. 在项目根目录运行 `python python/run_all.py` 可一键重新生成评论情感分类结果、全部 `20` 张 Excel 工作表、`13` 张控制塔图表、`1` 页简报 PDF 及 7 页全宽顶部导航 Power BI 可视化数据报表，然后在 Power BI Desktop 主页点击刷新按钮即可同步。

---

## 2. 视觉布局特征（区分于左侧边栏模板）

- **冰瓷雾灰配深云杉墨绿控制塔主题（`OlistExecutiveTheme.json`）**：顶部 `68px` 深云杉横幅承载品牌徽标、横向页面导航与核心基线指标卡片，彻底释放下方 `1872px` 全宽工作区给宽表与控制塔对比图。
- **次级筛选带与居中楷体视觉规范**：页面标题清晰居中，下拉筛选器水平停靠右侧；指标卡采用左侧 `5px` 语义色条，视觉容器采用居中楷体标题与仿宋说明。

---

## 3. 语义模型结构（21 张 TMDL 表 · 2 条星型关系 · 83 个中文 DAX 度量值）

| 表名 | 数据粒度 / 用途 | 核心字段 / 指标归属 |
| :--- | :--- | :--- |
| `bi_dim_date` | 标准日历维表（`Time`） | `date_key`, `year_num`, `quarter_num`, `month_num`, `year_month_str`, `weekday_cn` |
| `bi_daily_orders_sla` | 日级订单与履约事实表 | `order_date`, `customer_state`, `delivery_route`, `orders`, `item_gmv`, `qualified_gmv` |
| `bi_category_daily` | 类目日级销售与评分事实表 | `order_date`, `category_en`, `customer_state`, `item_cnt`, `item_gmv`, `qualified_gmv` |
| `bi_seller_scorecard` | 卖家经营与风险评分卡维表 | `seller_id`, `seller_state`, `seller_gmv`, `late_rate_pct`, `bad_review_1_2_pct`, `risk_level` |
| `bi_sla_delay_buckets` | 履约提前/逾期区间表 | `bucket_order`, `delay_bucket`, `orders`, `avg_review_score`, `bad_review_1_2_pct` |
| `bi_late_root_cause` | 逾期订单责任归属表 | `late_root_cause`, `late_orders`, `share_pct`, `avg_delay_days` |
| `bi_state_logistics` | 重点州属物流效率对比表 | `customer_state`, `delivered_orders`, `late_rate_pct`, `avg_freight_brl`, `bad_review_1_2_pct` |
| `bi_cohort_retention` | 月度新客同期群 M1–M6 留存矩阵 | `cohort_month`, `cohort_users`, `m1_pct` ~ `m6_pct` |
| `bi_customer_frequency` | 真实自然人复购与 LTV 分层 | `freq_bucket`, `user_cnt`, `total_gmv`, `avg_ltv_brl` |
| `bi_nlp_summary` | NLP 差评六大一级根因汇总 | `complaint_reason`, `review_cnt`, `share_pct`, `late_delivery_rate_pct`, `avg_sentiment_score` |
| `bi_impact_sizing` | 三大举措年化合格销售额测算 | `priority`, `lever_name`, `conservative_uplift_brl`, `base_uplift_brl`, `optimistic_uplift_brl` |
| `bi_rfm_segments` | 自然人消费价值五大分层 | `rfm_segment`, `user_cnt`, `user_share_pct`, `total_gmv_brl`, `gmv_share_pct` |
| `bi_freight_payment_summary` | 信用卡分期客单与运费比汇总 | `dimension`, `bucket`, `orders`, `order_share_pct`, `metric_value` |
| `bi_bad_review_drivers` | 多因素差评风险倍数与区分度 | `feature_cn`, `odds_ratio`, `or_ci_low`, `or_ci_high`, `p_value`, `model_roc_auc` |
| `bi_eta_buffer_pareto` | 州属预计送达缓冲与集中度统计 | `customer_state`, `avg_eta_promised_days`, `avg_actual_days`, `avg_buffer_days`, `seller_gini` |
| `bi_logistics_corridors` | 巴西跨州物流走廊与直线距离 | `corridor`, `corridor_km`, `orders`, `late_rate_pct`, `avg_freight_brl`, `bad_review_pct` |
| `bi_order_structure_risk` | 订单拆包结构（单件/同卖家/跨卖家拆单） | `order_structure`, `orders`, `late_rate_pct`, `avg_review_score`, `bad_review_pct` |
| `bi_product_weight_sla` | 商品物理重量分档与运费比对照 | `weight_band`, `band_order`, `freight_to_price_pct`, `late_rate_pct`, `bad_review_pct` |
| `bi_eta_ml_benchmark` | 按历史预测后续订单动态送达模型对照 | `model_name`, `mae_days`, `rmse_days`, `avg_promised_days`, `late_rate_pct` |
| `bi_seller_pnl_curve` | 3,056 家卖家扣除声誉损耗后净利改善曲线 | `removed_sellers_k`, `platform_net_profit_brl`, `profit_uplift_brl`, `profit_uplift_pct` |
| `核心指标` | 集中存放 `83` 个中文指标公式 | 包含合格销售额、预计送达缓冲、卖家集中度、风险倍数、走廊逾期、预测误差、卖家净贡献及年化增收 |

### 星型模型关系
- `bi_daily_orders_sla[order_date]` (`*`) ──► `bi_dim_date[date_key]` (`1`)
- `bi_category_daily[order_date]` (`*`) ──► `bi_dim_date[date_key]` (`1`)

---

## 4. 七大控制塔分析页面概览

| 页序 | 页面名称 | 核心内容与关联数据表 | 顶部右侧筛选器 |
| :---: | :--- | :--- | :--- |
| **1** | **经营总览** | 5 项核心指标 + 月度总与合格销售额复合趋势、三大重点措施排序、三档情景测算台账、支付方式占比 | 年份、履约路线 |
| **2** | **履约时效** | 4 项核心指标 + 时效延迟冲击、重点州属预计送达与实际交付缓冲对比、州属台账、逾期责任拆解 | 年份、客户州属 |
| **3** | **类目诊断** | 4 项核心指标（含 `>15kg` 超重件差评率）+ 头部集中类目合格销售额对比（`17/71` 占 `80%`）、月度件数与合格率、全量台账、差评排行 | 年份、客户州属 |
| **4** | **口碑原因页** | 4 项核心指标（含模型区分准确度 `0.726`）+ 六大评论投诉原因排序、多因素差评风险倍数、评论统计明细表、环形结构 | 年份、履约路线 |
| **5** | **用户留存** | 4 项核心指标（含信用卡 7 至 10 期客单均价）+ 自然人价值客群销售额贡献、月度留存折线、月度新客留存明细表、购买频次累计消费 | 首次下单月份 |
| **6** | **卖家与测算** | 4 项核心指标（含卖家销售集中度指数 `0.7915`）+ 卖家梯队销售额分布、三档情景区间图、风险评分卡明细、风险等级占比 | 风险等级、卖家梯队 |
| **7** | **走廊与预测** | 4 项核心指标（含 85% 稳健动态模型误差、清退亏损户后平台净利）+ 跨州走廊逾期排行、拆单结构对比、预计送达模型明细、卖家盈亏净利改善曲线 | 发货州、收货州 |
