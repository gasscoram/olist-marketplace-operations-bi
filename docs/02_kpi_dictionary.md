# 数据治理规范与核心指标口径字典

## 1. 多表防连表放大清洗规范（`sql/03_data_quality_audit.sql`）

为防止 1 对多明细表直接关联主订单表造成 GMV 与订单行数重复膨胀，所有宽表与 BI 汇总视图均强制执行以下粒度收敛规则：

| 源数据表 | 原始行数 | 收敛后核心视图 | 收敛粒度与处理方式 |
| :--- | :---: | :--- | :--- |
| `olist_orders` | 99,441 | `vw_orders_master` | 主订单宽表基准行数严格保持 `99,441`，不因明细或支付拆分而放大。 |
| `olist_order_items` | 112,650 | `vw_order_items_agg` | 按 `order_id` 汇总商品件数、卖家数、`item_gmv` 与 `freight_total`；类目与卖家明细指标直接从订单商品明细表或 `(seller_id, order_id)` 去重层核算。 |
| `olist_order_payments` | 103,886 | `vw_order_payments_agg` | 合并一单多笔混合支付（`2,961` 笔多流水订单），汇总 `payment_total` 并取 `payment_sequential = 1` 作为主要支付方式。 |
| `olist_order_reviews` | 99,224 | `vw_order_reviews_latest` | 解决 `547` 笔订单多次评价与 `789` 个跨单复用编号冲突，按 `(review_answer_timestamp DESC, review_id DESC)` 保留每单最新一条评价。 |
| `olist_products` | 32,951 | `vw_products_cleaned` | 补齐缺失翻译的 `pc_gamer` 与 `portateis_cozinha_e_preparadores_de_alimentos`（映射为 `portable_kitchen_food_preparers`），空类目统一填补为 `unknown`。 |

---

## 2. 核心业务指标计算口径

| 指标名称 | 计算口径与公式逻辑 | 所在表 / 视图 |
| :--- | :--- | :--- |
| **是否完成签收（`is_delivered`）** | `order_status = 'delivered'` 且 `order_delivered_customer_date IS NOT NULL`。 | `vw_orders_master` |
| **是否逾期送达（`is_late_delivery`）** | 已完成签收且实际签收时间戳晚于承诺预计送达时间（`order_delivered_customer_date > order_estimated_delivery_date`）。 | `vw_orders_master` |
| **履约偏差天数（`delay_days`）** | 按自然日计算 `DATEDIFF(order_delivered_customer_date, order_estimated_delivery_date)`，正数为逾期天数，负数或零为准时/提前天数。 | `vw_orders_master` |
| **北极星合格订单（`is_qualified_order`）** | 同时满足三项条件：① 完成签收；② 实际签收时间 ≤ 承诺预计时间；③ 最新评价得分 `review_score >= 4`。 | `vw_orders_master` |
| **北极星合格 GMV（`qualified_gmv`）** | 仅统计 `is_qualified_order = 1` 订单的纯商品销售金额（`item_gmv`，不含运费）。 | `vw_orders_master` |
| **逾期责任拆分** | 在已签收逾期订单中，若 `order_delivered_carrier_date <= max_shipping_limit_date` 归为 **仅承运商干线延迟（商家按时交运）**；否则归为 **商家超时交运导致逾期**。 | `sql/05_delivery_sla_attribution.sql` |
| **自然人客户复购（Cohort）** | 通过 `olist_customers.customer_unique_id` 将 `99,441` 笔订单归并至 `96,096` 位真实自然人；按首次下单年月 `2017-01` 至 `2018-02` 追踪后续 `M1–M6` 月度留存。 | `sql/06_cohort_seller_risk.sql` |
| **卖家风险等级（`risk_level`）** | 订单数 `< 30` 归为 `低单量观察`；活跃卖家（`≥ 30` 单）满足 `1–2 星差评率 >= 25%` 或 `签收逾期率 >= 20%` 判为 `高风险`，满足 `>= 15%` 或 `>= 12%` 判为 `关注`，其余为 `健康`。 | `vw_bi_seller_scorecard` |
| **评论情感与差评原因分类** | 对去重后的 `98,673` 条评价进行情感打分，并对 `10,943` 条 1–2 星带文字差评归类至六大一级原因，抽检 `200` 条形成人工核对调整样本 `nlp_qa_sample_200.csv`。 | `olist_review_nlp_enriched` |
| **自然人 RFM 价值分群** | 剔除取消单后按 `customer_unique_id` 计算 `Recency / Frequency / Monetary`，划分 `核心高价值复购`（≥2单且≤180天且≥200 R$）、`一般复购客户`、`近期高消费新客`、`沉睡高客单客户` 与 `单次低客单长尾`。 | `sql/09` / `bi_rfm_segments.csv` |
| **差评独立驱动模型（Logistic）** | 在已签收且含评分订单中，控制多件订单、跨州履约、运费占商品价比与商品金额后，计算 `is_late_delivery`、`excess_delay_5d` 与 `seller_ship_overdue` 对 1–2 星差评发生的比值比（Odds Ratio）及模型 ROC-AUC。 | `bi_bad_review_drivers.csv` |
| **ETA 安全缓冲与供给基尼系数** | `ETA 安全缓冲 = DATEDIFF(order_estimated_delivery_date, order_delivered_customer_date)`（全站均值 `+11.88` 天）；按卖家纯商品 GMV 计算洛伦兹 **Gini 系数**（`0.7915`）并核算占 `80%` 总销额的核心类目个数（`17 / 71`）。 | `bi_eta_buffer_pareto.csv` |
