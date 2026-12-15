# -*- coding: utf-8 -*-
"""
项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/03_build_powerbi_pbip.py
脚本用途：基于 20-Sheet olist_bi_reporting_pack.xlsx 自动构建「冰瓷雾灰 + 深云杉墨绿」全宽顶部导航供应链控制塔（.pbip）：
          1. 21 张 TMDL 语义模型表（20 张 Excel 业务/统计/预测/测算表 + 「核心指标」度量值表）、2 条星型关系与 82 个中文 DAX 度量值
          2. Pillow 2x 超采样渲染 7 套全宽顶部双栏（深云杉导航栏 + 筛选带）+ 左侧竖条语义 KPI 卡的 1920x1080 控制塔画布
          3. 7 页全交互驾驶舱（经营总览 / 履约时效 / 类目诊断 / 口碑归因 / 用户留存 / 卖家与测算 / 走廊与预测），完全区分于项目一的左栏期刊排版
执行方式：python python/03_build_powerbi_pbip.py（支持幂等重复运行）
"""

import json
import shutil
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


# 一、项目目录与平台框架路径定义
PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXCEL_PATH = PROJECT_ROOT / "data" / "processed" / "olist_bi_reporting_pack.xlsx"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
REPORT_NAME = "olist_marketplace_bi"
SM_DIR = POWERBI_DIR / f"{REPORT_NAME}.SemanticModel"
SM_DEF_DIR = SM_DIR / "definition"
REPORT_DIR = POWERBI_DIR / f"{REPORT_NAME}.Report"
REPORT_DEF_DIR = REPORT_DIR / "definition"
REG_RES_DIR = REPORT_DIR / "StaticResources" / "RegisteredResources"
SHARED_BASE_THEME_SRC = (
    PROJECT_ROOT.parent
    / "ecommerce-growth-funnel-abtest"
    / "powerbi"
    / "maven_growth_dashboard.Report"
    / "StaticResources"
    / "SharedResources"
    / "BaseThemes"
    / "Fluent2-CY26SU12.json"
)
SHARED_BASE_THEME_DST = (
    REPORT_DIR
    / "StaticResources"
    / "SharedResources"
    / "BaseThemes"
    / "Fluent2-CY26SU12.json"
)


def make_id(key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"olist-pbi:{key}"))


def make_short_id(key: str) -> str:
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"olist-pbi:{key}").hex[:20]


# 二、TMDL 语义模型元数据定义（20 张 Excel 表 + 82 个中文 DAX 度量值）
EXCEL_TABLES = [
    {
        "name": "bi_dim_date",
        "sheet": "bi_dim_date",
        "data_category": "Time",
        "columns": [
            ("date_key", "dateTime", "date", "yyyy-mm-dd", "none", True),
            ("year_num", "int64", "int", "0", "none", False),
            ("quarter_num", "int64", "int", "0", "none", False),
            ("month_num", "int64", "int", "0", "none", False),
            ("year_month_str", "string", "text", None, "none", False),
            ("weekday_cn", "string", "text", None, "none", False),
        ],
    },
    {
        "name": "bi_daily_orders_sla",
        "sheet": "bi_daily_orders_sla",
        "columns": [
            ("order_date", "dateTime", "date", "yyyy-mm-dd", "none", False),
            ("order_year_month", "string", "text", None, "none", False),
            ("customer_state", "string", "text", None, "none", False),
            ("delivery_route", "string", "text", None, "none", False),
            ("primary_payment_type", "string", "text", None, "none", False),
            ("orders", "int64", "int", "#,0", "sum", False),
            ("delivered_orders", "int64", "int", "#,0", "sum", False),
            ("late_orders", "int64", "int", "#,0", "sum", False),
            ("qualified_orders", "int64", "int", "#,0", "sum", False),
            ("item_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("freight_total", "double", "num", '"R$" #,0.00', "sum", False),
            ("qualified_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("payment_total", "double", "num", '"R$" #,0.00', "sum", False),
            ("reviewed_orders", "int64", "int", "#,0", "sum", False),
            ("bad_review_orders", "int64", "int", "#,0", "sum", False),
            ("five_star_orders", "int64", "int", "#,0", "sum", False),
            ("score_sum", "double", "num", "0", "sum", False),
            ("delivery_days_sum", "double", "num", "0", "sum", False),
            ("delivery_days_cnt", "int64", "int", "#,0", "sum", False),
            ("late_delay_days_sum", "double", "num", "0", "sum", False),
            ("late_delay_days_cnt", "int64", "int", "#,0", "sum", False),
        ],
    },
    {
        "name": "bi_category_daily",
        "sheet": "bi_category_daily",
        "columns": [
            ("order_date", "dateTime", "date", "yyyy-mm-dd", "none", False),
            ("order_year_month", "string", "text", None, "none", False),
            ("category_en", "string", "text", None, "none", False),
            ("customer_state", "string", "text", None, "none", False),
            ("item_cnt", "int64", "int", "#,0", "sum", False),
            ("item_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("qualified_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("freight_total", "double", "num", '"R$" #,0.00', "sum", False),
            ("delivered_items", "int64", "int", "#,0", "sum", False),
            ("late_items", "int64", "int", "#,0", "sum", False),
            ("reviewed_items", "int64", "int", "#,0", "sum", False),
            ("bad_review_items", "int64", "int", "#,0", "sum", False),
            ("score_sum", "double", "num", "0", "sum", False),
        ],
    },
    {
        "name": "bi_seller_scorecard",
        "sheet": "bi_seller_scorecard",
        "columns": [
            ("seller_id", "string", "text", None, "none", False),
            ("seller_state", "string", "text", None, "none", False),
            ("order_cnt", "int64", "int", "#,0", "sum", False),
            ("item_cnt", "int64", "int", "#,0", "sum", False),
            ("seller_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("qualified_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("delivered_orders", "int64", "int", "#,0", "sum", False),
            ("late_orders", "int64", "int", "#,0", "sum", False),
            ("carrier_handed_orders", "int64", "int", "#,0", "sum", False),
            ("seller_ship_overdue_orders", "int64", "int", "#,0", "sum", False),
            ("reviewed_orders", "int64", "int", "#,0", "sum", False),
            ("bad_review_orders", "int64", "int", "#,0", "sum", False),
            ("score_sum", "double", "num", "0", "sum", False),
            ("avg_review_score", "double", "num", "0.00", "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
            ("bad_review_1_2_pct", "double", "num", "0.00", "average", False),
            ("seller_tier", "string", "text", None, "none", False),
            ("risk_level", "string", "text", None, "none", False),
        ],
    },
    {
        "name": "bi_sla_delay_buckets",
        "sheet": "bi_sla_delay_buckets",
        "columns": [
            ("bucket_order", "int64", "int", "0", "none", False),
            ("delay_bucket", "string", "text", None, "none", False),
            ("orders", "int64", "int", "#,0", "sum", False),
            ("order_share_pct", "double", "num", "0.00", "average", False),
            ("avg_review_score", "double", "num", "0.00", "average", False),
            ("bad_review_1_2_pct", "double", "num", "0.00", "average", False),
            ("five_star_rate_pct", "double", "num", "0.00", "average", False),
        ],
        "sort_by": {"delay_bucket": "bucket_order"},
    },
    {
        "name": "bi_late_root_cause",
        "sheet": "bi_late_root_cause",
        "columns": [
            ("late_root_cause", "string", "text", None, "none", False),
            ("late_orders", "int64", "int", "#,0", "sum", False),
            ("share_pct", "double", "num", "0.00", "average", False),
            ("avg_delay_days", "double", "num", "0.00", "average", False),
            ("avg_review_score", "double", "num", "0.00", "average", False),
        ],
    },
    {
        "name": "bi_state_logistics",
        "sheet": "bi_state_logistics",
        "columns": [
            ("customer_state", "string", "text", None, "none", False),
            ("delivered_orders", "int64", "int", "#,0", "sum", False),
            ("cross_state_rate_pct", "double", "num", "0.00", "average", False),
            ("avg_delivery_days", "double", "num", "0.00", "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
            ("avg_freight_brl", "double", "num", '"R$" #,0.00', "average", False),
            ("avg_review_score", "double", "num", "0.00", "average", False),
            ("bad_review_1_2_pct", "double", "num", "0.00", "average", False),
            ("total_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("qualified_gmv", "double", "num", '"R$" #,0.00', "sum", False),
        ],
    },
    {
        "name": "bi_cohort_retention",
        "sheet": "bi_cohort_retention",
        "columns": [
            ("cohort_month", "string", "text", None, "none", False),
            ("cohort_users", "int64", "int", "#,0", "sum", False),
            ("m1_pct", "double", "num", "0.00", "average", False),
            ("m2_pct", "double", "num", "0.00", "average", False),
            ("m3_pct", "double", "num", "0.00", "average", False),
            ("m4_pct", "double", "num", "0.00", "average", False),
            ("m5_pct", "double", "num", "0.00", "average", False),
            ("m6_pct", "double", "num", "0.00", "average", False),
        ],
    },
    {
        "name": "bi_customer_frequency",
        "sheet": "bi_customer_frequency",
        "columns": [
            ("freq_bucket", "string", "text", None, "none", False),
            ("user_cnt", "int64", "int", "#,0", "sum", False),
            ("user_share_pct", "double", "num", "0.00", "average", False),
            ("total_orders", "int64", "int", "#,0", "sum", False),
            ("total_gmv", "double", "num", '"R$" #,0.00', "sum", False),
            ("gmv_share_pct", "double", "num", "0.00", "average", False),
            ("avg_ltv_brl", "double", "num", '"R$" #,0.00', "average", False),
        ],
    },
    {
        "name": "bi_nlp_summary",
        "sheet": "bi_nlp_summary",
        "columns": [
            ("complaint_reason", "string", "text", None, "none", False),
            ("review_cnt", "int64", "int", "#,0", "sum", False),
            ("share_pct", "double", "num", "0.00", "average", False),
            ("late_delivery_rate_pct", "double", "num", "0.00", "average", False),
            ("avg_order_gmv", "double", "num", '"R$" #,0.00', "average", False),
            ("avg_sentiment_score", "double", "num", "0.000", "average", False),
        ],
    },
    {
        "name": "bi_impact_sizing",
        "sheet": "bi_impact_sizing",
        "columns": [
            ("priority", "string", "text", None, "none", False),
            ("lever_name", "string", "text", None, "none", False),
            ("baseline_metric", "string", "text", None, "none", False),
            ("assumption_base", "string", "text", None, "none", False),
            ("conservative_uplift_brl", "double", "num", '"R$" #,0', "sum", False),
            ("base_uplift_brl", "double", "num", '"R$" #,0', "sum", False),
            ("optimistic_uplift_brl", "double", "num", '"R$" #,0', "sum", False),
        ],
    },
    {
        "name": "bi_rfm_segments",
        "sheet": "bi_rfm_segments",
        "columns": [
            ("rfm_segment", "string", "text", None, "none", False),
            ("user_cnt", "int64", "int", "#,0", "sum", False),
            ("user_share_pct", "double", "num", "0.00", "average", False),
            ("total_gmv_brl", "double", "num", '"R$" #,0', "sum", False),
            ("gmv_share_pct", "double", "num", "0.00", "average", False),
            ("avg_recency_days", "double", "num", "0.0", "average", False),
            ("avg_monetary_brl", "double", "num", '"R$" #,0.00', "average", False),
        ],
    },
    {
        "name": "bi_freight_payment_summary",
        "sheet": "bi_freight_payment_summary",
        "columns": [
            ("dimension", "string", "text", None, "none", False),
            ("bucket", "string", "text", None, "none", False),
            ("orders", "int64", "int", "#,0", "sum", False),
            ("order_share_pct", "double", "num", "0.00", "average", False),
            ("metric_value", "double", "num", "0.00", "average", False),
        ],
    },
    {
        "name": "bi_bad_review_drivers",
        "sheet": "bi_bad_review_drivers",
        "columns": [
            ("feature", "string", "text", None, "none", False),
            ("feature_cn", "string", "text", None, "none", False),
            ("coef", "double", "num", "0.0000", "average", False),
            ("odds_ratio", "double", "num", "0.00", "average", False),
            ("or_ci_low", "double", "num", "0.00", "average", False),
            ("or_ci_high", "double", "num", "0.00", "average", False),
            ("p_value", "double", "num", "0.0000", "average", False),
            ("is_significant", "string", "text", None, "none", False),
            ("model_roc_auc", "double", "num", "0.0000", "average", False),
        ],
    },
    {
        "name": "bi_eta_buffer_pareto",
        "sheet": "bi_eta_buffer_pareto",
        "columns": [
            ("customer_state", "string", "text", None, "none", False),
            ("delivered_orders", "int64", "int", "#,0", "sum", False),
            ("avg_eta_promised_days", "double", "num", "0.00", "average", False),
            ("avg_actual_days", "double", "num", "0.00", "average", False),
            ("avg_buffer_days", "double", "num", "0.00", "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
            ("seller_gini", "double", "num", "0.0000", "average", False),
            ("pareto_80_cat_cnt", "int64", "int", "0", "average", False),
            ("total_cat_cnt", "int64", "int", "0", "average", False),
        ],
    },
    {
        "name": "bi_logistics_corridors",
        "sheet": "bi_logistics_corridors",
        "columns": [
            ("corridor", "string", "text", None, "none", False),
            ("seller_state", "string", "text", None, "none", False),
            ("customer_state", "string", "text", None, "none", False),
            ("corridor_km", "double", "num", "#,0.0", "average", False),
            ("orders", "int64", "int", "#,0", "sum", False),
            ("avg_delivery_days", "double", "num", "0.00", "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
            ("avg_freight_brl", "double", "num", '"R$" #,0.00', "average", False),
            ("bad_review_pct", "double", "num", "0.00", "average", False),
            ("gmv_brl", "double", "num", '"R$" #,0', "sum", False),
        ],
    },
    {
        "name": "bi_order_structure_risk",
        "sheet": "bi_order_structure_risk",
        "columns": [
            ("order_structure", "string", "text", None, "none", False),
            ("orders", "int64", "int", "#,0", "sum", False),
            ("avg_items", "double", "num", "0.00", "average", False),
            ("avg_price_brl", "double", "num", '"R$" #,0.00', "average", False),
            ("avg_freight_brl", "double", "num", '"R$" #,0.00', "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
            ("avg_review_score", "double", "num", "0.00", "average", False),
            ("bad_review_pct", "double", "num", "0.00", "average", False),
        ],
    },
    {
        "name": "bi_product_weight_sla",
        "sheet": "bi_product_weight_sla",
        "columns": [
            ("weight_band", "string", "text", None, "none", False),
            ("band_order", "int64", "int", "0", "none", False),
            ("items", "int64", "int", "#,0", "sum", False),
            ("avg_price_brl", "double", "num", '"R$" #,0.00', "average", False),
            ("avg_freight_brl", "double", "num", '"R$" #,0.00', "average", False),
            ("freight_to_price_pct", "double", "num", "0.00", "average", False),
            ("avg_delivery_days", "double", "num", "0.00", "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
            ("bad_review_pct", "double", "num", "0.00", "average", False),
        ],
        "sort_by": {"weight_band": "band_order"},
    },
    {
        "name": "bi_eta_ml_benchmark",
        "sheet": "bi_eta_ml_benchmark",
        "columns": [
            ("model_order", "int64", "int", "0", "none", False),
            ("model_name", "string", "text", None, "none", False),
            ("mae_days", "double", "num", "0.00", "average", False),
            ("rmse_days", "double", "num", "0.00", "average", False),
            ("avg_promised_days", "double", "num", "0.00", "average", False),
            ("avg_buffer_days", "double", "num", "0.00", "average", False),
            ("late_rate_pct", "double", "num", "0.00", "average", False),
        ],
        "sort_by": {"model_name": "model_order"},
    },
    {
        "name": "bi_seller_pnl_curve",
        "sheet": "bi_seller_pnl_curve",
        "columns": [
            ("removed_sellers_k", "int64", "int", "0", "none", False),
            ("remaining_sellers", "int64", "int", "#,0", "sum", False),
            ("platform_net_profit_brl", "double", "num", '"R$" #,0', "average", False),
            ("profit_uplift_brl", "double", "num", '"R$" #,0', "average", False),
            ("profit_uplift_pct", "double", "num", "0.00", "average", False),
            ("removed_gmv_share_pct", "double", "num", "0.00", "average", False),
        ],
    },
]

DAX_MEASURES = [
    ("订单总数", "SUM('bi_daily_orders_sla'[orders])", "#,0"),
    ("已签收订单数", "SUM('bi_daily_orders_sla'[delivered_orders])", "#,0"),
    ("逾期订单数", "SUM('bi_daily_orders_sla'[late_orders])", "#,0"),
    ("北极星合格订单数", "SUM('bi_daily_orders_sla'[qualified_orders])", "#,0"),
    ("总商品GMV", "SUM('bi_daily_orders_sla'[item_gmv])", '"R$" #,0'),
    ("合格GMV", "SUM('bi_daily_orders_sla'[qualified_gmv])", '"R$" #,0'),
    ("合格GMV占比", "DIVIDE([合格GMV], [总商品GMV], 0)", "0.00%"),
    ("签收逾期率", "DIVIDE([逾期订单数], [已签收订单数], 0)", "0.00%"),
    ("全站差评率", "DIVIDE(SUM('bi_daily_orders_sla'[bad_review_orders]), SUM('bi_daily_orders_sla'[reviewed_orders]), 0)", "0.00%"),
    ("全站五星好评率", "DIVIDE(SUM('bi_daily_orders_sla'[five_star_orders]), SUM('bi_daily_orders_sla'[reviewed_orders]), 0)", "0.00%"),
    ("全站平均评分", "DIVIDE(SUM('bi_daily_orders_sla'[score_sum]), SUM('bi_daily_orders_sla'[reviewed_orders]), 0)", "0.00"),
    ("平均配送天数", "DIVIDE(SUM('bi_daily_orders_sla'[delivery_days_sum]), SUM('bi_daily_orders_sla'[delivery_days_cnt]), 0)", "0.00"),
    ("平均逾期天数", "DIVIDE(SUM('bi_daily_orders_sla'[late_delay_days_sum]), SUM('bi_daily_orders_sla'[late_delay_days_cnt]), 0)", "0.00"),
    ("总运费金额", "SUM('bi_daily_orders_sla'[freight_total])", '"R$" #,0'),
    ("跨州履约GMV", "CALCULATE([总商品GMV], 'bi_daily_orders_sla'[delivery_route] = \"跨州履约\")", '"R$" #,0'),
    ("时效区间订单数", "SUM('bi_sla_delay_buckets'[orders])", "#,0"),
    ("时效区间差评率", "AVERAGE('bi_sla_delay_buckets'[bad_review_1_2_pct])", "0.00"),
    ("时效区间均分", "AVERAGE('bi_sla_delay_buckets'[avg_review_score])", "0.00"),
    ("时效区间五星率", "AVERAGE('bi_sla_delay_buckets'[five_star_rate_pct])", "0.00"),
    ("逾期归因订单数", "SUM('bi_late_root_cause'[late_orders])", "#,0"),
    ("逾期归因占比", "AVERAGE('bi_late_root_cause'[share_pct])", "0.00"),
    ("承运商干线延迟占比", "DIVIDE(CALCULATE(SUM('bi_late_root_cause'[late_orders]), 'bi_late_root_cause'[late_root_cause] = \"仅承运商干线延迟（商家按时交运）\"), SUM('bi_late_root_cause'[late_orders]), 0)", "0.00%"),
    ("州属签收订单数", "SUM('bi_state_logistics'[delivered_orders])", "#,0"),
    ("州属逾期率", "AVERAGE('bi_state_logistics'[late_rate_pct])", "0.00"),
    ("州属差评率", "AVERAGE('bi_state_logistics'[bad_review_1_2_pct])", "0.00"),
    ("州属均运费", "AVERAGE('bi_state_logistics'[avg_freight_brl])", '"R$" #,0.00'),
    ("州属均交付天数", "AVERAGE('bi_state_logistics'[avg_delivery_days])", "0.00"),
    ("类目售出件数", "SUM('bi_category_daily'[item_cnt])", "#,0"),
    ("类目商品GMV", "SUM('bi_category_daily'[item_gmv])", '"R$" #,0'),
    ("类目合格GMV", "SUM('bi_category_daily'[qualified_gmv])", '"R$" #,0'),
    ("类目合格率", "DIVIDE([类目合格GMV], [类目商品GMV], 0)", "0.00%"),
    ("类目逾期率", "DIVIDE(SUM('bi_category_daily'[late_items]), SUM('bi_category_daily'[delivered_items]), 0)", "0.00%"),
    ("类目差评率", "DIVIDE(SUM('bi_category_daily'[bad_review_items]), SUM('bi_category_daily'[reviewed_items]), 0)", "0.00%"),
    ("类目平均评分", "DIVIDE(SUM('bi_category_daily'[score_sum]), SUM('bi_category_daily'[reviewed_items]), 0)", "0.00"),
    ("NLP文字差评数", "SUM('bi_nlp_summary'[review_cnt])", "#,0"),
    ("差评归因占比", "AVERAGE('bi_nlp_summary'[share_pct])", "0.00"),
    ("物流延迟主因占比", "DIVIDE(CALCULATE(SUM('bi_nlp_summary'[review_cnt]), 'bi_nlp_summary'[complaint_reason] = \"物流延迟/未送达\"), SUM('bi_nlp_summary'[review_cnt]), 0)", "0.00%"),
    ("差评关联逾期率", "AVERAGE('bi_nlp_summary'[late_delivery_rate_pct])", "0.00"),
    ("差评平均客单价", "AVERAGE('bi_nlp_summary'[avg_order_gmv])", '"R$" #,0.00'),
    ("NLP平均情绪分", "AVERAGE('bi_nlp_summary'[avg_sentiment_score])", "0.000"),
    ("同期群新增人数", "SUM('bi_cohort_retention'[cohort_users])", "#,0"),
    ("M1留存率", "AVERAGE('bi_cohort_retention'[m1_pct])", "0.00"),
    ("M2留存率", "AVERAGE('bi_cohort_retention'[m2_pct])", "0.00"),
    ("M3留存率", "AVERAGE('bi_cohort_retention'[m3_pct])", "0.00"),
    ("M6留存率", "AVERAGE('bi_cohort_retention'[m6_pct])", "0.00"),
    ("自然人总数", "SUM('bi_customer_frequency'[user_cnt])", "#,0"),
    ("复购客户占比", "DIVIDE(CALCULATE(SUM('bi_customer_frequency'[user_cnt]), 'bi_customer_frequency'[freq_bucket] <> \"1_单次购买客户\"), SUM('bi_customer_frequency'[user_cnt]), 0)", "0.00%"),
    ("复购客户GMV占比", "DIVIDE(CALCULATE(SUM('bi_customer_frequency'[total_gmv]), 'bi_customer_frequency'[freq_bucket] <> \"1_单次购买客户\"), SUM('bi_customer_frequency'[total_gmv]), 0)", "0.00%"),
    ("分层用户数", "SUM('bi_customer_frequency'[user_cnt])", "#,0"),
    ("分层LTV", "AVERAGE('bi_customer_frequency'[avg_ltv_brl])", '"R$" #,0.00'),
    ("卖家总数", "DISTINCTCOUNT('bi_seller_scorecard'[seller_id])", "#,0"),
    ("高风险卖家数", "CALCULATE(DISTINCTCOUNT('bi_seller_scorecard'[seller_id]), 'bi_seller_scorecard'[risk_level] = \"高风险\")", "#,0"),
    ("卖家总GMV", "SUM('bi_seller_scorecard'[seller_gmv])", '"R$" #,0'),
    ("卖家合格GMV", "SUM('bi_seller_scorecard'[qualified_gmv])", '"R$" #,0'),
    ("卖家合格率", "DIVIDE([卖家合格GMV], [卖家总GMV], 0)", "0.00%"),
    ("卖家签收逾期率", "DIVIDE(SUM('bi_seller_scorecard'[late_orders]), SUM('bi_seller_scorecard'[delivered_orders]), 0)", "0.00%"),
    ("卖家差评率", "DIVIDE(SUM('bi_seller_scorecard'[bad_review_orders]), SUM('bi_seller_scorecard'[reviewed_orders]), 0)", "0.00%"),
    ("基准年化合格GMV增量", "SUM('bi_impact_sizing'[base_uplift_brl])", '"R$" #,0'),
    ("保守年化合格GMV增量", "SUM('bi_impact_sizing'[conservative_uplift_brl])", '"R$" #,0'),
    ("乐观年化合格GMV增量", "SUM('bi_impact_sizing'[optimistic_uplift_brl])", '"R$" #,0'),
    ("RFM客户数", "SUM('bi_rfm_segments'[user_cnt])", "#,0"),
    ("RFM销售GMV", "SUM('bi_rfm_segments'[total_gmv_brl])", '"R$" #,0'),
    ("差评比值比OR", "AVERAGE('bi_bad_review_drivers'[odds_ratio])", "0.00"),
    ("模型ROC_AUC", "AVERAGE('bi_bad_review_drivers'[model_roc_auc])", "0.000"),
    ("ETA承诺均天数", "AVERAGE('bi_eta_buffer_pareto'[avg_eta_promised_days])", "0.00"),
    ("实际交付均天数", "AVERAGE('bi_eta_buffer_pareto'[avg_actual_days])", "0.00"),
    ("ETA安全缓冲天数", "AVERAGE('bi_eta_buffer_pareto'[avg_buffer_days])", "0.00"),
    ("卖家GMV基尼系数", "AVERAGE('bi_eta_buffer_pareto'[seller_gini])", "0.0000"),
    ("跨卖家拆单订单数", "CALCULATE(SUM('bi_order_structure_risk'[orders]), 'bi_order_structure_risk'[order_structure] = \"跨卖家拆单 (>=2卖家)\")", "#,0"),
    ("跨卖家拆单差评率", "CALCULATE(AVERAGE('bi_order_structure_risk'[bad_review_pct]), 'bi_order_structure_risk'[order_structure] = \"跨卖家拆单 (>=2卖家)\")", "0.00"),
    ("跨卖家拆单逾期率", "CALCULATE(AVERAGE('bi_order_structure_risk'[late_rate_pct]), 'bi_order_structure_risk'[order_structure] = \"跨卖家拆单 (>=2卖家)\")", "0.00"),
    ("SP至RJ干线逾期率", "CALCULATE(AVERAGE('bi_logistics_corridors'[late_rate_pct]), 'bi_logistics_corridors'[corridor] = \"SP->RJ\")", "0.00"),
    ("超重件差评率", "CALCULATE(AVERAGE('bi_product_weight_sla'[bad_review_pct]), 'bi_product_weight_sla'[weight_band] = \">15kg 超重件\")", "0.00"),
    ("轻小件运费货值比", "CALCULATE(AVERAGE('bi_product_weight_sla'[freight_to_price_pct]), 'bi_product_weight_sla'[weight_band] = \"<=0.5kg 轻小件\")", "0.00"),
    ("动态P85预测MAE", "CALCULATE(AVERAGE('bi_eta_ml_benchmark'[mae_days]), 'bi_eta_ml_benchmark'[model_name] = \"QuantReg P85 动态SLA\")", "0.00"),
    ("官方ETA预测MAE", "CALCULATE(AVERAGE('bi_eta_ml_benchmark'[mae_days]), 'bi_eta_ml_benchmark'[model_name] = \"Olist 官方 ETA\")", "0.00"),
    ("动态P85逾期率", "CALCULATE(AVERAGE('bi_eta_ml_benchmark'[late_rate_pct]), 'bi_eta_ml_benchmark'[model_name] = \"QuantReg P85 动态SLA\")", "0.00"),
    ("清退后最优平台净利", "MAX('bi_seller_pnl_curve'[platform_net_profit_brl])", '"R$" #,0'),
    ("走廊签收逾期率", "AVERAGE('bi_logistics_corridors'[late_rate_pct])", "0.00"),
    ("拆包结构差评率", "AVERAGE('bi_order_structure_risk'[bad_review_pct])", "0.00"),
    ("拆包结构逾期率", "AVERAGE('bi_order_structure_risk'[late_rate_pct])", "0.00"),
    ("平台净贡献(R$)", "AVERAGE('bi_seller_pnl_curve'[platform_net_profit_brl])", '"R$" #,0'),
    ("高分期客单均价", "CALCULATE(AVERAGE('bi_freight_payment_summary'[metric_value]), 'bi_freight_payment_summary'[dimension] = \"信用卡分期与支付\", 'bi_freight_payment_summary'[bucket] = \"4_信用卡7~10期\")", '"R$" #,0.00'),
]


# 三、PBIP 工程骨架与 TMDL 模型生成器
def build_pbip_scaffold() -> None:
    POWERBI_DIR.mkdir(parents=True, exist_ok=True)
    SM_DIR.mkdir(parents=True, exist_ok=True)
    SM_DEF_DIR.mkdir(parents=True, exist_ok=True)
    (SM_DEF_DIR / "cultures").mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DEF_DIR.mkdir(parents=True, exist_ok=True)
    REG_RES_DIR.mkdir(parents=True, exist_ok=True)
    SHARED_BASE_THEME_DST.parent.mkdir(parents=True, exist_ok=True)

    pbip_payload = {
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{REPORT_NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    }
    (POWERBI_DIR / f"{REPORT_NAME}.pbip").write_text(
        json.dumps(pbip_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pbir_payload = {
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{REPORT_NAME}.SemanticModel"}},
    }
    (REPORT_DIR / "definition.pbir").write_text(
        json.dumps(pbir_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (SM_DIR / "definition.pbism").write_text(
        json.dumps({"version": "4.2", "settings": {}}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report_platform = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": REPORT_NAME},
        "config": {"version": "2.0", "logicalId": make_id("platform:report")},
    }
    (REPORT_DIR / ".platform").write_text(
        json.dumps(report_platform, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    sm_platform = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": REPORT_NAME},
        "config": {"version": "2.0", "logicalId": make_id("platform:sm")},
    }
    (SM_DIR / ".platform").write_text(
        json.dumps(sm_platform, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    version_json = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0",
    }
    (REPORT_DEF_DIR / "version.json").write_text(
        json.dumps(version_json, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (SM_DEF_DIR / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1606\n", encoding="utf-8")
    (SM_DEF_DIR / "cultures" / "zh-CN.tmdl").write_text("cultureInfo zh-CN\n", encoding="utf-8")

    if not SHARED_BASE_THEME_SRC.exists():
        raise FileNotFoundError(f"缺少 Fluent2 基础主题文件: {SHARED_BASE_THEME_SRC}")
    shutil.copy2(SHARED_BASE_THEME_SRC, SHARED_BASE_THEME_DST)


def build_tmdl_files() -> None:
    cache_abf = SM_DIR / ".pbi" / "cache.abf"
    if cache_abf.exists():
        cache_abf.unlink()

    tables_dir = SM_DEF_DIR / "tables"
    if tables_dir.exists():
        shutil.rmtree(tables_dir)
    tables_dir.mkdir(parents=True, exist_ok=True)

    m_type_map = {"date": "type date", "int": "Int64.Type", "num": "type number", "text": "type text"}
    excel_str = str(EXCEL_PATH)

    for tbl in EXCEL_TABLES:
        tname = tbl["name"]
        sort_map = tbl.get("sort_by", {})
        lines = [f"table {tname}", f"\tlineageTag: {make_id('tbl:' + tname)}"]
        if tbl.get("data_category"):
            lines.append(f"\tdataCategory: {tbl['data_category']}")
        lines.append("")

        m_types = []
        for col_name, dtype, m_key, fmt, summ, is_key in tbl["columns"]:
            m_types.append(f'{{"{col_name}", {m_type_map[m_key]}}}')
            lines.append(f"\tcolumn {col_name}")
            lines.append(f"\t\tdataType: {dtype}")
            if is_key:
                lines.append("\t\tisKey")
            if fmt:
                lines.append(f"\t\tformatString: {fmt}")
            lines.append(f"\t\tlineageTag: {make_id(f'col:{tname}.{col_name}')}")
            if col_name in sort_map:
                lines.append(f"\t\tsortByColumn: {sort_map[col_name]}")
            lines.append(f"\t\tsummarizeBy: {summ}")
            lines.append(f"\t\tsourceColumn: {col_name}")
            lines.append("")

        m_types_joined = ", ".join(m_types)
        lines.extend(
            [
                f"\tpartition {tname} = m",
                "\t\tmode: import",
                "\t\tsource =",
                "\t\t\t\tlet",
                f'\t\t\t\t    Source = Excel.Workbook(File.Contents("{excel_str}"), null, true),',
                f'\t\t\t\t    Target_Sheet = Source{{[Item="{tbl["sheet"]}",Kind="Sheet"]}}[Data],',
                "\t\t\t\t    PromotedHeaders = Table.PromoteHeaders(Target_Sheet, [PromoteAllScalars=true]),",
                f"\t\t\t\t    ChangedType = Table.TransformColumnTypes(PromotedHeaders,{{{m_types_joined}}})",
                "\t\t\t\tin",
                "\t\t\t\t    ChangedType",
                "",
            ]
        )
        (tables_dir / f"{tname}.tmdl").write_text("\n".join(lines), encoding="utf-8")

    m_lines = ["table 核心指标", f"\tlineageTag: {make_id('tbl:核心指标')}", ""]
    for m_name, expr, fmt in DAX_MEASURES:
        m_lines.extend(
            [
                f"\tmeasure {m_name} = {expr}",
                f"\t\tformatString: {fmt}",
                f"\t\tlineageTag: {make_id('msr:' + m_name)}",
                "",
            ]
        )
    m_lines.extend(
        [
            "\tcolumn _占位列",
            "\t\tdataType: string",
            "\t\tisHidden",
            f"\t\tlineageTag: {make_id('col:核心指标._占位列')}",
            "\t\tsummarizeBy: none",
            "\t\tsourceColumn: _占位列",
            "",
            "\tpartition 核心指标 = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\t\tlet",
            '\t\t\t\t    Source = #table({"_占位列"}, {{"Measures"}})',
            "\t\t\t\tin",
            "\t\t\t\t    Source",
            "",
        ]
    )
    (tables_dir / "核心指标.tmdl").write_text("\n".join(m_lines), encoding="utf-8")

    rels = [
        ("bi_daily_orders_sla.order_date", "bi_dim_date.date_key"),
        ("bi_category_daily.order_date", "bi_dim_date.date_key"),
    ]
    rel_lines = []
    for from_col, to_col in rels:
        rel_lines.extend(
            [
                f"relationship {make_id(f'rel:{from_col}->{to_col}')}",
                f"\tfromColumn: {from_col}",
                f"\ttoColumn: {to_col}",
                "",
            ]
        )
    (SM_DEF_DIR / "relationships.tmdl").write_text("\n".join(rel_lines), encoding="utf-8")

    table_names_order = [t["name"] for t in EXCEL_TABLES] + ["核心指标"]
    ref_lines = [
        "model Model",
        "\tculture: zh-CN",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: zh-CN",
        "\tvalueFilterBehavior: independent",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 1",
        "",
        'annotation PBI_ProTooling = ["DevMode"]',
        "",
    ]
    for tn in table_names_order:
        quoted = f"'{tn}'" if any(ord(c) > 127 for c in tn) else tn
        ref_lines.append(f"ref table {quoted}")
    ref_lines.extend(["", "ref cultureInfo zh-CN", ""])
    (SM_DEF_DIR / "model.tmdl").write_text("\n".join(ref_lines), encoding="utf-8")


# 四、Pillow 2x 超采样渲染全宽顶部控制塔 + 左侧竖条语义卡底图（彻底区别于项目一的左栏期刊布局）
NAVY_PRIMARY = "#102A2C"
BRAND_BLUE = "#16697A"
TEAL_POSITIVE = "#1B8A6B"
CORAL_RISK = "#C85A32"
AMBER_GOLD = "#D69A2D"
SLATE_SUBTITLE = "#52696B"


def _load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    font_path = r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc"
    fallback = r"C:\Windows\Fonts\Dengb.ttf" if bold else r"C:\Windows\Fonts\Deng.ttf"
    for fp in (font_path, fallback):
        try:
            return ImageFont.truetype(fp, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_control_tower_card(
    base_rgba: Image.Image,
    x: int,
    y: int,
    w: int,
    h: int,
    scale: int,
    radius: int = 10,
    left_accent_hex: str | None = None,
) -> None:
    """绘制供应链控制塔锐利纯白卡槽（KPI 采用左侧 5px 语义色条，与项目一顶部粗条形成鲜明对比）。"""
    sx, sy, sw, sh = x * scale, y * scale, w * scale, h * scale
    sr = radius * scale

    shadow_layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    s_draw.rounded_rectangle(
        [sx + 1 * scale, sy + 3 * scale, sx + sw + 1 * scale, sy + sh + 3 * scale],
        radius=sr,
        fill=(14, 42, 43, 14),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6 * scale))
    base_rgba.alpha_composite(shadow_layer)

    card_draw = ImageDraw.Draw(base_rgba)
    card_draw.rounded_rectangle(
        [sx, sy, sx + sw, sy + sh],
        radius=sr,
        fill=(255, 255, 255, 255),
        outline=(212, 224, 220, 255),
        width=1 * scale,
    )

    if left_accent_hex:
        rgb = tuple(int(left_accent_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
        card_draw.rounded_rectangle(
            [sx, sy + 12 * scale, sx + 5 * scale, sy + sh - 12 * scale],
            radius=2 * scale,
            fill=(*rgb, 255),
        )


def _render_control_tower_canvas(
    out_path: Path,
    kpi_boxes: list[tuple[int, int, int, int, str]],
    card_boxes: list[tuple[int, int, int, int]],
) -> None:
    """渲染全宽 1920x1080 冰瓷雾灰（#EDF2F0）+ 顶部深云杉通栏导航控制塔背景。"""
    s = 2
    w_px, h_px = 1920 * s, 1080 * s
    top_bar_h = 68 * s
    ribbon_h = 58 * s

    canvas = Image.new("RGBA", (w_px, h_px), (237, 242, 240, 255))
    draw = ImageDraw.Draw(canvas)

    # 1. 顶部 68px 深云杉墨绿通栏（#0E2A2B -> #173E3E 横向微渐变）
    for px in range(w_px):
        ratio = px / w_px
        r = int(14 + (23 - 14) * ratio)
        g = int(42 + (62 - 42) * ratio)
        b = int(43 + (62 - 43) * ratio)
        draw.line([(px, 0), (px, top_bar_h)], fill=(r, g, b, 255))
    draw.line([(0, top_bar_h), (w_px, top_bar_h)], fill=(38, 84, 82, 255), width=2)

    # 左上角控制塔徽标与品牌字
    draw.rounded_rectangle([24 * s, 16 * s, 56 * s, 48 * s], radius=7 * s, fill=(27, 138, 107, 255))
    draw.rectangle([30 * s, 32 * s, 35 * s, 41 * s], fill=(255, 255, 255, 240))
    draw.rectangle([38 * s, 26 * s, 43 * s, 41 * s], fill=(255, 255, 255, 240))
    draw.rectangle([46 * s, 21 * s, 51 * s, 41 * s], fill=(223, 178, 91, 255))

    f_brand = _load_font(True, 14 * s)
    f_sub = _load_font(False, 9 * s)
    f_pill = _load_font(True, 10 * s)
    f_foot = _load_font(False, 8 * s)

    draw.text((66 * s, 15 * s), "OLIST CONTROL TOWER", font=f_brand, fill=(255, 255, 255, 255))
    draw.text((66 * s, 35 * s), "跨境多表电商供应链指挥塔", font=f_sub, fill=(176, 206, 200, 255))

    # 右上角核心数仓状态胶囊标签
    draw.rounded_rectangle(
        [1520 * s, 14 * s, 1896 * s, 52 * s],
        radius=8 * s,
        fill=(19, 54, 55, 255),
        outline=(52, 108, 104, 255),
        width=2,
    )
    draw.text(
        (1536 * s, 24 * s),
        "99,441 单  |  合格GMV 71.9%  |  年化+28.1万",
        font=f_pill,
        fill=(223, 178, 91, 255),
    )

    # 2. 次级全宽浅雾青滤波上下文栏（y=68..126）
    draw.rectangle([0, top_bar_h, w_px, top_bar_h + ribbon_h], fill=(228, 236, 234, 255))
    draw.line([(0, top_bar_h + ribbon_h), (w_px, top_bar_h + ribbon_h)], fill=(202, 216, 212, 255), width=2)

    # 3. 底部细字控制塔口径注脚
    draw.text(
        (24 * s, 1061 * s),
        "MySQL 8.4 防放大数仓  →  Python（葡语 NLP + RFM + 多元 Logistic 模型 ROC-AUC=0.726）  →  Power BI 控制塔 | 2016.09–2018.10",
        font=f_foot,
        fill=(82, 105, 107, 255),
    )

    for x, y, w, h, accent in kpi_boxes:
        _draw_control_tower_card(canvas, x, y, w, h, s, radius=10, left_accent_hex=accent)
    for x, y, w, h in card_boxes:
        _draw_control_tower_card(canvas, x, y, w, h, s, radius=10, left_accent_hex=None)

    final_img = canvas.resize((1920, 1080), Image.Resampling.LANCZOS).convert("RGB")
    final_img.save(out_path, format="PNG", optimize=True)


def render_canvas_backgrounds() -> list[str]:
    """生成 6 套全宽顶部导航供应链控制塔背景画布。"""
    REG_RES_DIR.mkdir(parents=True, exist_ok=True)

    # 第 1 页：全宽 5 KPI + 对称 2x2 控制塔网格（1872px 可用宽）
    kpi_5 = [
        (24, 138, 362, 104, NAVY_PRIMARY),
        (402, 138, 362, 104, BRAND_BLUE),
        (779, 138, 362, 104, TEAL_POSITIVE),
        (1156, 138, 362, 104, CORAL_RISK),
        (1534, 138, 362, 104, TEAL_POSITIVE),
    ]
    grid_std = [
        (24, 256, 1060, 402),
        (1100, 256, 796, 402),
        (24, 672, 1060, 384),
        (1100, 672, 796, 384),
    ]
    _render_control_tower_canvas(REG_RES_DIR / "bg_page1_overview.png", kpi_5, grid_std)

    # 标准 4 KPI（x=24..1896，每张 456x104，间距 16）
    def kpi_4(c1: str, c2: str, c3: str, c4: str) -> list[tuple[int, int, int, int, str]]:
        return [
            (24, 138, 456, 104, c1),
            (496, 138, 456, 104, c2),
            (968, 138, 456, 104, c3),
            (1440, 138, 456, 104, c4),
        ]

    grid_even = [
        (24, 256, 928, 402),
        (968, 256, 928, 402),
        (24, 672, 1140, 384),
        (1180, 672, 716, 384),
    ]
    grid_tall_top = [
        (24, 256, 928, 430),
        (968, 256, 928, 430),
        (24, 700, 1180, 356),
        (1220, 700, 676, 356),
    ]

    _render_control_tower_canvas(
        REG_RES_DIR / "bg_page2_sla.png",
        kpi_4(NAVY_PRIMARY, CORAL_RISK, BRAND_BLUE, AMBER_GOLD),
        grid_even,
    )
    _render_control_tower_canvas(
        REG_RES_DIR / "bg_page3_category.png",
        kpi_4(NAVY_PRIMARY, TEAL_POSITIVE, CORAL_RISK, BRAND_BLUE),
        grid_tall_top,
    )
    _render_control_tower_canvas(
        REG_RES_DIR / "bg_page4_nlp.png",
        kpi_4(CORAL_RISK, CORAL_RISK, BRAND_BLUE, AMBER_GOLD),
        grid_even,
    )
    _render_control_tower_canvas(
        REG_RES_DIR / "bg_page5_retention.png",
        kpi_4(NAVY_PRIMARY, CORAL_RISK, TEAL_POSITIVE, BRAND_BLUE),
        grid_even,
    )
    _render_control_tower_canvas(
        REG_RES_DIR / "bg_page6_seller_impact.png",
        kpi_4(NAVY_PRIMARY, CORAL_RISK, BRAND_BLUE, TEAL_POSITIVE),
        grid_tall_top,
    )
    _render_control_tower_canvas(
        REG_RES_DIR / "bg_page7_corridor_ml.png",
        kpi_4(CORAL_RISK, CORAL_RISK, BRAND_BLUE, TEAL_POSITIVE),
        grid_even,
    )

    return [
        "bg_page1_overview.png",
        "bg_page2_sla.png",
        "bg_page3_category.png",
        "bg_page4_nlp.png",
        "bg_page5_retention.png",
        "bg_page6_seller_impact.png",
        "bg_page7_corridor_ml.png",
    ]


# 五、控制塔高管主题与 report.json 注册
def build_custom_theme_and_report_json(bg_files: list[str]) -> None:
    theme_file = REG_RES_DIR / "OlistExecutiveTheme.json"
    theme_payload = {
        "name": "OlistExecutiveTheme",
        "dataColors": [
            "#16697A",
            "#1B8A6B",
            "#C85A32",
            "#D69A2D",
            "#5B8A8D",
            "#8EA1A0",
            "#102A2C",
            "#E08E6D",
        ],
        "foreground": "#102A2C",
        "foregroundNeutralSecondary": "#52696B",
        "foregroundNeutralTertiary": "#8EA1A0",
        "background": "#FFFFFF",
        "backgroundLight": "#EDF2F0",
        "backgroundNeutral": "#DCE4E2",
        "tableAccent": BRAND_BLUE,
        "good": TEAL_POSITIVE,
        "neutral": AMBER_GOLD,
        "bad": CORAL_RISK,
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "Georgia", "color": NAVY_PRIMARY},
            "title": {"fontSize": 13, "fontFace": "STKaiti", "color": NAVY_PRIMARY},
            "largeTitle": {"fontSize": 17, "fontFace": "STKaiti", "color": NAVY_PRIMARY},
            "header": {"fontSize": 10.5, "fontFace": "STZhongsong", "color": NAVY_PRIMARY},
            "label": {"fontSize": 9.5, "fontFace": "DengXian", "color": SLATE_SUBTITLE},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "*": [{"wordWrap": True}],
                    "background": [{"show": False}],
                    "border": [{"show": False}],
                    "dropShadow": [{"show": False}],
                    "padding": [{"left": 8, "top": 6, "right": 8, "bottom": 4}],
                    "legend": [{"show": True, "position": "Top", "showTitle": False}],
                    "lineStyles": [{"strokeWidth": 3}],
                    "subTitle": [{"show": False}],
                }
            },
            "card": {"*": {"visualHeader": [{"show": False}]}},
            "donutChart": {
                "*": {
                    "legend": [{"show": True, "position": "RightCenter", "showTitle": False, "fontSize": 9.5}],
                    "labels": [
                        {
                            "show": True,
                            "labelStyle": "Percent of total",
                            "fontSize": 9,
                            "color": {"solid": {"color": "#102A2C"}},
                        }
                    ],
                    "slices": [{"innerRadiusRatio": 60}],
                }
            },
            "clusteredColumnChart": {
                "*": {
                    "categoryAxis": [{"innerPadding": 28}],
                    "labels": [{"labelOverflow": False, "enableBackground": False, "fontSize": 8.5}],
                }
            },
            "clusteredBarChart": {
                "*": {
                    "categoryAxis": [{"innerPadding": 28}],
                    "labels": [{"labelOverflow": False, "enableBackground": False, "fontSize": 8.5}],
                }
            },
            "tableEx": {
                "*": {
                    "stylePreset": [{"name": "None"}],
                    "grid": [
                        {
                            "rowPadding": 7,
                            "gridHorizontal": True,
                            "gridHorizontalColor": {"solid": {"color": "#DCE5E2"}},
                            "gridVertical": False,
                            "outlineColor": {"solid": {"color": "#16697A"}},
                            "outlineWeight": 1,
                        }
                    ],
                },
                "None": {
                    "columnHeaders": [
                        {
                            "fontColor": {"solid": {"color": NAVY_PRIMARY}},
                            "backColor": {"solid": {"color": "#E8F0EE"}},
                            "bold": True,
                            "fontSize": 10.5,
                            "fontFamily": "STZhongsong",
                        }
                    ],
                    "values": [
                        {
                            "fontColor": {"solid": {"color": "#102A2C"}},
                            "backColorPrimary": {"solid": {"color": "#FFFFFF"}},
                            "backColorSecondary": {"solid": {"color": "#F5F8F7"}},
                            "fontSize": 9.5,
                        }
                    ],
                    "total": [
                        {
                            "fontColor": {"solid": {"color": NAVY_PRIMARY}},
                            "backColor": {"solid": {"color": "#DCE8E5"}},
                            "bold": True,
                            "fontSize": 9.5,
                        }
                    ],
                },
            },
            "pageNavigator": {
                "*": {
                    "background": [{"show": False}],
                    "visualHeader": [{"show": False}],
                    "title": [{"show": False}],
                    "padding": [{"left": 0, "top": 0, "right": 0, "bottom": 0}],
                    "border": [{"show": False}],
                    "dropShadow": [{"show": False}],
                    "shape": [{"$id": "default", "tileShape": "rectangle", "roundEdge": 6}],
                    "layout": [{"orientation": 0, "cellPadding": 6}],
                    "text": [
                        {
                            "$id": "default",
                            "fontSize": 9.5,
                            "fontColor": {"solid": {"color": "#DCEBE8"}},
                            "leftMargin": 8,
                            "rightMargin": 8,
                            "topMargin": 4,
                            "bottomMargin": 4,
                        },
                        {
                            "$id": "selected",
                            "fontSize": 9.5,
                            "bold": True,
                            "fontColor": {"solid": {"color": "#FFFFFF"}},
                            "leftMargin": 8,
                            "rightMargin": 8,
                            "topMargin": 4,
                            "bottomMargin": 4,
                        },
                    ],
                    "fill": [
                        {"$id": "default", "fillColor": {"solid": {"color": "#153B3C"}}},
                        {"$id": "hover", "fillColor": {"solid": {"color": "#1C4F50"}}},
                        {"$id": "press", "fillColor": {"solid": {"color": "#236264"}}},
                        {"$id": "selected", "fillColor": {"solid": {"color": "#1B8A6B"}}},
                    ],
                    "outline": [
                        {"$id": "default", "lineColor": {"solid": {"color": "#265957"}}},
                        {"$id": "selected", "transparency": 100},
                    ],
                }
            },
            "page": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#EDF2F0"}}, "transparency": 0}],
                    "outspace": [{"color": {"solid": {"color": "#DFE7E4"}}}],
                }
            },
        },
    }
    theme_file.write_text(json.dumps(theme_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    reg_items = [
        {"name": "OlistExecutiveTheme.json", "path": "OlistExecutiveTheme.json", "type": "CustomTheme"}
    ]
    for bg_name in bg_files:
        reg_items.append({"name": bg_name, "path": bg_name, "type": "Image"})

    report_meta = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.5.0/schema.json",
        "themeCollection": {
            "baseTheme": {
                "name": "Fluent2-CY26SU12",
                "reportVersionAtImport": {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"},
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "OlistExecutiveTheme.json",
                "reportVersionAtImport": {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"},
                "type": "RegisteredResources",
            },
        },
        "objects": {
            "section": [
                {"properties": {"verticalAlignment": {"expr": {"Literal": {"Value": "'Top'"}}}}}
            ]
        },
        "resourcePackages": [
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [
                    {"name": "Fluent2-CY26SU12", "path": "BaseThemes/Fluent2-CY26SU12.json", "type": "BaseTheme"}
                ],
            },
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": reg_items,
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
            "useDefaultAggregateDisplayName": True,
        },
    }
    (REPORT_DEF_DIR / "report.json").write_text(
        json.dumps(report_meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# 六、PBIR 控制塔视觉组件构造辅助函数
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.2.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json"


def col_proj(entity: str, prop: str, active: bool = False) -> dict:
    d = {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if active:
        d["active"] = True
    return d


def msr_proj(prop: str, entity: str = "核心指标", active: bool = False) -> dict:
    proj = {
        "field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if active:
        proj["active"] = True
    return proj


def slot_container_style(title: str | None = None, subtitle: str | None = None) -> dict:
    vco = {
        "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
    }
    if title:
        vco["title"] = [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                    "alignment": {"expr": {"Literal": {"Value": "'center'"}}},
                    "fontFamily": {"expr": {"Literal": {"Value": "'STKaiti'"}}},
                    "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{NAVY_PRIMARY}'"}}}}},
                    "fontSize": {"expr": {"Literal": {"Value": "13.5D"}}},
                    "bold": {"expr": {"Literal": {"Value": "false"}}},
                }
            }
        ]
    if subtitle:
        vco["subTitle"] = [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{subtitle}'"}}},
                    "alignment": {"expr": {"Literal": {"Value": "'center'"}}},
                    "fontFamily": {"expr": {"Literal": {"Value": "'STZhongsong'"}}},
                    "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{SLATE_SUBTITLE}'"}}}}},
                    "fontSize": {"expr": {"Literal": {"Value": "9.5D"}}},
                }
            }
        ]
    return vco


def build_ribbon_title(vid: str, heading: str) -> dict:
    """构造次级筛选带左侧加粗左对齐标题（x=24, y=75, w=1160, h=44）。"""
    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid,
        "position": {"x": 24, "y": 75, "z": 0, "height": 44, "width": 1160, "tabOrder": 0},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "horizontalTextAlignment": "left",
                                    "textRuns": [
                                        {
                                            "value": heading,
                                            "textStyle": {
                                                "fontFamily": "STKaiti",
                                                "fontWeight": "bold",
                                                "fontSize": "20pt",
                                                "color": NAVY_PRIMARY,
                                            },
                                        }
                                    ],
                                }
                            ]
                        }
                    }
                ]
            },
            "visualContainerObjects": {
                "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "padding": [
                    {
                        "properties": {
                            "left": {"expr": {"Literal": {"Value": "0D"}}},
                            "top": {"expr": {"Literal": {"Value": "6D"}}},
                            "right": {"expr": {"Literal": {"Value": "0D"}}},
                            "bottom": {"expr": {"Literal": {"Value": "2D"}}},
                        }
                    }
                ],
            },
        },
    }


def build_top_navigator(vid: str) -> dict:
    """构造顶部深云杉通栏内的横向导航胶囊组（x=340, y=14, w=1160, h=40）。"""
    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid,
        "position": {"x": 340, "y": 14, "z": 10, "height": 40, "width": 1160, "tabOrder": 10},
        "visual": {
            "visualType": "pageNavigator",
            "visualContainerObjects": {
                "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "title": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            },
        },
    }


def build_ribbon_slicer(
    vid: str, x: int, z: int, entity: str, col: str, title: str
) -> dict:
    """构造次级筛选带右侧的横向精简下拉切片器（y=74, w=218, h=46）。"""
    vco = {
        "background": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}},
                    "transparency": {"expr": {"Literal": {"Value": "0D"}}},
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#B8CCC7'"}}}}},
                    "radius": {"expr": {"Literal": {"Value": "6D"}}},
                }
            }
        ],
        "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        "title": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                    "fontFamily": {"expr": {"Literal": {"Value": "'STKaiti'"}}},
                    "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{SLATE_SUBTITLE}'"}}}}},
                    "fontSize": {"expr": {"Literal": {"Value": "10D"}}},
                    "bold": {"expr": {"Literal": {"Value": "true"}}},
                }
            }
        ],
        "padding": [
            {
                "properties": {
                    "left": {"expr": {"Literal": {"Value": "8D"}}},
                    "top": {"expr": {"Literal": {"Value": "2D"}}},
                    "right": {"expr": {"Literal": {"Value": "8D"}}},
                    "bottom": {"expr": {"Literal": {"Value": "2D"}}},
                }
            }
        ],
    }
    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid,
        "position": {"x": x, "y": 74, "z": z, "height": 46, "width": 218, "tabOrder": z},
        "visual": {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [col_proj(entity, col, active=True)]}}},
            "objects": {
                "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}],
                "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            },
            "visualContainerObjects": vco,
        },
    }


def build_card(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    measure_name: str,
    title: str,
    accent_color: str = NAVY_PRIMARY,
    value_font_size: int = 20,
) -> dict:
    vco = slot_container_style(title=title)
    vco["title"][0]["properties"]["fontColor"] = {
        "solid": {"color": {"expr": {"Literal": {"Value": f"'{SLATE_SUBTITLE}'"}}}}
    }
    vco["title"][0]["properties"]["fontSize"] = {"expr": {"Literal": {"Value": "10.5D"}}}
    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid,
        "position": {"x": x + 12, "y": y + 6, "z": z, "height": h - 10, "width": w - 18, "tabOrder": z},
        "visual": {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [msr_proj(measure_name)]}}},
            "objects": {
                "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "labels": [
                    {
                        "properties": {
                            "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{accent_color}'"}}}}},
                            "fontFamily": {"expr": {"Literal": {"Value": "'Segoe UI Semibold'"}}},
                            "fontSize": {"expr": {"Literal": {"Value": f"{value_font_size}D"}}},
                            "bold": {"expr": {"Literal": {"Value": "true"}}},
                            "labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}},
                        }
                    }
                ],
            },
            "visualContainerObjects": vco,
        },
    }


def build_chart(
    vid: str,
    visual_type: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    title: str,
    cat: tuple[str, str],
    y_measures: list[str],
    y2_measures: list[str] | None = None,
    series_col: tuple[str, str] | None = None,
    subtitle: str | None = None,
    show_labels: bool = True,
) -> dict:
    query_state = {
        "Category": {"projections": [col_proj(cat[0], cat[1], active=True)]},
        "Y": {"projections": [msr_proj(m) for m in y_measures]},
    }
    if y2_measures:
        query_state["Y2"] = {"projections": [msr_proj(m) for m in y2_measures]}
    if series_col:
        query_state["Series"] = {"projections": [col_proj(series_col[0], series_col[1], active=True)]}

    objects = {}
    if show_labels and visual_type != "donutChart":
        objects["labels"] = [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{NAVY_PRIMARY}'"}}}}},
                    "fontSize": {"expr": {"Literal": {"Value": "8.5D"}}},
                    "labelOverflow": {"expr": {"Literal": {"Value": "false"}}},
                }
            }
        ]

    visual_block = {
        "visualType": visual_type,
        "query": {"queryState": query_state},
        "visualContainerObjects": slot_container_style(title=title, subtitle=subtitle),
    }
    if objects:
        visual_block["objects"] = objects

    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid,
        "position": {"x": x + 6, "y": y + 6, "z": z, "height": h - 12, "width": w - 12, "tabOrder": z},
        "visual": visual_block,
    }


def build_table(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    title: str,
    fields: list[tuple[str, str, str]],
    subtitle: str | None = None,
) -> dict:
    projections = []
    for ftype, ent, prop in fields:
        if ftype == "col":
            projections.append(col_proj(ent, prop, active=True))
        else:
            projections.append(msr_proj(prop, ent, active=True))
    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid,
        "position": {"x": x + 6, "y": y + 6, "z": z, "height": h - 12, "width": w - 12, "tabOrder": z},
        "visual": {
            "visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projections}}},
            "visualContainerObjects": slot_container_style(title=title, subtitle=subtitle),
        },
    }


def page_background_objects(bg_filename: str) -> dict:
    return {
        "background": [
            {
                "properties": {
                    "transparency": {"expr": {"Literal": {"Value": "0D"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#EDF2F0'"}}}}},
                    "image": {
                        "image": {
                            "name": {"expr": {"Literal": {"Value": f"'{bg_filename}'"}}},
                            "url": {
                                "expr": {
                                    "ResourcePackageItem": {
                                        "PackageName": "RegisteredResources",
                                        "PackageType": 1,
                                        "ItemName": bg_filename,
                                    }
                                }
                            },
                            "scaling": {"expr": {"Literal": {"Value": "'Fit'"}}},
                        }
                    },
                }
            }
        ]
    }


# 七、生成 6 页全宽控制塔交互看板（全面联动 18 张数据源工作表）
def build_report_pages() -> None:
    pages_dir = REPORT_DEF_DIR / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True, exist_ok=True)

    pages_spec = [
        {
            "key": "page1_overview",
            "title": "经营总览",
            "bg": "bg_page1_overview.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p1_hdr"),
                    "Olist 全链路经营指挥塔：北极星合格 GMV 与年化增收总览",
                ),
                build_top_navigator(make_short_id("p1_nav")),
                build_ribbon_slicer(make_short_id("p1_s1"), 1446, 1, "bi_dim_date", "year_num", "年份筛选"),
                build_ribbon_slicer(make_short_id("p1_s2"), 1678, 2, "bi_daily_orders_sla", "delivery_route", "履约路线"),
                build_card(make_short_id("p1_c1"), 24, 138, 362, 104, 3, "订单总数", "全量订单总数", NAVY_PRIMARY, value_font_size=19),
                build_card(make_short_id("p1_c2"), 402, 138, 362, 104, 4, "总商品GMV", "累计纯商品 GMV", BRAND_BLUE, value_font_size=19),
                build_card(make_short_id("p1_c3"), 779, 138, 362, 104, 5, "合格GMV", "北极星合格 GMV", TEAL_POSITIVE, value_font_size=19),
                build_card(make_short_id("p1_c4"), 1156, 138, 362, 104, 6, "合格GMV占比", "合格 GMV 达成率", CORAL_RISK, value_font_size=19),
                build_card(make_short_id("p1_c5"), 1534, 138, 362, 104, 7, "基准年化合格GMV增量", "三项抓手年化潜力", TEAL_POSITIVE, value_font_size=19),
                build_chart(
                    make_short_id("p1_ch1"),
                    "lineClusteredColumnComboChart",
                    24,
                    256,
                    1060,
                    402,
                    8,
                    "月度纯商品 GMV、合格 GMV 与合格率趋势",
                    ("bi_dim_date", "year_month_str"),
                    ["总商品GMV", "合格GMV"],
                    y2_measures=["合格GMV占比"],
                    subtitle="2018-03 逾期高峰使合格率下探至 60.0%",
                    show_labels=False,
                ),
                build_chart(
                    make_short_id("p1_ch2"),
                    "clusteredBarChart",
                    1100,
                    256,
                    796,
                    402,
                    9,
                    "三大运营抓手年化合格 GMV 挽回排序",
                    ("bi_impact_sizing", "lever_name"),
                    ["基准年化合格GMV增量"],
                    subtitle="基准情景合计年化挽回 +28.1 万 R$",
                    show_labels=True,
                ),
                build_table(
                    make_short_id("p1_tb1"),
                    24,
                    672,
                    1060,
                    384,
                    11,
                    "重点运营抓手挽回空间敏感性汇总表",
                    [
                        ("col", "bi_impact_sizing", "priority"),
                        ("col", "bi_impact_sizing", "lever_name"),
                        ("col", "bi_impact_sizing", "assumption_base"),
                        ("msr", "核心指标", "保守年化合格GMV增量"),
                        ("msr", "核心指标", "基准年化合格GMV增量"),
                        ("msr", "核心指标", "乐观年化合格GMV增量"),
                    ],
                ),
                build_chart(
                    make_short_id("p1_ch3"),
                    "donutChart",
                    1100,
                    672,
                    796,
                    384,
                    12,
                    "全站支付方式商品 GMV 结构占比",
                    ("bi_daily_orders_sla", "primary_payment_type"),
                    ["总商品GMV"],
                    show_labels=True,
                ),
            ],
        },
        {
            "key": "page2_sla",
            "title": "履约时效",
            "bg": "bg_page2_sla.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p2_hdr"),
                    "物流履约 SLA 悬崖冲击、ETA 承诺缓冲与区域归因",
                ),
                build_top_navigator(make_short_id("p2_nav")),
                build_ribbon_slicer(make_short_id("p2_s1"), 1446, 1, "bi_dim_date", "year_num", "年份筛选"),
                build_ribbon_slicer(make_short_id("p2_s2"), 1678, 2, "bi_daily_orders_sla", "customer_state", "客户州属"),
                build_card(make_short_id("p2_c1"), 24, 138, 456, 104, 3, "签收逾期率", "实际逾期订单占比", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p2_c2"), 496, 138, 456, 104, 4, "ETA承诺均天数", "系统平均承诺配送天", NAVY_PRIMARY, value_font_size=20),
                build_card(make_short_id("p2_c3"), 968, 138, 456, 104, 5, "实际交付均天数", "全链路真实签收耗时", BRAND_BLUE, value_font_size=20),
                build_card(make_short_id("p2_c4"), 1440, 138, 456, 104, 6, "ETA安全缓冲天数", "提前于ETA缓冲均值", AMBER_GOLD, value_font_size=20),
                build_chart(
                    make_short_id("p2_ch1"),
                    "lineClusteredColumnComboChart",
                    24,
                    256,
                    928,
                    402,
                    7,
                    "配送提前/逾期梯度对 1-2 星差评率的悬崖冲击",
                    ("bi_sla_delay_buckets", "delay_bucket"),
                    ["时效区间订单数"],
                    y2_measures=["时效区间差评率"],
                    subtitle="延迟超 8 天后差评率跃升至 80.2%",
                    show_labels=False,
                ),
                build_chart(
                    make_short_id("p2_ch2"),
                    "clusteredBarChart",
                    968,
                    256,
                    928,
                    402,
                    8,
                    "重点州属系统承诺天数 vs 实际交付天数对照（天）",
                    ("bi_eta_buffer_pareto", "customer_state"),
                    ["ETA承诺均天数", "实际交付均天数"],
                    subtitle="全站平均安全缓冲达 +11.88 天，但高拥堵跨州仍易突破上限",
                    show_labels=False,
                ),
                build_table(
                    make_short_id("p2_tb1"),
                    24,
                    672,
                    1140,
                    384,
                    9,
                    "重点州属物流效率、运费与差评率监控台账（签收 >= 500 单）",
                    [
                        ("col", "bi_state_logistics", "customer_state"),
                        ("msr", "核心指标", "州属签收订单数"),
                        ("msr", "核心指标", "州属均交付天数"),
                        ("msr", "核心指标", "州属逾期率"),
                        ("msr", "核心指标", "州属均运费"),
                        ("msr", "核心指标", "州属差评率"),
                    ],
                ),
                build_chart(
                    make_short_id("p2_ch3"),
                    "clusteredBarChart",
                    1180,
                    672,
                    716,
                    384,
                    10,
                    "逾期订单责任拆分（承运商干线 vs 商家交运）",
                    ("bi_late_root_cause", "late_root_cause"),
                    ["逾期归因订单数"],
                    subtitle="承运商干线慢占全部逾期 72.81%",
                    show_labels=True,
                ),
            ],
        },
        {
            "key": "page3_category",
            "title": "类目诊断",
            "bg": "bg_page3_category.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p3_hdr"),
                    "商品类目帕累托结构、履约效率与口碑质量诊断",
                ),
                build_top_navigator(make_short_id("p3_nav")),
                build_ribbon_slicer(make_short_id("p3_s1"), 1446, 1, "bi_dim_date", "year_num", "年份筛选"),
                build_ribbon_slicer(make_short_id("p3_s2"), 1678, 2, "bi_category_daily", "customer_state", "客户州属"),
                build_card(make_short_id("p3_c1"), 24, 138, 456, 104, 3, "类目售出件数", "累计售出商品总件数", NAVY_PRIMARY, value_font_size=20),
                build_card(make_short_id("p3_c2"), 496, 138, 456, 104, 4, "类目合格率", "合格 GMV 达成比例", TEAL_POSITIVE, value_font_size=20),
                build_card(make_short_id("p3_c3"), 968, 138, 456, 104, 5, "超重件差评率", ">15kg 超重件差评率 (%)", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p3_c4"), 1440, 138, 456, 104, 6, "类目平均评分", "加权客户评分", BRAND_BLUE, value_font_size=20),
                build_chart(
                    make_short_id("p3_ch1"),
                    "clusteredBarChart",
                    24,
                    256,
                    928,
                    430,
                    7,
                    "商品类目纯商品 GMV 与合格 GMV 对比（71 类目中前 17 类贡献 80% GMV）",
                    ("bi_category_daily", "category_en"),
                    ["类目商品GMV", "类目合格GMV"],
                    show_labels=False,
                ),
                build_chart(
                    make_short_id("p3_ch2"),
                    "lineClusteredColumnComboChart",
                    968,
                    256,
                    928,
                    430,
                    8,
                    "月度商品售出件数与类目合格率走势",
                    ("bi_dim_date", "year_month_str"),
                    ["类目售出件数"],
                    y2_measures=["类目合格率"],
                    show_labels=False,
                ),
                build_table(
                    make_short_id("p3_tb1"),
                    24,
                    700,
                    1180,
                    356,
                    9,
                    "英文类目销额、逾期率与差评率明细台账",
                    [
                        ("col", "bi_category_daily", "category_en"),
                        ("msr", "核心指标", "类目售出件数"),
                        ("msr", "核心指标", "类目商品GMV"),
                        ("msr", "核心指标", "类目合格GMV"),
                        ("msr", "核心指标", "类目合格率"),
                        ("msr", "核心指标", "类目逾期率"),
                        ("msr", "核心指标", "类目差评率"),
                        ("msr", "核心指标", "类目平均评分"),
                    ],
                ),
                build_chart(
                    make_short_id("p3_ch3"),
                    "clusteredBarChart",
                    1220,
                    700,
                    676,
                    356,
                    10,
                    "各商品类目 1-2 星差评率排序",
                    ("bi_category_daily", "category_en"),
                    ["类目差评率"],
                    show_labels=True,
                ),
            ],
        },
        {
            "key": "page4_nlp",
            "title": "口碑归因",
            "bg": "bg_page4_nlp.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p4_hdr"),
                    "外文差评 NLP 语义归因与多元 Logistic 风险驱动量化",
                ),
                build_top_navigator(make_short_id("p4_nav")),
                build_ribbon_slicer(make_short_id("p4_s1"), 1446, 1, "bi_dim_date", "year_num", "年份筛选"),
                build_ribbon_slicer(make_short_id("p4_s2"), 1678, 2, "bi_daily_orders_sla", "delivery_route", "履约路线"),
                build_card(make_short_id("p4_c1"), 24, 138, 456, 104, 3, "NLP文字差评数", "1-2 星含文字差评量", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p4_c2"), 496, 138, 456, 104, 4, "物流延迟主因占比", "物流延迟与未送达占比", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p4_c3"), 968, 138, 456, 104, 5, "模型ROC_AUC", "Logistic 差评预测模型", BRAND_BLUE, value_font_size=20),
                build_card(make_short_id("p4_c4"), 1440, 138, 456, 104, 6, "全站差评率", "全站 1-2 星差评率", AMBER_GOLD, value_font_size=20),
                build_chart(
                    make_short_id("p4_ch1"),
                    "clusteredBarChart",
                    24,
                    256,
                    928,
                    402,
                    7,
                    "六大差评一级根因投诉数量排序",
                    ("bi_nlp_summary", "complaint_reason"),
                    ["NLP文字差评数"],
                    subtitle="物流延迟/未送达占 57.56% (6,299 条)",
                    show_labels=True,
                ),
                build_chart(
                    make_short_id("p4_ch2"),
                    "clusteredBarChart",
                    968,
                    256,
                    928,
                    402,
                    8,
                    "多元 Logistic 回归差评独立驱动比值比 (Odds Ratio)",
                    ("bi_bad_review_drivers", "feature_cn"),
                    ["差评比值比OR"],
                    subtitle="签收逾期 (OR=4.97) 与多件订单 (OR=3.46) 居首",
                    show_labels=True,
                ),
                build_table(
                    make_short_id("p4_tb1"),
                    24,
                    672,
                    1140,
                    384,
                    9,
                    "NLP 差评归因、关联逾期率与情感得分汇总明细表",
                    [
                        ("col", "bi_nlp_summary", "complaint_reason"),
                        ("msr", "核心指标", "NLP文字差评数"),
                        ("msr", "核心指标", "差评归因占比"),
                        ("msr", "核心指标", "差评关联逾期率"),
                        ("msr", "核心指标", "差评平均客单价"),
                        ("msr", "核心指标", "NLP平均情绪分"),
                    ],
                ),
                build_chart(
                    make_short_id("p4_ch3"),
                    "donutChart",
                    1180,
                    672,
                    716,
                    384,
                    10,
                    "文字差评投诉根因结构分布",
                    ("bi_nlp_summary", "complaint_reason"),
                    ["NLP文字差评数"],
                    show_labels=True,
                ),
            ],
        },
        {
            "key": "page5_retention",
            "title": "用户留存",
            "bg": "bg_page5_retention.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p5_hdr"),
                    "真实自然人 RFM 价值分层、同期群留存与分期客单分析",
                ),
                build_top_navigator(make_short_id("p5_nav")),
                build_ribbon_slicer(make_short_id("p5_s1"), 1678, 1, "bi_cohort_retention", "cohort_month", "同期群月份"),
                build_card(make_short_id("p5_c1"), 24, 138, 456, 104, 2, "自然人总数", "归并后独立自然人", NAVY_PRIMARY, value_font_size=20),
                build_card(make_short_id("p5_c2"), 496, 138, 456, 104, 3, "复购客户占比", "购买 >=2 单客户占比", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p5_c3"), 968, 138, 456, 104, 4, "复购客户GMV占比", "复购客户营收贡献比", TEAL_POSITIVE, value_font_size=20),
                build_card(make_short_id("p5_c4"), 1440, 138, 456, 104, 5, "高分期客单均价", "信用卡 7~10 期客单均价", BRAND_BLUE, value_font_size=20),
                build_chart(
                    make_short_id("p5_ch1"),
                    "clusteredBarChart",
                    24,
                    256,
                    928,
                    402,
                    6,
                    "自然人 RFM 五大价值客群累计贡献 GMV (R$)",
                    ("bi_rfm_segments", "rfm_segment"),
                    ["RFM销售GMV"],
                    subtitle="高客单新客/沉睡与核心复购合计贡献 60.5% 全站 GMV",
                    show_labels=True,
                ),
                build_chart(
                    make_short_id("p5_ch2"),
                    "lineChart",
                    968,
                    256,
                    928,
                    402,
                    7,
                    "同期群 M1 / M2 / M3 月度复购留存走势 (%)",
                    ("bi_cohort_retention", "cohort_month"),
                    ["M1留存率", "M2留存率", "M3留存率"],
                    subtitle="月均自然复购徘徊在 0.2%~0.7% 低位",
                    show_labels=False,
                ),
                build_table(
                    make_short_id("p5_tb1"),
                    24,
                    672,
                    1140,
                    384,
                    8,
                    "新客同期群 M1 至 M6 留存率 (%) 明细",
                    [
                        ("col", "bi_cohort_retention", "cohort_month"),
                        ("msr", "核心指标", "同期群新增人数"),
                        ("msr", "核心指标", "M1留存率"),
                        ("msr", "核心指标", "M2留存率"),
                        ("msr", "核心指标", "M3留存率"),
                        ("msr", "核心指标", "M6留存率"),
                    ],
                ),
                build_chart(
                    make_short_id("p5_ch3"),
                    "clusteredBarChart",
                    1180,
                    672,
                    716,
                    384,
                    9,
                    "客户购买频次分层的人均累计 LTV (R$)",
                    ("bi_customer_frequency", "freq_bucket"),
                    ["分层LTV"],
                    subtitle="2 单及 3 单+客户人均消费达单次买家 1.8~3.1 倍",
                    show_labels=True,
                ),
            ],
        },
        {
            "key": "page6_seller_impact",
            "title": "卖家与测算",
            "bg": "bg_page6_seller_impact.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p6_hdr"),
                    "供给侧卖家风险分层治理与年化合格 GMV 增长测算",
                ),
                build_top_navigator(make_short_id("p6_nav")),
                build_ribbon_slicer(make_short_id("p6_s1"), 1446, 1, "bi_seller_scorecard", "risk_level", "风险等级"),
                build_ribbon_slicer(make_short_id("p6_s2"), 1678, 2, "bi_seller_scorecard", "seller_tier", "卖家梯队"),
                build_card(make_short_id("p6_c1"), 24, 138, 456, 104, 3, "卖家总数", "全平台活跃与长尾商家", NAVY_PRIMARY, value_font_size=20),
                build_card(make_short_id("p6_c2"), 496, 138, 456, 104, 4, "高风险卖家数", "差评>=25%或逾期>=20%", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p6_c3"), 968, 138, 456, 104, 5, "卖家GMV基尼系数", "全平台卖家销售额集中度", BRAND_BLUE, value_font_size=20),
                build_card(make_short_id("p6_c4"), 1440, 138, 456, 104, 6, "基准年化合格GMV增量", "三项治理措施年化收益", TEAL_POSITIVE, value_font_size=20),
                build_chart(
                    make_short_id("p6_ch1"),
                    "clusteredColumnChart",
                    24,
                    256,
                    928,
                    430,
                    7,
                    "卖家规模梯队纯商品 GMV 与合格 GMV 对比",
                    ("bi_seller_scorecard", "seller_tier"),
                    ["卖家总GMV", "卖家合格GMV"],
                    subtitle="Top 50 头部与腰部商家贡献全站 32.9% GMV (Gini=0.7915)",
                    show_labels=True,
                ),
                build_chart(
                    make_short_id("p6_ch2"),
                    "clusteredBarChart",
                    968,
                    256,
                    928,
                    430,
                    8,
                    "三项治理举措年化收益敏感性测算（保守 / 基准 / 乐观）",
                    ("bi_impact_sizing", "lever_name"),
                    ["保守年化合格GMV增量", "基准年化合格GMV增量", "乐观年化合格GMV增量"],
                    show_labels=True,
                ),
                build_table(
                    make_short_id("p6_tb1"),
                    24,
                    700,
                    1180,
                    356,
                    9,
                    "卖家多维经营、逾期率与差评风险评分卡明细",
                    [
                        ("col", "bi_seller_scorecard", "seller_id"),
                        ("col", "bi_seller_scorecard", "seller_state"),
                        ("col", "bi_seller_scorecard", "risk_level"),
                        ("msr", "核心指标", "卖家总GMV"),
                        ("msr", "核心指标", "卖家合格率"),
                        ("msr", "核心指标", "卖家签收逾期率"),
                        ("msr", "核心指标", "卖家差评率"),
                    ],
                ),
                build_chart(
                    make_short_id("p6_ch3"),
                    "donutChart",
                    1220,
                    700,
                    676,
                    356,
                    10,
                    "不同风险等级卖家 GMV 占比分布",
                    ("bi_seller_scorecard", "risk_level"),
                    ["卖家总GMV"],
                    show_labels=True,
                ),
            ],
        },
        {
            "key": "page7_corridor_ml",
            "title": "走廊与预测",
            "bg": "bg_page7_corridor_ml.png",
            "visuals": [
                build_ribbon_title(
                    make_short_id("p7_hdr"),
                    "27 州物流走廊、拆单风控与分位数动态 ETA 预测",
                ),
                build_top_navigator(make_short_id("p7_nav")),
                build_ribbon_slicer(make_short_id("p7_s1"), 1446, 1, "bi_logistics_corridors", "seller_state", "发货州筛选"),
                build_ribbon_slicer(make_short_id("p7_s2"), 1678, 2, "bi_logistics_corridors", "customer_state", "收货州筛选"),
                build_card(make_short_id("p7_c1"), 24, 138, 456, 104, 3, "SP至RJ干线逾期率", "361 km 高拥堵核心干线", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p7_c2"), 496, 138, 456, 104, 4, "跨卖家拆单差评率", "仅 1.41% 逾期却达 47.26% 差评", CORAL_RISK, value_font_size=20),
                build_card(make_short_id("p7_c3"), 968, 138, 456, 104, 5, "动态P85预测MAE", "比官方 ETA 误差下降 15.4%", BRAND_BLUE, value_font_size=20),
                build_card(make_short_id("p7_c4"), 1440, 138, 456, 104, 6, "清退后最优平台净利", "剔除 275 家负贡献卖家后净利", TEAL_POSITIVE, value_font_size=20),
                build_chart(
                    make_short_id("p7_ch1"),
                    "clusteredBarChart",
                    24,
                    256,
                    928,
                    402,
                    7,
                    "跨州物流走廊签收逾期率排行 (%)",
                    ("bi_logistics_corridors", "corridor"),
                    ["走廊签收逾期率"],
                    subtitle="SP->RJ 仅 361km 逾期达 15.5%，高于长途 SP->RS (7.6%)",
                    show_labels=True,
                ),
                build_chart(
                    make_short_id("p7_ch2"),
                    "clusteredColumnChart",
                    968,
                    256,
                    928,
                    402,
                    8,
                    "订单拆包结构：签收逾期率 vs 差评率 (%)",
                    ("bi_order_structure_risk", "order_structure"),
                    ["拆包结构逾期率", "拆包结构差评率"],
                    subtitle="跨卖家拆单因未整单签收即弹窗邀评触发 47.3% 高差评",
                    show_labels=True,
                ),
                build_table(
                    make_short_id("p7_tb1"),
                    24,
                    672,
                    1140,
                    384,
                    9,
                    "时间外推测试集（n=32,145）动态 ETA 模型对比明细",
                    [
                        ("col", "bi_eta_ml_benchmark", "model_name"),
                        ("col", "bi_eta_ml_benchmark", "mae_days"),
                        ("col", "bi_eta_ml_benchmark", "rmse_days"),
                        ("col", "bi_eta_ml_benchmark", "avg_promised_days"),
                        ("col", "bi_eta_ml_benchmark", "late_rate_pct"),
                    ],
                ),
                build_chart(
                    make_short_id("p7_ch3"),
                    "lineChart",
                    1180,
                    672,
                    716,
                    384,
                    10,
                    "剔除尾部亏损卖家数量 (K) 与平台净贡献曲线",
                    ("bi_seller_pnl_curve", "removed_sellers_k"),
                    ["平台净贡献(R$)"],
                    subtitle="清退尾部 50 家即可拿回 85.6% 平台亏损，最优至 K*=275",
                    show_labels=False,
                ),
            ],
        },
    ]

    page_ids = []
    for p in pages_spec:
        pid = make_short_id(p["key"])
        page_ids.append(pid)
        p_dir = pages_dir / pid
        v_dir = p_dir / "visuals"
        v_dir.mkdir(parents=True, exist_ok=True)

        page_json = {
            "$schema": SCHEMA_PAGE,
            "name": pid,
            "displayName": p["title"],
            "displayOption": "FitToPage",
            "height": 1080,
            "width": 1920,
            "objects": page_background_objects(p["bg"]),
        }
        (p_dir / "page.json").write_text(json.dumps(page_json, ensure_ascii=False, indent=2), encoding="utf-8")

        for vis in p["visuals"]:
            vid_dir = v_dir / vis["name"]
            vid_dir.mkdir(parents=True, exist_ok=True)
            (vid_dir / "visual.json").write_text(json.dumps(vis, ensure_ascii=False, indent=2), encoding="utf-8")

    pages_meta = {
        "$schema": SCHEMA_PAGES,
        "pageOrder": page_ids,
        "activePageName": page_ids[0],
    }
    (pages_dir / "pages.json").write_text(json.dumps(pages_meta, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(
            f"未找到 BI 数据包：{EXCEL_PATH}，请先运行 python/02_generate_bi_exports_and_charts.py"
        )
    build_pbip_scaffold()
    build_tmdl_files()
    bg_files = render_canvas_backgrounds()
    build_custom_theme_and_report_json(bg_files)
    build_report_pages()
    print(f"[完成] 已创建控制塔 PBIP 工程：{POWERBI_DIR / (REPORT_NAME + '.pbip')}")
    print(f"[完成] 已写入 {len(EXCEL_TABLES) + 1} 张 TMDL 数据表、2 条星型关系与 {len(DAX_MEASURES)} 个中文 DAX 度量值")
    print(f"[完成] 已渲染 {len(bg_files)} 张全宽顶部导航控制塔底图并注册主题：OlistExecutiveTheme.json")


if __name__ == "__main__":
    main()
