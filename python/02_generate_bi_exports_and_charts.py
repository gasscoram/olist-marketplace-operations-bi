# -*- coding: utf-8 -*-
"""
项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/02_generate_bi_exports_and_charts.py
脚本用途：
  1. 以防连表放大口径重建订单主宽表（与 MySQL sql/03 与 sql/07 视图口径一致）；
  2. 导出 11 张 BI 标准汇总表至 data/processed/olist_bi_reporting_pack.xlsx 与核心 CSV；
  3. 绘制 6 张暖雪白编辑级可视化分析图表（fig03 至 fig08）至 assets/。
"""

from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd

from chart_style import (
    AMBER,
    GRAY_LIGHT,
    GRAY_MID,
    GRID_COLOR,
    HERO_BLUE,
    HERO_BLUE_SOFT,
    HERO_GREEN,
    HERO_GREEN_SOFT,
    HERO_RED,
    HERO_RED_SOFT,
    INK,
    PAPER_BG,
    TEXT_SUB,
    add_clean_footer,
    add_clean_header,
    apply_editorial_rcparams,
    clean_axis,
    draw_hero_dot,
    draw_rounded_hbar,
    draw_rounded_vbar,
    style_panel_title,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ASSETS_DIR = PROJECT_ROOT / "assets"

WEEKDAY_CN_MAP = {
    0: "星期一",
    1: "星期二",
    2: "星期三",
    3: "星期四",
    4: "星期五",
    5: "星期六",
    6: "星期日",
}

CATEGORY_CN_SHORT = {
    "health_beauty": "健康美容",
    "watches_gifts": "钟表礼品",
    "bed_bath_table": "家居床浴",
    "sports_leisure": "运动休闲",
    "computers_accessories": "电脑配件",
    "furniture_decor": "家具装饰",
    "housewares": "居家百货",
    "cool_stuff": "潮流酷玩",
    "auto": "汽车用品",
    "garden_tools": "园艺工具",
    "toys": "玩具",
    "baby": "母婴用品",
    "perfumery": "香水香氛",
    "telephony": "通讯数码",
    "office_furniture": "办公家具",
    "stationery": "文具办公",
    "pet_shop": "宠物用品",
    "electronics": "消费电子",
    "home_appliances": "家用电器",
    "fashion_bags_accessories": "箱包配饰",
    "luggage_accessories": "旅行箱包",
    "consoles_games": "游戏主机",
    "musical_instruments": "乐器",
    "small_appliances": "小家电",
    "unknown": "未分类",
}


def load_raw_tables() -> Dict[str, pd.DataFrame]:
    """读取全部 8 张原始 CSV 及第 1 步输出的 NLP 评价增强结果表。"""
    tables = {
        "customers": pd.read_csv(RAW_DIR / "olist_customers_dataset.csv"),
        "sellers": pd.read_csv(RAW_DIR / "olist_sellers_dataset.csv"),
        "products": pd.read_csv(RAW_DIR / "olist_products_dataset.csv"),
        "translation": pd.read_csv(
            RAW_DIR / "product_category_name_translation.csv", encoding="utf-8-sig"
        ),
        "orders": pd.read_csv(
            RAW_DIR / "olist_orders_dataset.csv",
            parse_dates=[
                "order_purchase_timestamp",
                "order_approved_at",
                "order_delivered_carrier_date",
                "order_delivered_customer_date",
                "order_estimated_delivery_date",
            ],
        ),
        "order_items": pd.read_csv(
            RAW_DIR / "olist_order_items_dataset.csv",
            parse_dates=["shipping_limit_date"],
        ),
        "order_payments": pd.read_csv(RAW_DIR / "olist_order_payments_dataset.csv"),
        "order_reviews": pd.read_csv(
            RAW_DIR / "olist_order_reviews_dataset.csv",
            parse_dates=["review_creation_date", "review_answer_timestamp"],
        ),
        "nlp_enriched": pd.read_csv(PROCESSED_DIR / "olist_review_nlp_enriched.csv"),
    }
    return tables


def build_cleaned_master_tables(
    tables: Dict[str, pd.DataFrame]
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    严格对齐 MySQL sql/03_data_quality_audit.sql 构建 4 张标准核心表：
      - products_cleaned
      - order_reviews_latest
      - orders_master (99,441 行，零放大)
      - order_items_enriched (按明细行关联订单与类目标签)
    """
    # 1. 商品清洗视图（对齐 vw_products_cleaned）
    products = tables["products"].merge(
        tables["translation"], on="product_category_name", how="left"
    )
    products["category_pt"] = products["product_category_name"].fillna("unknown")
    cat_en = products["product_category_name_english"].fillna("unknown")
    cat_en = np.where(products["product_category_name"] == "pc_gamer", "pc_gamer", cat_en)
    cat_en = np.where(
        products["product_category_name"]
        == "portateis_cozinha_e_preparadores_de_alimentos",
        "portable_kitchen_food_preparers",
        cat_en,
    )
    products["category_en"] = cat_en
    products_cleaned = products[
        [
            "product_id",
            "category_pt",
            "category_en",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ]
    ].copy()

    # 2. 订单商品明细汇总（对齐 vw_order_items_agg）
    oi = tables["order_items"].copy()
    items_agg = (
        oi.groupby("order_id", as_index=False)
        .agg(
            item_count=("order_item_id", "count"),
            seller_count=("seller_id", "nunique"),
            primary_seller_id=("seller_id", "min"),
            primary_product_id=("product_id", "min"),
            item_gmv=("price", "sum"),
            freight_total=("freight_value", "sum"),
            max_shipping_limit_date=("shipping_limit_date", "max"),
        )
    )
    items_agg["item_gmv"] = items_agg["item_gmv"].round(2)
    items_agg["freight_total"] = items_agg["freight_total"].round(2)
    items_agg["order_gross_amount"] = (
        items_agg["item_gmv"] + items_agg["freight_total"]
    ).round(2)

    # 3. 订单支付流水汇总（对齐 vw_order_payments_agg）
    op = tables["order_payments"].copy()
    op["seq1_type"] = np.where(op["payment_sequential"] == 1, op["payment_type"], None)
    pay_agg = (
        op.groupby("order_id", as_index=False)
        .agg(
            payment_rows=("payment_sequential", "count"),
            payment_total=("payment_value", "sum"),
            max_installments=("payment_installments", "max"),
            seq1_type=("seq1_type", "first"),
            min_type=("payment_type", "min"),
        )
    )
    pay_agg["primary_payment_type"] = pay_agg["seq1_type"].fillna(pay_agg["min_type"])
    pay_agg["payment_total"] = pay_agg["payment_total"].round(2)
    pay_agg = pay_agg.drop(columns=["seq1_type", "min_type"])

    # 4. 订单最新评价视图（对齐 vw_order_reviews_latest）
    rev = tables["order_reviews"].copy()
    rev["has_text_comment"] = np.where(
        rev["review_comment_title"].fillna("").str.strip().ne("")
        | rev["review_comment_message"].fillna("").str.strip().ne(""),
        1,
        0,
    )
    rev_sorted = rev.sort_values(
        ["order_id", "review_answer_timestamp", "review_id"],
        ascending=[True, True, True],
    )
    reviews_latest = rev_sorted.drop_duplicates(subset=["order_id"], keep="last").copy()

    # 5. 订单主宽表（对齐 vw_orders_master）
    orders = tables["orders"].copy()
    customers = tables["customers"][
        ["customer_id", "customer_unique_id", "customer_city", "customer_state"]
    ]
    sellers_state = tables["sellers"][["seller_id", "seller_state"]].rename(
        columns={"seller_id": "primary_seller_id"}
    )

    m = (
        orders.merge(customers, on="customer_id", how="inner")
        .merge(items_agg, on="order_id", how="left")
        .merge(pay_agg, on="order_id", how="left")
        .merge(
            reviews_latest[
                [
                    "order_id",
                    "review_id",
                    "review_score",
                    "has_text_comment",
                    "review_creation_date",
                    "review_answer_timestamp",
                ]
            ],
            on="order_id",
            how="left",
        )
        .merge(sellers_state, on="primary_seller_id", how="left")
    )

    m["order_date"] = m["order_purchase_timestamp"].dt.normalize()
    m["order_year_month"] = m["order_purchase_timestamp"].dt.strftime("%Y-%m")
    m["item_count"] = m["item_count"].fillna(0).astype(int)
    m["seller_count"] = m["seller_count"].fillna(0).astype(int)
    m["item_gmv"] = m["item_gmv"].fillna(0.0).round(2)
    m["freight_total"] = m["freight_total"].fillna(0.0).round(2)
    m["order_gross_amount"] = m["order_gross_amount"].fillna(0.0).round(2)
    m["payment_total"] = m["payment_total"].fillna(0.0).round(2)
    m["max_installments"] = m["max_installments"].fillna(0).astype(int)
    m["has_text_comment"] = m["has_text_comment"].fillna(0).astype(int)
    m["primary_payment_type"] = m["primary_payment_type"].fillna("unknown")
    m["customer_state"] = m["customer_state"].fillna("unknown")

    m["delivery_route"] = np.where(
        m["customer_state"].eq("unknown") | m["seller_state"].isna(),
        "未知路线",
        np.where(m["customer_state"] == m["seller_state"], "同州履约", "跨州履约"),
    )

    delivered_mask = (m["order_status"] == "delivered") & (
        m["order_delivered_customer_date"].notna()
    )
    m["is_delivered"] = delivered_mask.astype(int)
    m["is_late_delivery"] = (
        delivered_mask
        & (m["order_delivered_customer_date"] > m["order_estimated_delivery_date"])
    ).astype(int)

    m["delay_days"] = np.where(
        delivered_mask,
        (
            m["order_delivered_customer_date"].dt.normalize()
            - m["order_estimated_delivery_date"].dt.normalize()
        ).dt.days,
        np.nan,
    )
    valid_delivery_mask = delivered_mask & (
        m["order_delivered_customer_date"] >= m["order_purchase_timestamp"]
    )
    m["actual_delivery_days"] = np.where(
        valid_delivery_mask,
        (
            m["order_delivered_customer_date"].dt.normalize()
            - m["order_purchase_timestamp"].dt.normalize()
        ).dt.days,
        np.nan,
    )

    qual_mask = (
        delivered_mask
        & (m["order_delivered_customer_date"] <= m["order_estimated_delivery_date"])
        & (m["review_score"].fillna(0) >= 4)
    )
    m["is_qualified_order"] = qual_mask.astype(int)
    m["qualified_gmv"] = np.where(qual_mask, m["item_gmv"], 0.0).round(2)

    assert len(m) == len(orders), f"Orders master fanout detected: {len(m)} vs {len(orders)}"
    return products_cleaned, reviews_latest, m, oi


def build_bi_tables(
    products_cleaned: pd.DataFrame,
    orders_master: pd.DataFrame,
    order_items: pd.DataFrame,
    sellers: pd.DataFrame,
    nlp_enriched: pd.DataFrame,
) -> Dict[str, pd.DataFrame]:
    """生成 11 张 BI 标准汇总表（与 MySQL sql/04~07 逻辑一致）。"""
    m = orders_master.copy()

    # 表 1：bi_dim_date
    min_d = m["order_date"].min()
    max_d = m["order_date"].max()
    date_idx = pd.date_range(min_d, max_d, freq="D")
    bi_dim_date = pd.DataFrame(
        {
            "date_key": date_idx.strftime("%Y-%m-%d"),
            "year_num": date_idx.year,
            "quarter_num": date_idx.quarter,
            "month_num": date_idx.month,
            "year_month_str": date_idx.strftime("%Y-%m"),
            "weekday_cn": date_idx.day_of_week.map(WEEKDAY_CN_MAP),
        }
    )

    # 表 2：bi_daily_orders_sla
    m["order_date_str"] = m["order_date"].dt.strftime("%Y-%m-%d")
    m["reviewed_flag"] = m["review_score"].notna().astype(int)
    m["bad_review_flag"] = (m["review_score"].fillna(99) <= 2).astype(int)
    m["five_star_flag"] = (m["review_score"].fillna(0) == 5).astype(int)
    m["score_fill0"] = m["review_score"].fillna(0)
    m["actual_days_fill0"] = m["actual_delivery_days"].fillna(0)
    m["actual_days_cnt"] = m["actual_delivery_days"].notna().astype(int)
    m["late_delay_fill0"] = np.where(
        m["is_late_delivery"] == 1, m["delay_days"].fillna(0), 0
    )
    m["late_delay_cnt"] = (
        (m["is_late_delivery"] == 1) & m["delay_days"].notna()
    ).astype(int)

    bi_daily_orders_sla = (
        m.groupby(
            [
                "order_date_str",
                "order_year_month",
                "customer_state",
                "delivery_route",
                "primary_payment_type",
            ],
            as_index=False,
        )
        .agg(
            orders=("order_id", "count"),
            delivered_orders=("is_delivered", "sum"),
            late_orders=("is_late_delivery", "sum"),
            qualified_orders=("is_qualified_order", "sum"),
            item_gmv=("item_gmv", "sum"),
            freight_total=("freight_total", "sum"),
            qualified_gmv=("qualified_gmv", "sum"),
            payment_total=("payment_total", "sum"),
            reviewed_orders=("reviewed_flag", "sum"),
            bad_review_orders=("bad_review_flag", "sum"),
            five_star_orders=("five_star_flag", "sum"),
            score_sum=("score_fill0", "sum"),
            delivery_days_sum=("actual_days_fill0", "sum"),
            delivery_days_cnt=("actual_days_cnt", "sum"),
            late_delay_days_sum=("late_delay_fill0", "sum"),
            late_delay_days_cnt=("late_delay_cnt", "sum"),
        )
        .rename(columns={"order_date_str": "order_date"})
    )
    for col in ["item_gmv", "freight_total", "qualified_gmv", "payment_total"]:
        bi_daily_orders_sla[col] = bi_daily_orders_sla[col].round(2)

    # 表 3：bi_category_daily
    oi_m = order_items.merge(
        m[
            [
                "order_id",
                "order_date_str",
                "order_year_month",
                "customer_state",
                "is_delivered",
                "is_late_delivery",
                "is_qualified_order",
                "review_score",
                "reviewed_flag",
                "bad_review_flag",
                "score_fill0",
            ]
        ],
        on="order_id",
        how="inner",
    ).merge(
        products_cleaned[["product_id", "category_en"]],
        on="product_id",
        how="inner",
    )
    oi_m["item_qual_gmv"] = np.where(
        oi_m["is_qualified_order"] == 1, oi_m["price"], 0.0
    )
    bi_category_daily = (
        oi_m.groupby(
            ["order_date_str", "order_year_month", "category_en", "customer_state"],
            as_index=False,
        )
        .agg(
            item_cnt=("order_item_id", "count"),
            item_gmv=("price", "sum"),
            qualified_gmv=("item_qual_gmv", "sum"),
            freight_total=("freight_value", "sum"),
            delivered_items=("is_delivered", "sum"),
            late_items=("is_late_delivery", "sum"),
            reviewed_items=("reviewed_flag", "sum"),
            bad_review_items=("bad_review_flag", "sum"),
            score_sum=("score_fill0", "sum"),
        )
        .rename(columns={"order_date_str": "order_date"})
    )
    for col in ["item_gmv", "qualified_gmv", "freight_total"]:
        bi_category_daily[col] = bi_category_daily[col].round(2)

    # 表 4：bi_seller_scorecard（对齐 vw_bi_seller_scorecard）
    seller_order = (
        order_items.groupby(["seller_id", "order_id"], as_index=False)
        .agg(
            items_in_order=("order_item_id", "count"),
            seller_order_gmv=("price", "sum"),
            max_ship_limit=("shipping_limit_date", "max"),
        )
        .merge(
            m[
                [
                    "order_id",
                    "is_delivered",
                    "is_late_delivery",
                    "is_qualified_order",
                    "order_delivered_carrier_date",
                    "reviewed_flag",
                    "bad_review_flag",
                    "score_fill0",
                ]
            ],
            on="order_id",
            how="inner",
        )
        .merge(sellers[["seller_id", "seller_state"]], on="seller_id", how="left")
    )
    seller_order["seller_state"] = seller_order["seller_state"].fillna("unknown")
    seller_order["qual_order_gmv"] = np.where(
        seller_order["is_qualified_order"] == 1, seller_order["seller_order_gmv"], 0.0
    )
    seller_order["carrier_handed"] = (
        seller_order["order_delivered_carrier_date"].notna().astype(int)
    )
    seller_order["ship_overdue"] = (
        seller_order["order_delivered_carrier_date"].notna()
        & (
            seller_order["order_delivered_carrier_date"]
            > seller_order["max_ship_limit"]
        )
    ).astype(int)

    sc = seller_order.groupby(["seller_id", "seller_state"], as_index=False).agg(
        order_cnt=("order_id", "count"),
        item_cnt=("items_in_order", "sum"),
        seller_gmv=("seller_order_gmv", "sum"),
        qualified_gmv=("qual_order_gmv", "sum"),
        delivered_orders=("is_delivered", "sum"),
        late_orders=("is_late_delivery", "sum"),
        carrier_handed_orders=("carrier_handed", "sum"),
        seller_ship_overdue_orders=("ship_overdue", "sum"),
        reviewed_orders=("reviewed_flag", "sum"),
        bad_review_orders=("bad_review_flag", "sum"),
        score_sum=("score_fill0", "sum"),
    )
    sc["seller_gmv"] = sc["seller_gmv"].round(2)
    sc["qualified_gmv"] = sc["qualified_gmv"].round(2)
    sc["avg_review_score"] = np.where(
        sc["reviewed_orders"] > 0, sc["score_sum"] / sc["reviewed_orders"], np.nan
    ).round(2)
    sc["late_rate_pct"] = np.where(
        sc["delivered_orders"] > 0,
        sc["late_orders"] * 100.0 / sc["delivered_orders"],
        np.nan,
    ).round(2)
    sc["bad_review_1_2_pct"] = np.where(
        sc["reviewed_orders"] > 0,
        sc["bad_review_orders"] * 100.0 / sc["reviewed_orders"],
        np.nan,
    ).round(2)

    sc = sc.sort_values("seller_gmv", ascending=False).reset_index(drop=True)
    sc["gmv_rank"] = np.arange(1, len(sc) + 1)
    sc["seller_tier"] = np.where(
        sc["gmv_rank"] <= 10,
        "1_头部Top10 (CR10)",
        np.where(
            sc["gmv_rank"] <= 50,
            "2_腰部Top11-50",
            np.where(sc["gmv_rank"] <= 200, "3_中坚Top51-200", "4_长尾卖家 (>200)"),
        ),
    )
    sc["risk_level"] = np.where(
        sc["order_cnt"] < 30,
        "低单量观察",
        np.where(
            (sc["bad_review_1_2_pct"].fillna(0) >= 25)
            | (sc["late_rate_pct"].fillna(0) >= 20),
            "高风险",
            np.where(
                (sc["bad_review_1_2_pct"].fillna(0) >= 15)
                | (sc["late_rate_pct"].fillna(0) >= 12),
                "关注",
                "健康",
            ),
        ),
    )
    bi_seller_scorecard = sc[
        [
            "seller_id",
            "seller_state",
            "order_cnt",
            "item_cnt",
            "seller_gmv",
            "qualified_gmv",
            "delivered_orders",
            "late_orders",
            "carrier_handed_orders",
            "seller_ship_overdue_orders",
            "reviewed_orders",
            "bad_review_orders",
            "score_sum",
            "avg_review_score",
            "late_rate_pct",
            "bad_review_1_2_pct",
            "seller_tier",
            "risk_level",
        ]
    ].copy()

    # 表 5：bi_sla_delay_buckets
    deliv_rev = m[(m["is_delivered"] == 1) & m["review_score"].notna()].copy()
    d = deliv_rev["delay_days"]
    bucket_conds = [
        d < -7,
        d.between(-7, -1),
        d == 0,
        d.between(1, 3),
        d.between(4, 7),
        d.between(8, 14),
    ]
    bucket_labels = [
        "提前超过7天",
        "提前1至7天",
        "当天准时",
        "延迟1至3天",
        "延迟4至7天",
        "延迟8至14天",
    ]
    bucket_orders = [1, 2, 3, 4, 5, 6]
    deliv_rev["delay_bucket"] = np.select(bucket_conds, bucket_labels, default="延迟15天以上")
    deliv_rev["bucket_order"] = np.select(bucket_conds, bucket_orders, default=7)
    deliv_rev["is_bad"] = (deliv_rev["review_score"] <= 2).astype(int)
    deliv_rev["is_five"] = (deliv_rev["review_score"] == 5).astype(int)
    bi_sla_delay_buckets = (
        deliv_rev.groupby(["bucket_order", "delay_bucket"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            avg_review_score=("review_score", "mean"),
            bad_cnt=("is_bad", "sum"),
            five_cnt=("is_five", "sum"),
        )
        .sort_values("bucket_order")
    )
    total_dr = bi_sla_delay_buckets["orders"].sum()
    bi_sla_delay_buckets["order_share_pct"] = (
        bi_sla_delay_buckets["orders"] * 100.0 / total_dr
    ).round(2)
    bi_sla_delay_buckets["avg_review_score"] = bi_sla_delay_buckets[
        "avg_review_score"
    ].round(2)
    bi_sla_delay_buckets["bad_review_1_2_pct"] = (
        bi_sla_delay_buckets["bad_cnt"] * 100.0 / bi_sla_delay_buckets["orders"]
    ).round(2)
    bi_sla_delay_buckets["five_star_rate_pct"] = (
        bi_sla_delay_buckets["five_cnt"] * 100.0 / bi_sla_delay_buckets["orders"]
    ).round(2)
    bi_sla_delay_buckets = bi_sla_delay_buckets[
        [
            "bucket_order",
            "delay_bucket",
            "orders",
            "order_share_pct",
            "avg_review_score",
            "bad_review_1_2_pct",
            "five_star_rate_pct",
        ]
    ].reset_index(drop=True)

    # 表 6：bi_late_root_cause
    late_df = m[
        (m["is_delivered"] == 1)
        & (m["is_late_delivery"] == 1)
        & m["order_delivered_carrier_date"].notna()
        & m["max_shipping_limit_date"].notna()
    ].copy()
    late_df["late_root_cause"] = np.where(
        late_df["order_delivered_carrier_date"] <= late_df["max_shipping_limit_date"],
        "仅承运商干线延迟（商家按时交运）",
        "商家超时交运导致逾期",
    )
    bi_late_root_cause = (
        late_df.groupby("late_root_cause", as_index=False)
        .agg(
            late_orders=("order_id", "count"),
            avg_delay_days=("delay_days", "mean"),
            avg_review_score=("review_score", "mean"),
        )
        .sort_values("late_orders", ascending=False)
        .reset_index(drop=True)
    )
    bi_late_root_cause["share_pct"] = (
        bi_late_root_cause["late_orders"] * 100.0 / bi_late_root_cause["late_orders"].sum()
    ).round(2)
    bi_late_root_cause["avg_delay_days"] = bi_late_root_cause["avg_delay_days"].round(2)
    bi_late_root_cause["avg_review_score"] = bi_late_root_cause["avg_review_score"].round(2)
    bi_late_root_cause = bi_late_root_cause[
        [
            "late_root_cause",
            "late_orders",
            "share_pct",
            "avg_delay_days",
            "avg_review_score",
        ]
    ]

    # 表 7：bi_state_logistics
    deliv_m = m[m["is_delivered"] == 1].copy()
    deliv_m["is_cross_state"] = np.where(
        deliv_m["seller_state"].notna()
        & (deliv_m["customer_state"] != deliv_m["seller_state"]),
        1,
        0,
    )
    st = deliv_m.groupby("customer_state", as_index=False).agg(
        delivered_orders=("order_id", "count"),
        cross_cnt=("is_cross_state", "sum"),
        avg_delivery_days=("actual_delivery_days", "mean"),
        late_cnt=("is_late_delivery", "sum"),
        avg_freight_brl=("freight_total", "mean"),
        reviewed_cnt=("reviewed_flag", "sum"),
        bad_cnt=("bad_review_flag", "sum"),
        score_sum=("score_fill0", "sum"),
        total_gmv=("item_gmv", "sum"),
        qualified_gmv=("qualified_gmv", "sum"),
    )
    st = st[st["delivered_orders"] >= 500].copy()
    st["cross_state_rate_pct"] = (st["cross_cnt"] * 100.0 / st["delivered_orders"]).round(2)
    st["avg_delivery_days"] = st["avg_delivery_days"].round(2)
    st["late_rate_pct"] = (st["late_cnt"] * 100.0 / st["delivered_orders"]).round(2)
    st["avg_freight_brl"] = st["avg_freight_brl"].round(2)
    st["avg_review_score"] = (st["score_sum"] / st["reviewed_cnt"]).round(2)
    st["bad_review_1_2_pct"] = (st["bad_cnt"] * 100.0 / st["reviewed_cnt"]).round(2)
    st["total_gmv"] = st["total_gmv"].round(2)
    st["qualified_gmv"] = st["qualified_gmv"].round(2)
    bi_state_logistics = (
        st[
            [
                "customer_state",
                "delivered_orders",
                "cross_state_rate_pct",
                "avg_delivery_days",
                "late_rate_pct",
                "avg_freight_brl",
                "avg_review_score",
                "bad_review_1_2_pct",
                "total_gmv",
                "qualified_gmv",
            ]
        ]
        .sort_values("late_rate_pct", ascending=False)
        .reset_index(drop=True)
    )

    # 表 8：bi_cohort_retention（2017-01 至 2018-02 首单月 M1-M6）
    coh_m = m[m["order_year_month"].between("2017-01", "2018-08")].copy()
    first_ym = (
        coh_m.groupby("customer_unique_id", as_index=False)["order_year_month"]
        .min()
        .rename(columns={"order_year_month": "cohort_month"})
    )
    act = coh_m[["customer_unique_id", "order_year_month"]].merge(
        first_ym, on="customer_unique_id", how="inner"
    )
    act = act[act["cohort_month"].between("2017-01", "2018-02")].copy()
    act_ym = pd.to_datetime(act["order_year_month"] + "-01")
    coh_ym = pd.to_datetime(act["cohort_month"] + "-01")
    act["month_offset"] = (act_ym.dt.year - coh_ym.dt.year) * 12 + (
        act_ym.dt.month - coh_ym.dt.month
    )
    act = act[act["month_offset"].between(0, 6)].drop_duplicates(
        subset=["cohort_month", "customer_unique_id", "month_offset"]
    )
    piv = (
        act.groupby(["cohort_month", "month_offset"])["customer_unique_id"]
        .nunique()
        .unstack(fill_value=0)
        .reset_index()
    )
    for k in range(7):
        if k not in piv.columns:
            piv[k] = 0
    piv = piv.sort_values("cohort_month").reset_index(drop=True)
    bi_cohort_retention = pd.DataFrame(
        {
            "cohort_month": piv["cohort_month"],
            "cohort_users": piv[0].astype(int),
        }
    )
    for k in range(1, 7):
        bi_cohort_retention[f"m{k}_pct"] = (
            piv[k] * 100.0 / piv[0].replace(0, np.nan)
        ).round(2)

    # 表 9：bi_customer_frequency
    u_ord = (
        m.groupby("customer_unique_id", as_index=False)
        .agg(order_cnt=("order_id", "count"), user_gmv=("item_gmv", "sum"))
    )
    u_ord["freq_bucket"] = np.where(
        u_ord["order_cnt"] == 1,
        "1_单次购买客户",
        np.where(u_ord["order_cnt"] == 2, "2_复购2单客户", "3_复购3单及以上客户"),
    )
    cf = (
        u_ord.groupby("freq_bucket", as_index=False)
        .agg(
            user_cnt=("customer_unique_id", "count"),
            total_orders=("order_cnt", "sum"),
            total_gmv=("user_gmv", "sum"),
            avg_ltv_brl=("user_gmv", "mean"),
        )
        .sort_values("freq_bucket")
        .reset_index(drop=True)
    )
    cf["user_share_pct"] = (cf["user_cnt"] * 100.0 / cf["user_cnt"].sum()).round(2)
    cf["gmv_share_pct"] = (cf["total_gmv"] * 100.0 / cf["total_gmv"].sum()).round(2)
    cf["total_gmv"] = cf["total_gmv"].round(2)
    cf["avg_ltv_brl"] = cf["avg_ltv_brl"].round(2)
    bi_customer_frequency = cf[
        [
            "freq_bucket",
            "user_cnt",
            "user_share_pct",
            "total_orders",
            "total_gmv",
            "gmv_share_pct",
            "avg_ltv_brl",
        ]
    ]

    # 表 10：bi_nlp_summary（1-2 星带文字差评结构汇总）
    nlp_m = nlp_enriched.merge(
        m[["order_id", "is_late_delivery", "item_gmv"]],
        on="order_id",
        how="inner",
    )
    nlp_bad = nlp_m[
        (nlp_m["review_score"] <= 2) & (nlp_m["tag_source"] != "no_text")
    ].copy()
    bi_nlp_summary = (
        nlp_bad.groupby("complaint_reason", as_index=False)
        .agg(
            review_cnt=("order_id", "count"),
            late_delivery_rate_pct=("is_late_delivery", lambda x: round(x.mean() * 100, 2)),
            avg_order_gmv=("item_gmv", "mean"),
            avg_sentiment_score=("sentiment_score", "mean"),
        )
        .sort_values("review_cnt", ascending=False)
        .reset_index(drop=True)
    )
    bi_nlp_summary["share_pct"] = (
        bi_nlp_summary["review_cnt"] * 100.0 / bi_nlp_summary["review_cnt"].sum()
    ).round(2)
    bi_nlp_summary["avg_order_gmv"] = bi_nlp_summary["avg_order_gmv"].round(2)
    bi_nlp_summary["avg_sentiment_score"] = bi_nlp_summary["avg_sentiment_score"].round(3)
    bi_nlp_summary = bi_nlp_summary[
        [
            "complaint_reason",
            "review_cnt",
            "share_pct",
            "late_delivery_rate_pct",
            "avg_order_gmv",
            "avg_sentiment_score",
        ]
    ]

    # 表 11：bi_impact_sizing（基于近 12 个月 2017-09 至 2018-08 实际经营基线）
    t12 = m[m["order_year_month"].between("2017-09", "2018-08")].copy()
    t12_deliv = t12[t12["is_delivered"] == 1]
    on_time_rate = (
        t12_deliv.loc[t12_deliv["is_late_delivery"] == 0, "qualified_gmv"].sum()
        / t12_deliv.loc[t12_deliv["is_late_delivery"] == 0, "item_gmv"].sum()
    )
    late_rate = (
        t12_deliv.loc[t12_deliv["is_late_delivery"] == 1, "qualified_gmv"].sum()
        / t12_deliv.loc[t12_deliv["is_late_delivery"] == 1, "item_gmv"].sum()
    )
    unit_recovery_gain = max(on_time_rate - late_rate, 0.0)

    # 杠杆 1：商家按时交运治理（近 12 个月因商家超时交运导致的逾期订单 GMV）
    l1_late_gmv = t12_deliv.loc[
        (t12_deliv["is_late_delivery"] == 1)
        & t12_deliv["order_delivered_carrier_date"].notna()
        & t12_deliv["max_shipping_limit_date"].notna()
        & (t12_deliv["order_delivered_carrier_date"] > t12_deliv["max_shipping_limit_date"]),
        "item_gmv",
    ].sum()

    # 杠杆 2：高逾期州（逾期率 >= 10% 州属）承运商按时交运却干线延误订单 GMV
    high_late_states = set(
        bi_state_logistics.loc[
            bi_state_logistics["late_rate_pct"] >= 10.0, "customer_state"
        ]
    )
    l2_late_gmv = t12_deliv.loc[
        (t12_deliv["is_late_delivery"] == 1)
        & (t12_deliv["customer_state"].isin(high_late_states))
        & t12_deliv["order_delivered_carrier_date"].notna()
        & t12_deliv["max_shipping_limit_date"].notna()
        & (t12_deliv["order_delivered_carrier_date"] <= t12_deliv["max_shipping_limit_date"]),
        "item_gmv",
    ].sum()

    # 杠杆 3：高风险尾部卖家流量重分配（迁出高风险卖家商品 GMV 至健康卖家）
    high_risk_sellers = set(
        bi_seller_scorecard.loc[
            bi_seller_scorecard["risk_level"] == "高风险", "seller_id"
        ]
    )
    healthy_qual_rate = (
        bi_seller_scorecard.loc[
            bi_seller_scorecard["risk_level"] == "健康", "qualified_gmv"
        ].sum()
        / bi_seller_scorecard.loc[
            bi_seller_scorecard["risk_level"] == "健康", "seller_gmv"
        ].sum()
    )
    hr_df = bi_seller_scorecard[bi_seller_scorecard["seller_id"].isin(high_risk_sellers)]
    hr_qual_rate = hr_df["qualified_gmv"].sum() / hr_df["seller_gmv"].sum()
    l3_gain_rate = max(healthy_qual_rate - hr_qual_rate, 0.0)
    t12_hr_gmv = oi_m.loc[
        oi_m["order_year_month"].between("2017-09", "2018-08")
        & oi_m["seller_id"].isin(high_risk_sellers),
        "price",
    ].sum()

    bi_impact_sizing = pd.DataFrame(
        [
            {
                "priority": "P1",
                "lever_name": "卖家按时交运SLA预警与考核",
                "baseline_metric": f"近12月商家超时交运逾期GMV {l1_late_gmv:,.0f} R$ (准时与逾期合格率差{unit_recovery_gain*100:.1f}pp)",
                "assumption_base": "挽回 45% 超时交运合格GMV损失（保守25% / 乐观65%）",
                "conservative_uplift_brl": round(l1_late_gmv * unit_recovery_gain * 0.25, 2),
                "base_uplift_brl": round(l1_late_gmv * unit_recovery_gain * 0.45, 2),
                "optimistic_uplift_brl": round(l1_late_gmv * unit_recovery_gain * 0.65, 2),
            },
            {
                "priority": "P2",
                "lever_name": "高逾期州干线分流与承诺期校准",
                "baseline_metric": f"近12月高逾期州干线延迟GMV {l2_late_gmv:,.0f} R$ (准时与逾期合格率差{unit_recovery_gain*100:.1f}pp)",
                "assumption_base": "挽回 35% 干线延迟合格GMV损失（保守20% / 乐观50%）",
                "conservative_uplift_brl": round(l2_late_gmv * unit_recovery_gain * 0.20, 2),
                "base_uplift_brl": round(l2_late_gmv * unit_recovery_gain * 0.35, 2),
                "optimistic_uplift_brl": round(l2_late_gmv * unit_recovery_gain * 0.50, 2),
            },
            {
                "priority": "P3",
                "lever_name": "高风险尾部卖家清退与流量重配",
                "baseline_metric": f"近12月高风险商家GMV {t12_hr_gmv:,.0f} R$ (合格率{hr_qual_rate*100:.1f}% vs 健康{healthy_qual_rate*100:.1f}%)",
                "assumption_base": "迁移 50% 高风险流量至健康商家（保守30% / 乐观70%）",
                "conservative_uplift_brl": round(t12_hr_gmv * l3_gain_rate * 0.30, 2),
                "base_uplift_brl": round(t12_hr_gmv * l3_gain_rate * 0.50, 2),
                "optimistic_uplift_brl": round(t12_hr_gmv * l3_gain_rate * 0.70, 2),
            },
        ]
    )

    return {
        "bi_dim_date": bi_dim_date,
        "bi_daily_orders_sla": bi_daily_orders_sla,
        "bi_category_daily": bi_category_daily,
        "bi_seller_scorecard": bi_seller_scorecard,
        "bi_sla_delay_buckets": bi_sla_delay_buckets,
        "bi_late_root_cause": bi_late_root_cause,
        "bi_state_logistics": bi_state_logistics,
        "bi_cohort_retention": bi_cohort_retention,
        "bi_customer_frequency": bi_customer_frequency,
        "bi_nlp_summary": bi_nlp_summary,
        "bi_impact_sizing": bi_impact_sizing,
    }


def export_excel_and_csvs(bi_tables: Dict[str, pd.DataFrame]) -> Path:
    """将 11 张 BI 标准表导出为美化后的多 Sheet Excel 工作簿与关键 CSV。"""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    xlsx_path = PROCESSED_DIR / "olist_bi_reporting_pack.xlsx"

    wb = openpyxl.Workbook()
    # 移除默认空白 Sheet
    wb.remove(wb.active)

    header_fill = PatternFill(start_color="14213D", end_color="14213D", fill_type="solid")
    header_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10, color="1E293B")
    zebra_fill = PatternFill(start_color="FAF9F6", end_color="FAF9F6", fill_type="solid")

    for sheet_name, df in bi_tables.items():
        ws = wb.create_sheet(title=sheet_name)
        ws.append(list(df.columns))
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for row_idx, row in enumerate(df.itertuples(index=False, name=None), start=2):
            cleaned_row = [
                None if (isinstance(v, float) and np.isnan(v)) else v for v in row
            ]
            ws.append(cleaned_row)
            if row_idx % 2 == 1:
                for c_idx in range(1, len(df.columns) + 1):
                    ws.cell(row=row_idx, column=c_idx).fill = zebra_fill
            for c_idx in range(1, len(df.columns) + 1):
                ws.cell(row=row_idx, column=c_idx).font = body_font

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}"

        # 自适应列宽（抽样前 300 行计算）
        sample_df = df.head(300)
        for c_idx, col_name in enumerate(df.columns, start=1):
            vals = sample_df[col_name].astype(str).tolist()
            max_len = max([len(str(col_name))] + [len(v) for v in vals])
            ws.column_dimensions[get_column_letter(c_idx)].width = min(max(max_len + 4, 12), 42)

    wb.save(xlsx_path)

    # 额外导出核心评估表 CSV
    for csv_name in [
        "bi_impact_sizing",
        "bi_seller_scorecard",
        "bi_state_logistics",
        "bi_cohort_retention",
    ]:
        bi_tables[csv_name].to_csv(
            PROCESSED_DIR / f"{csv_name}.csv", index=False, encoding="utf-8-sig"
        )

    return xlsx_path


def plot_fig03_qualified_gmv_trend(orders_master: pd.DataFrame) -> Path:
    """图 3：全周期（2017-01 至 2018-08）月度总 GMV、合格 GMV 及合格率/逾期率趋势图。"""
    df = orders_master[orders_master["order_year_month"].between("2017-01", "2018-08")].copy()
    monthly = (
        df.groupby("order_year_month", as_index=False)
        .agg(
            orders=("order_id", "count"),
            delivered_orders=("is_delivered", "sum"),
            late_orders=("is_late_delivery", "sum"),
            total_gmv=("item_gmv", "sum"),
            qualified_gmv=("qualified_gmv", "sum"),
        )
        .sort_values("order_year_month")
        .reset_index(drop=True)
    )
    monthly["qualified_rate_pct"] = (
        monthly["qualified_gmv"] * 100.0 / monthly["total_gmv"]
    ).round(2)
    monthly["late_rate_pct"] = (
        monthly["late_orders"] * 100.0 / monthly["delivered_orders"]
    ).round(2)
    monthly["unqualified_gmv"] = monthly["total_gmv"] - monthly["qualified_gmv"]

    dates = pd.to_datetime(monthly["order_year_month"] + "-01")
    x = np.arange(len(monthly))

    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(14.5, 8.8),
        gridspec_kw={"height_ratios": [1.35, 1.0], "hspace": 0.36},
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.075, right=0.955, top=0.77, bottom=0.105)

    # 上图：圆角堆叠感（先画总 GMV 浅灰背景柱，再叠合格 GMV 主色柱）
    ax1.set_xlim(-0.7, len(x) - 0.3)
    ymax_gmv = (monthly["total_gmv"].max() / 1e4) * 1.28
    ax1.set_ylim(0, ymax_gmv)
    clean_axis(ax1, hide_left=False, hide_bottom=False, grid_axis="y")
    style_panel_title(ax1, "月度总 GMV 与北极星合格 GMV 对比（万雷亚尔 R$）", pad=10)

    for i, row in monthly.iterrows():
        tot_w = row["total_gmv"] / 1e4
        qual_w = row["qualified_gmv"] / 1e4
        draw_rounded_vbar(ax1, i, 0, 0.56, tot_w, GRAY_LIGHT, radius_in=0.04, zorder=2)
        draw_rounded_vbar(ax1, i, 0, 0.56, qual_w, HERO_BLUE, radius_in=0.04, zorder=3)
        if row["order_year_month"] in {"2017-11", "2018-03", "2018-08"}:
            ax1.text(
                i,
                tot_w + 2.2,
                f"{tot_w:.1f}万",
                ha="center",
                va="bottom",
                fontsize=9.2,
                fontweight="bold",
                color=INK,
            )
            ax1.text(
                i,
                qual_w / 2.0,
                f"合格\n{qual_w:.1f}万",
                ha="center",
                va="center",
                fontsize=8.2,
                fontweight="bold",
                color="#FFFFFF",
                zorder=5,
            )

    # 重点标注黑五（2017-11）
    bf_idx = int(monthly.index[monthly["order_year_month"] == "2017-11"][0])
    ax1.annotate(
        "黑五销量峰值与履约承压",
        xy=(bf_idx, monthly.loc[bf_idx, "total_gmv"] / 1e4),
        xytext=(bf_idx - 4.2, ymax_gmv * 0.87),
        fontsize=9.0,
        fontweight="bold",
        color=HERO_RED,
        arrowprops=dict(arrowstyle="->", color=HERO_RED, lw=1.2),
        bbox=dict(boxstyle="round,pad=0.25", fc=HERO_RED_SOFT, ec=HERO_RED, lw=0.8),
    )

    ax1.set_xticks(x)
    ax1.set_xticklabels(
        [d.strftime("%y-%m") for d in dates], fontsize=9.2, color=TEXT_SUB
    )
    ax1.set_ylabel("万雷亚尔 (10k R$)", fontsize=10, color=TEXT_SUB)

    # 图例放在 ax1 右上角
    from matplotlib.patches import Patch

    ax1.legend(
        handles=[
            Patch(facecolor=HERO_BLUE, label="北极星合格 GMV（准时且 >=4星）"),
            Patch(facecolor=GRAY_LIGHT, label="未达标损失 GMV（逾期或差评/未评）"),
        ],
        loc="upper left",
        frameon=False,
        fontsize=9.5,
        ncol=2,
    )

    # 下图：合格 GMV 占比与签收逾期率走势
    ax2.set_xlim(-0.7, len(x) - 0.3)
    ax2.set_ylim(0, 88)
    clean_axis(ax2, hide_left=False, hide_bottom=False, grid_axis="y")
    style_panel_title(ax2, "月度合格 GMV 占比与订单签收逾期率双曲线（%）", pad=10)

    ax2.plot(
        x,
        monthly["qualified_rate_pct"],
        color=HERO_GREEN,
        linewidth=2.4,
        zorder=4,
        label="合格 GMV 占比（%）",
    )
    ax2.plot(
        x,
        monthly["late_rate_pct"],
        color=HERO_RED,
        linewidth=2.4,
        zorder=4,
        label="签收逾期率（%）",
    )
    for i, row in monthly.iterrows():
        draw_hero_dot(ax2, i, row["qualified_rate_pct"], HERO_GREEN, size=55)
        draw_hero_dot(ax2, i, row["late_rate_pct"], HERO_RED, size=55)

    # 仅在极值处标注数值，保证版面整洁
    for idx in [
        int(monthly["qualified_rate_pct"].idxmin()),
        int(monthly["qualified_rate_pct"].idxmax()),
    ]:
        val = monthly.loc[idx, "qualified_rate_pct"]
        ax2.text(
            idx,
            val + 4.0,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color=HERO_GREEN,
        )
    for idx in [
        int(monthly["late_rate_pct"].idxmax()),
        int(monthly["late_rate_pct"].idxmin()),
    ]:
        val = monthly.loc[idx, "late_rate_pct"]
        ax2.text(
            idx,
            val + 4.0,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color=HERO_RED,
        )

    ax2.set_xticks(x)
    ax2.set_xticklabels(
        [d.strftime("%y-%m") for d in dates], fontsize=9.2, color=TEXT_SUB
    )
    ax2.set_ylabel("比率 (%)", fontsize=10, color=TEXT_SUB)
    ax2.legend(loc="center left", bbox_to_anchor=(0.0, 0.56), frameon=False, fontsize=9.5, ncol=2)

    tot_gmv_20m = monthly["total_gmv"].sum() / 1e4
    qual_gmv_20m = monthly["qualified_gmv"].sum() / 1e4
    avg_q_rate = qual_gmv_20m * 100.0 / tot_gmv_20m
    add_clean_header(
        fig,
        "全周期销售增长与履约口碑效率走势（2017-01 至 2018-08）",
        f"近20个月累计商品GMV {tot_gmv_20m:,.1f} 万雷亚尔，合格GMV {qual_gmv_20m:,.1f} 万雷亚尔（均值 {avg_q_rate:.1f}%）；2018-03 逾期率飙升至 21.4% 拖累合格率跌至 60.0%",
        accent_color=HERO_BLUE,
    )
    add_clean_footer(fig, "数据口径：orders_master（全量 99,441 单中截取完整运营月 2017-01 至 2018-08）；合格 GMV = 准时签收且评分 >= 4 星")

    out_path = ASSETS_DIR / "fig03_qualified_gmv_trend.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def plot_fig04_delivery_attribution_states(
    bi_late_root_cause: pd.DataFrame,
    bi_state_logistics: pd.DataFrame,
    orders_master: pd.DataFrame,
) -> Path:
    """图 4：逾期责任归因（商家 vs 承运商）与重点州属物流履约差异图。"""
    deliv = orders_master[orders_master["is_delivered"] == 1]
    route_df = (
        deliv[deliv["delivery_route"].isin(["同州履约", "跨州履约"])]
        .groupby("delivery_route", as_index=False)
        .agg(
            orders=("order_id", "count"),
            late_rate_pct=("is_late_delivery", lambda s: round(s.mean() * 100, 2)),
            avg_freight=("freight_total", "mean"),
        )
    )

    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(15.2, 7.8),
        gridspec_kw={"width_ratios": [1.0, 1.25], "wspace": 0.34},
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.135, right=0.955, top=0.76, bottom=0.11)

    # 左图：上下两个逻辑块（责任归因 + 同跨州对比）
    ax1.set_xlim(0, 108)
    ax1.set_ylim(-0.7, 4.35)
    clean_axis(ax1, hide_left=True, hide_bottom=True)
    ax1.set_xticks([])
    ax1.set_yticks([])
    style_panel_title(ax1, "逾期根因归属与同州 / 跨州履约对比", pad=12)

    # 上半部分（y = 2.8, 3.6）：逾期责任归因
    ax1.text(0, 4.12, "一、逾期订单责任拆分（已签收逾期单）", fontsize=10, fontweight="bold", color=INK)
    rc = bi_late_root_cause.sort_values("share_pct", ascending=True).reset_index(drop=True)
    for idx, row in rc.iterrows():
        y_pos = 2.55 + idx * 0.85
        col = HERO_BLUE if "承运商" in row["late_root_cause"] else AMBER
        label = "仅承运商干线慢\n(商家按时交运)" if "承运商" in row["late_root_cause"] else "商家超时交运\n(超过承诺发货期)"
        draw_rounded_hbar(ax1, 0, y_pos, row["share_pct"], 0.44, col, radius_in=0.05)
        ax1.text(-2.0, y_pos, label, ha="right", va="center", fontsize=9.0, color=INK)
        ax1.text(
            row["share_pct"] + 2.0,
            y_pos,
            f"{row['share_pct']:.1f}% ({int(row['late_orders']):,}单)",
            ha="left",
            va="center",
            fontsize=9.2,
            fontweight="bold",
            color=col,
        )

    # 分隔线
    ax1.axhline(1.85, color=GRAY_LIGHT, linewidth=1.2, linestyle="--")

    # 下半部分（y = 0.25, 1.1）：同州 vs 跨州逾期率
    ax1.text(0, 1.58, "二、跨州 vs 同州履约逾期率对比（%）", fontsize=10, fontweight="bold", color=INK)
    route_df = route_df.sort_values("late_rate_pct", ascending=True).reset_index(drop=True)
    for idx, row in route_df.iterrows():
        y_pos = 0.15 + idx * 0.78
        col = HERO_GREEN if row["delivery_route"] == "同州履约" else HERO_RED
        bar_w = row["late_rate_pct"] * 6.5  # 缩放便于左图同轴对比
        draw_rounded_hbar(ax1, 0, y_pos, bar_w, 0.42, col, radius_in=0.05)
        ax1.text(-2.0, y_pos, row["delivery_route"], ha="right", va="center", fontsize=9.2, color=INK)
        ax1.text(
            bar_w + 2.0,
            y_pos,
            f"逾期率 {row['late_rate_pct']:.2f}% | 均运费 {row['avg_freight']:.1f} R$",
            ha="left",
            va="center",
            fontsize=9.0,
            fontweight="bold",
            color=col,
        )

    # 右图：重点州属（签收 >= 500 单）逾期率 Top 14 州 vs SP 基准线
    st_top = (
        bi_state_logistics.sort_values("late_rate_pct", ascending=True)
        .tail(15)
        .reset_index(drop=True)
    )
    ax2.set_xlim(0, st_top["late_rate_pct"].max() * 1.42)
    ax2.set_ylim(-0.6, len(st_top) - 0.3)
    clean_axis(ax2, hide_left=True, hide_bottom=True)
    ax2.set_xticks([])
    ax2.set_yticks([])
    style_panel_title(ax2, "重点州属订单逾期率与 1-2 星差评率对照（签收 >= 500 单）", pad=12)

    for i, row in st_top.iterrows():
        rate = row["late_rate_pct"]
        bad = row["bad_review_1_2_pct"]
        if rate >= 15:
            col = HERO_RED
        elif rate >= 10:
            col = AMBER
        elif row["customer_state"] == "SP":
            col = HERO_GREEN
        else:
            col = HERO_BLUE
        draw_rounded_hbar(ax2, 0, i, rate, 0.56, col, radius_in=0.04)
        ax2.text(
            -0.4,
            i,
            f"{row['customer_state']} ({int(row['delivered_orders']):,})",
            ha="right",
            va="center",
            fontsize=8.8,
            fontweight="bold" if row["customer_state"] in {"AL", "MA", "RJ", "SP"} else "normal",
            color=INK,
        )
        ax2.text(
            rate + 0.4,
            i,
            f"逾期 {rate:.1f}% | 差评 {bad:.1f}%",
            ha="left",
            va="center",
            fontsize=8.4,
            fontweight="bold" if rate >= 15 else "normal",
            color=col,
        )

    top_late_state = st_top.iloc[-1]
    sp_row = bi_state_logistics[bi_state_logistics["customer_state"] == "SP"].iloc[0]
    add_clean_header(
        fig,
        "物流逾期责任归属与区域履约分化诊断",
        f"近七成逾期发生在承运商干线环节，且跨州逾期率明显高于同州；边远及高拥堵州（{top_late_state['customer_state']} {top_late_state['late_rate_pct']:.1f}%）与核心州 SP（{sp_row['late_rate_pct']:.1f}%）差距悬殊",
        accent_color=HERO_RED,
    )
    add_clean_footer(fig, "数据口径：orders_master 已签收订单；责任归因按 order_delivered_carrier_date 与 max_shipping_limit_date 比较")

    out_path = ASSETS_DIR / "fig04_delivery_attribution_states.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def plot_fig05_category_quality_matrix(bi_category_daily: pd.DataFrame) -> Path:
    """图 5：重点商品类目 逾期率 × 差评率 四象限口碑诊断矩阵（Top 24 GMV 类目）。"""
    cat = (
        bi_category_daily.groupby("category_en", as_index=False)
        .agg(
            item_gmv=("item_gmv", "sum"),
            qualified_gmv=("qualified_gmv", "sum"),
            delivered_items=("delivered_items", "sum"),
            late_items=("late_items", "sum"),
            reviewed_items=("reviewed_items", "sum"),
            bad_review_items=("bad_review_items", "sum"),
        )
    )
    cat = cat[cat["category_en"] != "unknown"].copy()
    cat = cat.sort_values("item_gmv", ascending=False).head(24).reset_index(drop=True)
    cat["late_rate_pct"] = (cat["late_items"] * 100.0 / cat["delivered_items"]).round(2)
    cat["bad_rate_pct"] = (cat["bad_review_items"] * 100.0 / cat["reviewed_items"]).round(2)
    cat["cn_name"] = cat["category_en"].map(CATEGORY_CN_SHORT).fillna(cat["category_en"])

    med_late = cat["late_rate_pct"].median()
    med_bad = cat["bad_rate_pct"].median()

    fig, ax = plt.subplots(figsize=(13.8, 8.2))
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.085, right=0.955, top=0.79, bottom=0.115)

    xmin = max(0, cat["late_rate_pct"].min() - 1.5)
    xmax = cat["late_rate_pct"].max() + 1.8
    ymin = max(6, cat["bad_rate_pct"].min() - 1.5)
    ymax = cat["bad_rate_pct"].max() + 2.2
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    clean_axis(ax, hide_left=False, hide_bottom=False, grid_axis="both")

    # 象限底色提示（极淡色调，保证正文清晰）
    ax.axvspan(med_late, xmax, ymin=(med_bad - ymin) / (ymax - ymin), ymax=1.0, color=HERO_RED_SOFT, alpha=0.55, zorder=0)
    ax.axvline(med_late, color=GRAY_MID, linestyle="--", linewidth=1.2, zorder=1)
    ax.axhline(med_bad, color=GRAY_MID, linestyle="--", linewidth=1.2, zorder=1)

    ax.text(xmax - 0.25, ymax - 0.45, "高风险改善区\n(高逾期 + 高差评)", ha="right", va="top", fontsize=9.2, fontweight="bold", color=HERO_RED)
    ax.text(xmin + 0.25, ymin + 0.45, "标杆稳健区\n(低逾期 + 低差评)", ha="left", va="bottom", fontsize=9.2, fontweight="bold", color=HERO_GREEN)

    # 气泡大小按 GMV 开方映射
    sizes = (cat["item_gmv"] / cat["item_gmv"].max()) * 780 + 120
    colors = []
    for _, r in cat.iterrows():
        if r["late_rate_pct"] >= med_late and r["bad_rate_pct"] >= med_bad:
            colors.append(HERO_RED)
        elif r["late_rate_pct"] >= med_late or r["bad_rate_pct"] >= med_bad:
            colors.append(AMBER)
        else:
            colors.append(HERO_GREEN)

    ax.scatter(
        cat["late_rate_pct"],
        cat["bad_rate_pct"],
        s=sizes,
        c=colors,
        alpha=0.78,
        edgecolors="#FFFFFF",
        linewidths=1.4,
        zorder=4,
    )

    # 精简标注最关键的 10 个核心/异常类目，避免文字遮挡
    highlight_cats = set(cat.head(6)["category_en"]).union(
        set(cat.nlargest(4, "bad_rate_pct")["category_en"])
    ).union(set(cat.nlargest(3, "late_rate_pct")["category_en"]))

    label_offsets = {
        "office_furniture": (-0.15, 0.75),
        "furniture_decor": (-0.30, 0.72),
        "bed_bath_table": (0.28, 0.65),
        "computers_accessories": (-0.25, -0.78),
        "watches_gifts": (0.32, 0.35),
        "health_beauty": (-0.25, -0.75),
        "sports_leisure": (-0.28, -0.62),
        "home_appliances": (0.25, 0.55),
        "telephony": (0.25, -0.65),
        "electronics": (0.20, 0.55),
    }

    for _, r in cat.iterrows():
        if r["category_en"] in highlight_cats:
            dx, dy = label_offsets.get(r["category_en"], (0.18, 0.45))
            ax.text(
                r["late_rate_pct"] + dx,
                r["bad_rate_pct"] + dy,
                f"{r['cn_name']} ({r['item_gmv']/1e4:.1f}万)",
                ha="center" if dx == 0 else ("left" if dx > 0 else "right"),
                va="center",
                fontsize=8.6,
                fontweight="bold",
                color=INK,
                zorder=6,
            )

    ax.set_xlabel("商品签收逾期率（%）", fontsize=10.5, color=TEXT_SUB)
    ax.set_ylabel("1 至 2 星低分差评率（%）", fontsize=10.5, color=TEXT_SUB)

    add_clean_header(
        fig,
        "头部 24 大商品类目履约与口碑风险矩阵",
        f"气泡面积代表类目纯商品 GMV，虚线为中位数基准（逾期率 {med_late:.1f}% / 差评率 {med_bad:.1f}%）；大件家具类与办公家具处于右上高风险象限",
        accent_color=AMBER,
    )
    add_clean_footer(fig, "数据口径：bi_category_daily 按订单商品明细行汇总；过滤 unknown 类目并取销售额前 24 类目")

    out_path = ASSETS_DIR / "fig05_category_quality_matrix.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def plot_fig06_cohort_retention_heatmap(
    bi_cohort_retention: pd.DataFrame,
    bi_customer_frequency: pd.DataFrame,
) -> Path:
    """图 6：月度新客同期群 M1-M6 复购留存矩阵与自然人复购频次结构图。"""
    mat = bi_cohort_retention[["m1_pct", "m2_pct", "m3_pct", "m4_pct", "m5_pct", "m6_pct"]].values
    cohorts = bi_cohort_retention["cohort_month"].tolist()
    users = bi_cohort_retention["cohort_users"].tolist()

    fig, (ax_hm, ax_bar) = plt.subplots(
        1,
        2,
        figsize=(15.4, 8.2),
        gridspec_kw={"width_ratios": [1.45, 1.08], "wspace": 0.42},
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.09, right=0.96, top=0.765, bottom=0.115)

    # 左图：同期群热力矩阵
    vmax = max(0.8, np.nanmax(mat))
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list(
        "porcelain_spruce", ["#EEF3F2", "#A9D6C9", "#1B8A6B", "#0E2A2B"]
    )
    ax_hm.imshow(mat, cmap=cmap, aspect="auto", vmin=0, vmax=vmax)
    style_panel_title(ax_hm, "月度新客 M1 至 M6 复购留存率矩阵（2017-01 至 2018-02）", pad=10)

    ax_hm.set_xticks(np.arange(6))
    ax_hm.set_xticklabels([f"M{i}" for i in range(1, 7)], fontsize=10, fontweight="bold", color=INK)
    ax_hm.set_yticks(np.arange(len(cohorts)))
    ax_hm.set_yticklabels(
        [f"{ym} ({u:,}人)" for ym, u in zip(cohorts, users)],
        fontsize=9.0,
        color=INK,
    )
    for spine in ax_hm.spines.values():
        spine.set_visible(False)
    ax_hm.tick_params(length=0)

    for r_idx in range(mat.shape[0]):
        for c_idx in range(mat.shape[1]):
            val = mat[r_idx, c_idx]
            txt_col = "#FFFFFF" if val >= vmax * 0.55 else INK
            ax_hm.text(
                c_idx,
                r_idx,
                f"{val:.2f}%",
                ha="center",
                va="center",
                fontsize=8.5,
                fontweight="bold" if val >= 0.50 else "normal",
                color=txt_col,
            )

    # 右图：自然人终身复购频次结构 + GMV 贡献对比
    cf = bi_customer_frequency.copy()
    cf["label"] = ["单次购买客户\n(1单)", "复购客户\n(2单)", "高频复购\n(3单及以上)"]
    ax_bar.set_xlim(0, 165)
    ax_bar.set_ylim(-0.75, 2.75)
    clean_axis(ax_bar, hide_left=True, hide_bottom=True)
    ax_bar.set_xticks([])
    ax_bar.set_yticks([])
    style_panel_title(ax_bar, "自然人用户数占比 vs GMV 贡献占比（%）", pad=10)

    for i, row in cf.iterrows():
        y_base = 2 - i
        draw_rounded_hbar(ax_bar, 0, y_base + 0.16, row["user_share_pct"], 0.26, HERO_BLUE, radius_in=0.04)
        draw_rounded_hbar(ax_bar, 0, y_base - 0.16, row["gmv_share_pct"], 0.26, HERO_GREEN, radius_in=0.04)
        ax_bar.text(-3.0, y_base, row["label"], ha="right", va="center", fontsize=9.2, fontweight="bold", color=INK)
        ax_bar.text(
            row["user_share_pct"] + 2.0,
            y_base + 0.16,
            f"人数 {row['user_share_pct']:.2f}% ({int(row['user_cnt']):,}人)",
            ha="left",
            va="center",
            fontsize=8.3,
            color=HERO_BLUE,
            fontweight="bold",
        )
        ax_bar.text(
            row["gmv_share_pct"] + 2.0,
            y_base - 0.16,
            f"GMV {row['gmv_share_pct']:.2f}% | LTV {row['avg_ltv_brl']:.1f} R$",
            ha="left",
            va="center",
            fontsize=8.3,
            color=HERO_GREEN,
            fontweight="bold",
        )

    rep_users = cf.loc[cf["freq_bucket"] != "1_单次购买客户", "user_share_pct"].sum()
    rep_gmv = cf.loc[cf["freq_bucket"] != "1_单次购买客户", "gmv_share_pct"].sum()
    ax_bar.text(
        4,
        -0.50,
        f"核心发现：仅 {rep_users:.2f}% 复购客户贡献 {rep_gmv:.2f}% GMV；\n平台高度依赖拉新，老客留存存在结构性断层",
        fontsize=8.6,
        color=HERO_RED,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", fc=HERO_RED_SOFT, ec=HERO_RED, lw=0.8),
    )

    add_clean_header(
        fig,
        "真实自然人同期群复购留存与客户生命周期价值结构",
        f"按 customer_unique_id 归并 96,096 名独立自然人：单月复购率仅维持 0.2%~0.7% 极低位，2单客户人均 LTV 约为单次买家的 1.9 倍",
        accent_color=HERO_GREEN,
    )
    add_clean_footer(fig, "数据口径：bi_cohort_retention（2017-01 至 2018-02 首单用户）与 bi_customer_frequency（全量 99,441 订单归并）")

    out_path = ASSETS_DIR / "fig06_cohort_retention_heatmap.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def plot_fig07_seller_concentration_risk(bi_seller_scorecard: pd.DataFrame) -> Path:
    """图 7：卖家销售集中度（CR10/CR50/长尾）与高风险尾部卖家风险分布图。"""
    sc = bi_seller_scorecard.copy()
    tier = (
        sc.groupby("seller_tier", as_index=False)
        .agg(
            seller_cnt=("seller_id", "count"),
            tier_gmv=("seller_gmv", "sum"),
            avg_late_pct=("late_rate_pct", "mean"),
            avg_score=("avg_review_score", "mean"),
        )
        .sort_values("seller_tier")
        .reset_index(drop=True)
    )
    tier["seller_share_pct"] = (tier["seller_cnt"] * 100.0 / tier["seller_cnt"].sum()).round(2)
    tier["gmv_share_pct"] = (tier["tier_gmv"] * 100.0 / tier["tier_gmv"].sum()).round(2)
    tier["short_name"] = ["Top 10\n头部大店", "Top 11-50\n腰部主力", "Top 51-200\n中坚商家", ">200\n长尾商家"]

    active = sc[sc["order_cnt"] >= 30].copy()
    risk_sum = (
        active.groupby("risk_level", as_index=False)
        .agg(
            seller_cnt=("seller_id", "count"),
            risk_gmv=("seller_gmv", "sum"),
            avg_late=("late_rate_pct", "mean"),
            avg_bad=("bad_review_1_2_pct", "mean"),
        )
    )
    order_map = {"健康": 0, "关注": 1, "高风险": 2}
    risk_sum["ord"] = risk_sum["risk_level"].map(order_map)
    risk_sum = risk_sum.sort_values("ord").reset_index(drop=True)
    risk_sum["gmv_share_pct"] = (risk_sum["risk_gmv"] * 100.0 / risk_sum["risk_gmv"].sum()).round(2)

    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(15.0, 7.8),
        gridspec_kw={"width_ratios": [1.15, 1.0], "wspace": 0.30},
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.075, right=0.955, top=0.76, bottom=0.11)

    # 左图：卖家数量占比 vs GMV 占比 双柱对比
    x = np.arange(len(tier))
    ax1.set_xlim(-0.6, len(tier) - 0.4)
    ax1.set_ylim(0, 108)
    clean_axis(ax1, hide_left=False, hide_bottom=False, grid_axis="y")
    style_panel_title(ax1, "卖家梯队分布：店铺数量占比 vs GMV 贡献占比（%）", pad=10)

    for i, row in tier.iterrows():
        draw_rounded_vbar(ax1, i - 0.16, 0, 0.28, row["seller_share_pct"], GRAY_MID, radius_in=0.04)
        draw_rounded_vbar(ax1, i + 0.16, 0, 0.28, row["gmv_share_pct"], HERO_BLUE, radius_in=0.04)
        ax1.text(i - 0.16, row["seller_share_pct"] + 1.8, f"{row['seller_share_pct']:.1f}%", ha="center", va="bottom", fontsize=8.8, color=TEXT_SUB, fontweight="bold")
        ax1.text(i + 0.16, row["gmv_share_pct"] + 1.8, f"{row['gmv_share_pct']:.1f}%", ha="center", va="bottom", fontsize=8.8, color=HERO_BLUE, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(tier["short_name"], fontsize=9.5, fontweight="bold", color=INK)
    ax1.set_ylabel("占比 (%)", fontsize=10, color=TEXT_SUB)
    from matplotlib.patches import Patch

    ax1.legend(
        handles=[
            Patch(facecolor=GRAY_MID, label="商家数量占比 (%)"),
            Patch(facecolor=HERO_BLUE, label="销售额 GMV 占比 (%)"),
        ],
        loc="upper left",
        frameon=False,
        fontsize=9.5,
    )

    # 右图：活跃商家（>=30单）风险分级与高风险商家 Top 列表指标对比
    ax2.set_xlim(0, 108)
    ax2.set_ylim(-0.6, 2.75)
    clean_axis(ax2, hide_left=True, hide_bottom=True)
    ax2.set_xticks([])
    ax2.set_yticks([])
    style_panel_title(ax2, f"活跃卖家风险分级与 GMV 暴露敞口（共 {len(active):,} 家 >=30单）", pad=10)

    color_map = {"健康": HERO_GREEN, "关注": AMBER, "高风险": HERO_RED}
    for idx, row in risk_sum.iterrows():
        y_pos = 2 - idx
        col = color_map[row["risk_level"]]
        draw_rounded_hbar(ax2, 0, y_pos, row["gmv_share_pct"], 0.44, col, radius_in=0.05)
        ax2.text(-2.0, y_pos, f"{row['risk_level']}\n({int(row['seller_cnt'])}家)", ha="right", va="center", fontsize=9.2, fontweight="bold", color=INK)
        ax2.text(
            row["gmv_share_pct"] + 2.0,
            y_pos + 0.08,
            f"GMV 占比 {row['gmv_share_pct']:.1f}% ({row['risk_gmv']/1e4:.1f}万 R$)",
            ha="left",
            va="center",
            fontsize=9.0,
            fontweight="bold",
            color=col,
        )
        ax2.text(
            row["gmv_share_pct"] + 2.0,
            y_pos - 0.14,
            f"均差评率 {row['avg_bad']:.1f}% | 均逾期率 {row['avg_late']:.1f}%",
            ha="left",
            va="center",
            fontsize=8.3,
            color=TEXT_SUB,
        )

    cr50_share = tier.loc[tier["seller_tier"].isin(["1_头部Top10 (CR10)", "2_腰部Top11-50"]), "gmv_share_pct"].sum()
    hr_row = risk_sum[risk_sum["risk_level"] == "高风险"].iloc[0]
    add_clean_header(
        fig,
        "供给侧商家集中度与尾部高风险预警分析",
        f"Top 50 头部与腰部卖家（仅占 {50*100/len(sc):.1f}% 商家数）贡献 {cr50_share:.1f}% 全站 GMV；活跃卖家中 {int(hr_row['seller_cnt'])} 家被判定为高风险（均差评率 {hr_row['avg_bad']:.1f}%）",
        accent_color=HERO_BLUE,
    )
    add_clean_footer(fig, "数据口径：bi_seller_scorecard；风险分级针对 >=30 单活跃卖家：差评率 >=25% 或逾期率 >=20% 判为高风险")

    out_path = ASSETS_DIR / "fig07_seller_concentration_risk.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def plot_fig08_business_impact_sizing(bi_impact_sizing: pd.DataFrame) -> Path:
    """图 8：三项可执行经营举措年化合格 GMV 增量敏感性测算图（保守/基准/乐观）。"""
    df = bi_impact_sizing.sort_values("base_uplift_brl", ascending=True).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(14.2, 7.0))
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.31, right=0.955, top=0.76, bottom=0.14)

    max_val = (df["optimistic_uplift_brl"].max() / 1e4) * 1.32
    ax.set_xlim(0, max_val)
    ax.set_ylim(-0.55, len(df) - 0.35)
    clean_axis(ax, hide_left=True, hide_bottom=False, grid_axis="x")
    ax.set_yticks([])
    style_panel_title(ax, "近 12 个月年化合格 GMV 挽回空间敏感性测算（万雷亚尔 R$）", pad=12)

    colors = [HERO_BLUE, HERO_GREEN, HERO_RED]
    for i, row in df.iterrows():
        cons = row["conservative_uplift_brl"] / 1e4
        base = row["base_uplift_brl"] / 1e4
        opt = row["optimistic_uplift_brl"] / 1e4
        col = colors[i % len(colors)]

        # 浅色底条表示区间上界，实心主色条表示基准值
        draw_rounded_hbar(ax, 0, i, base, 0.42, col, radius_in=0.05, zorder=3)
        ax.plot([cons, opt], [i, i], color=INK, linewidth=2.2, zorder=5)
        draw_hero_dot(ax, cons, i, "#FFFFFF", size=60, zorder=6)
        ax.scatter([cons], [i], s=55, facecolors="#FFFFFF", edgecolors=INK, linewidths=1.8, zorder=7)
        draw_hero_dot(ax, base, i, col, size=85, zorder=7)
        draw_hero_dot(ax, opt, i, INK, size=55, zorder=7)

        ax.text(
            -max_val * 0.02,
            i + 0.08,
            f"[{row['priority']}] {row['lever_name']}",
            ha="right",
            va="center",
            fontsize=10.2,
            fontweight="bold",
            color=INK,
        )
        ax.text(
            -max_val * 0.02,
            i - 0.17,
            row["assumption_base"],
            ha="right",
            va="center",
            fontsize=8.2,
            color=TEXT_SUB,
        )
        ax.text(
            opt + max_val * 0.015,
            i,
            f"基准 +{base:.1f}万  (区间 {cons:.1f}~{opt:.1f}万)",
            ha="left",
            va="center",
            fontsize=9.4,
            fontweight="bold",
            color=col,
        )

    ax.set_xlabel("年化新增北极星合格 GMV（万雷亚尔 10k R$）", fontsize=10, color=TEXT_SUB)

    tot_cons = df["conservative_uplift_brl"].sum() / 1e4
    tot_base = df["base_uplift_brl"].sum() / 1e4
    tot_opt = df["optimistic_uplift_brl"].sum() / 1e4

    add_clean_header(
        fig,
        "核心运营抓手年化合格 GMV 增量测算（P1 至 P3）",
        f"基准情景三项举措合计可挽回 {tot_base:.1f} 万雷亚尔合格 GMV（保守 {tot_cons:.1f} 万 ~ 乐观 {tot_opt:.1f} 万 R$），优先落地头部治理与重点州干线优化",
        accent_color=HERO_GREEN,
    )
    add_clean_footer(fig, "测算口径：基于近 12 个月（2017-09 至 2018-08）实际准时与逾期合格率差值及健康/高风险商家合格率差值计算")

    out_path = ASSETS_DIR / "fig08_business_impact_sizing.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def main() -> None:
    apply_editorial_rcparams()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 读取原始数据与 NLP 评价结果...")
    raw = load_raw_tables()
    products_cleaned, _, orders_master, order_items = build_cleaned_master_tables(raw)

    total_orders = len(orders_master)
    deliv_orders = int(orders_master["is_delivered"].sum())
    qual_orders = int(orders_master["is_qualified_order"].sum())
    total_gmv = float(orders_master["item_gmv"].sum())
    qual_gmv = float(orders_master["qualified_gmv"].sum())
    print(
        f"   orders_master 行数={total_orders:,}, 已签收={deliv_orders:,}, 合格单={qual_orders:,}, "
        f"总GMV={total_gmv:,.2f} R$, 合格GMV={qual_gmv:,.2f} R$ ({qual_gmv*100/total_gmv:.2f}%)"
    )

    print("2/4 构建 11 张 BI 标准宽表与评估矩阵...")
    bi_tables = build_bi_tables(
        products_cleaned,
        orders_master,
        order_items,
        raw["sellers"],
        raw["nlp_enriched"],
    )

    print("3/4 导出 Excel BI 汇报数据包与核心 CSV...")
    xlsx_path = export_excel_and_csvs(bi_tables)
    print(f"   已生成 Excel: {xlsx_path} (Sheets={len(bi_tables)})")

    print("4/4 生成 6 张暖雪白编辑级可视化图表（fig03 至 fig08）...")
    paths = [
        plot_fig03_qualified_gmv_trend(orders_master),
        plot_fig04_delivery_attribution_states(
            bi_tables["bi_late_root_cause"],
            bi_tables["bi_state_logistics"],
            orders_master,
        ),
        plot_fig05_category_quality_matrix(bi_tables["bi_category_daily"]),
        plot_fig06_cohort_retention_heatmap(
            bi_tables["bi_cohort_retention"], bi_tables["bi_customer_frequency"]
        ),
        plot_fig07_seller_concentration_risk(bi_tables["bi_seller_scorecard"]),
        plot_fig08_business_impact_sizing(bi_tables["bi_impact_sizing"]),
    ]
    for p in paths:
        print(f"   已输出图表: {p.name}")


if __name__ == "__main__":
    main()
