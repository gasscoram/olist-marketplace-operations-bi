# -*- coding: utf-8 -*-
"""
项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/04_rfm_freight_bad_review_drivers.py
脚本用途：
  1. 按自然人构建 RFM 客户价值分层（bi_rfm_segments.csv）
  2. 拆解巴西信用卡分期客单价规律与运费占商品价值比（bi_freight_payment_summary.csv）
  3. 基于多元 Logistic 回归拟合 1-2 星差评概率（bi_bad_review_drivers.csv），评估 OR 比值比与 ROC-AUC
  4. 绘制 fig09_rfm_payment_freight.png 与 fig10_bad_review_driver_model.png（冰瓷雾灰 + 深云杉墨绿主题）
"""

from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import openpyxl
from openpyxl.utils.dataframe import dataframe_to_rows
import pandas as pd
from scipy.stats import rankdata
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chart_style import (
    AMBER,
    GRAY_LIGHT,
    GRAY_MID,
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


def build_orders_analytical_base() -> pd.DataFrame:
    """加载核心原始表并重建防放大订单级宽表（99,441 行）。"""
    orders = pd.read_csv(
        RAW_DIR / "olist_orders_dataset.csv",
        parse_dates=[
            "order_purchase_timestamp",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    )
    customers = pd.read_csv(RAW_DIR / "olist_customers_dataset.csv")[
        ["customer_id", "customer_unique_id", "customer_state"]
    ]
    sellers = pd.read_csv(RAW_DIR / "olist_sellers_dataset.csv")[
        ["seller_id", "seller_state"]
    ].rename(columns={"seller_id": "primary_seller_id"})
    oi = pd.read_csv(
        RAW_DIR / "olist_order_items_dataset.csv", parse_dates=["shipping_limit_date"]
    )
    op = pd.read_csv(RAW_DIR / "olist_order_payments_dataset.csv")
    rev = pd.read_csv(
        RAW_DIR / "olist_order_reviews_dataset.csv",
        parse_dates=["review_answer_timestamp"],
    )

    items_agg = (
        oi.groupby("order_id", as_index=False)
        .agg(
            item_count=("order_item_id", "count"),
            primary_seller_id=("seller_id", "min"),
            item_gmv=("price", "sum"),
            freight_total=("freight_value", "sum"),
            max_shipping_limit_date=("shipping_limit_date", "max"),
        )
    )

    op["seq1_type"] = np.where(op["payment_sequential"] == 1, op["payment_type"], None)
    pay_agg = (
        op.groupby("order_id", as_index=False)
        .agg(
            payment_total=("payment_value", "sum"),
            max_installments=("payment_installments", "max"),
            seq1_type=("seq1_type", "first"),
            min_type=("payment_type", "min"),
        )
    )
    pay_agg["primary_payment_type"] = pay_agg["seq1_type"].fillna(pay_agg["min_type"])
    pay_agg = pay_agg.drop(columns=["seq1_type", "min_type"])

    rev_latest = (
        rev.sort_values(["order_id", "review_answer_timestamp", "review_id"])
        .drop_duplicates("order_id", keep="last")[["order_id", "review_score"]]
    )

    m = (
        orders.merge(customers, on="customer_id", how="inner")
        .merge(items_agg, on="order_id", how="left")
        .merge(pay_agg, on="order_id", how="left")
        .merge(rev_latest, on="order_id", how="left")
        .merge(sellers, on="primary_seller_id", how="left")
    )
    m["order_date"] = m["order_purchase_timestamp"].dt.normalize()
    m["item_count"] = m["item_count"].fillna(0).astype(int)
    m["item_gmv"] = m["item_gmv"].fillna(0.0)
    m["freight_total"] = m["freight_total"].fillna(0.0)
    m["payment_total"] = m["payment_total"].fillna(0.0)
    m["max_installments"] = m["max_installments"].fillna(0).astype(int)
    m["primary_payment_type"] = m["primary_payment_type"].fillna("unknown")
    m["is_delivered"] = (
        (m["order_status"] == "delivered") & m["order_delivered_customer_date"].notna()
    ).astype(int)
    m["is_late_delivery"] = (
        (m["is_delivered"] == 1)
        & (m["order_delivered_customer_date"] > m["order_estimated_delivery_date"])
    ).astype(int)
    m["delay_days"] = np.where(
        m["is_delivered"] == 1,
        (
            m["order_delivered_customer_date"].dt.normalize()
            - m["order_estimated_delivery_date"].dt.normalize()
        ).dt.days,
        np.nan,
    )
    m["seller_ship_overdue"] = (
        m["order_delivered_carrier_date"].notna()
        & m["max_shipping_limit_date"].notna()
        & (m["order_delivered_carrier_date"] > m["max_shipping_limit_date"])
    ).astype(int)
    m["is_cross_state"] = (
        m["seller_state"].notna() & (m["customer_state"] != m["seller_state"])
    ).astype(int)
    valid_eta = (m["is_delivered"] == 1) & (
        m["order_delivered_customer_date"] >= m["order_purchase_timestamp"]
    )
    m["eta_promised_days"] = np.where(
        valid_eta,
        (
            m["order_estimated_delivery_date"].dt.normalize()
            - m["order_purchase_timestamp"].dt.normalize()
        ).dt.days,
        np.nan,
    )
    m["actual_days"] = np.where(
        valid_eta,
        (
            m["order_delivered_customer_date"].dt.normalize()
            - m["order_purchase_timestamp"].dt.normalize()
        ).dt.days,
        np.nan,
    )
    m["buffer_days"] = np.where(
        valid_eta,
        (
            m["order_estimated_delivery_date"].dt.normalize()
            - m["order_delivered_customer_date"].dt.normalize()
        ).dt.days,
        np.nan,
    )
    return m


def compute_rfm_segments(m: pd.DataFrame) -> pd.DataFrame:
    """按自然人 customer_unique_id 计算 RFM 客户分群并导出 CSV。"""
    non_cancel = m[m["order_status"] != "canceled"].copy()
    snap_date = non_cancel["order_date"].max()
    u = non_cancel.groupby("customer_unique_id", as_index=False).agg(
        last_order=("order_date", "max"),
        freq=("order_id", "count"),
        monetary=("item_gmv", "sum"),
    )
    u["recency_days"] = (snap_date - u["last_order"]).dt.days
    conds = [
        (u["freq"] >= 2) & (u["recency_days"] <= 180) & (u["monetary"] >= 200),
        u["freq"] >= 2,
        (u["recency_days"] <= 180) & (u["monetary"] >= 150),
        (u["recency_days"] > 180) & (u["monetary"] >= 150),
    ]
    labels = [
        "1_核心高价值复购",
        "2_一般复购客户",
        "3_近期高消费新客",
        "4_沉睡高客单客户",
    ]
    u["rfm_segment"] = np.select(conds, labels, default="5_单次低客单长尾")

    rfm = (
        u.groupby("rfm_segment", as_index=False)
        .agg(
            user_cnt=("customer_unique_id", "count"),
            total_gmv_brl=("monetary", "sum"),
            avg_recency_days=("recency_days", "mean"),
            avg_monetary_brl=("monetary", "mean"),
        )
        .sort_values("rfm_segment")
        .reset_index(drop=True)
    )
    rfm["user_share_pct"] = (rfm["user_cnt"] * 100.0 / rfm["user_cnt"].sum()).round(2)
    rfm["gmv_share_pct"] = (rfm["total_gmv_brl"] * 100.0 / rfm["total_gmv_brl"].sum()).round(2)
    rfm["total_gmv_brl"] = rfm["total_gmv_brl"].round(2)
    rfm["avg_recency_days"] = rfm["avg_recency_days"].round(1)
    rfm["avg_monetary_brl"] = rfm["avg_monetary_brl"].round(2)
    rfm = rfm[
        [
            "rfm_segment",
            "user_cnt",
            "user_share_pct",
            "total_gmv_brl",
            "gmv_share_pct",
            "avg_recency_days",
            "avg_monetary_brl",
        ]
    ]
    rfm.to_csv(PROCESSED_DIR / "bi_rfm_segments.csv", index=False, encoding="utf-8-sig")
    return rfm


def compute_installment_and_freight(m: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """统计信用卡分期客单价阶梯与运费占商品价值比区间口碑。"""
    pay_df = m[m["item_gmv"] > 0].copy()
    is_cc = pay_df["primary_payment_type"] == "credit_card"
    inst = pay_df["max_installments"]
    p_conds = [
        is_cc & (inst <= 1),
        is_cc & inst.between(2, 3),
        is_cc & inst.between(4, 6),
        is_cc & inst.between(7, 10),
        is_cc & (inst > 10),
        pay_df["primary_payment_type"] == "boleto",
    ]
    p_labels = [
        "1_信用卡1期",
        "2_信用卡2~3期",
        "3_信用卡4~6期",
        "4_信用卡7~10期",
        "5_信用卡10期+",
        "6_Boleto凭证",
    ]
    pay_df["tier"] = np.select(p_conds, p_labels, default="7_其他支付")
    inst_sum = (
        pay_df.groupby("tier", as_index=False)
        .agg(
            orders=("order_id", "count"),
            total_gmv_brl=("item_gmv", "sum"),
            avg_order_gmv_brl=("item_gmv", "mean"),
        )
        .sort_values("tier")
        .reset_index(drop=True)
    )
    inst_sum["order_share_pct"] = (inst_sum["orders"] * 100.0 / inst_sum["orders"].sum()).round(2)
    inst_sum["avg_order_gmv_brl"] = inst_sum["avg_order_gmv_brl"].round(2)

    fr_df = m[(m["is_delivered"] == 1) & m["review_score"].notna() & (m["item_gmv"] > 0)].copy()
    fr_ratio = fr_df["freight_total"] / fr_df["item_gmv"]
    f_conds = [
        fr_ratio < 0.10,
        fr_ratio < 0.20,
        fr_ratio < 0.35,
        fr_ratio < 0.50,
    ]
    f_labels = ["<10%", "10%~20%", "20%~35%", "35%~50%"]
    fr_df["bucket"] = np.select(f_conds, f_labels, default=">=50%")
    fr_df["bucket_ord"] = np.select(f_conds, [1, 2, 3, 4], default=5)
    fr_df["is_bad"] = (fr_df["review_score"] <= 2).astype(int)
    fr_sum = (
        fr_df.groupby(["bucket_ord", "bucket"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            avg_review_score=("review_score", "mean"),
            bad_rate_pct=("is_bad", lambda s: round(s.mean() * 100.0, 2)),
        )
        .sort_values("bucket_ord")
        .reset_index(drop=True)
    )
    fr_sum["order_share_pct"] = (fr_sum["orders"] * 100.0 / fr_sum["orders"].sum()).round(2)
    fr_sum["avg_review_score"] = fr_sum["avg_review_score"].round(2)

    # 合并输出标准化经济汇总 CSV
    comb = pd.concat(
        [
            inst_sum.assign(dimension="信用卡分期与支付").rename(
                columns={"tier": "bucket", "avg_order_gmv_brl": "metric_value"}
            )[["dimension", "bucket", "orders", "order_share_pct", "metric_value"]],
            fr_sum.assign(dimension="运费占商品价格比").rename(
                columns={"bad_rate_pct": "metric_value"}
            )[["dimension", "bucket", "orders", "order_share_pct", "metric_value"]],
        ],
        ignore_index=True,
    )
    comb.to_csv(PROCESSED_DIR / "bi_freight_payment_summary.csv", index=False, encoding="utf-8-sig")
    return inst_sum, fr_sum


def fit_bad_review_logit(m: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, float]:
    """使用多元 Logistic 回归量化 1-2 星差评核心驱动因素，返回 OR 表、校准十分位与 ROC-AUC。"""
    df = m[
        (m["is_delivered"] == 1) & m["review_score"].notna() & (m["item_gmv"] > 0)
    ].copy()
    df["is_bad_review"] = (df["review_score"] <= 2).astype(int)
    df["excess_delay_5d"] = df["delay_days"].clip(lower=0, upper=30) / 5.0
    df["freight_ratio_10pct"] = (df["freight_total"] / df["item_gmv"]).clip(lower=0, upper=2.0) * 10.0
    df["is_multi_item"] = (df["item_count"] > 1).astype(int)
    df["log_gmv_centered"] = np.log1p(df["item_gmv"]) - np.log1p(df["item_gmv"]).mean()

    features = [
        ("is_late_delivery", "签收逾期送达 (0/1)"),
        ("excess_delay_5d", "额外延误天数 (每+5天)"),
        ("seller_ship_overdue", "商家超时交运 (0/1)"),
        ("is_multi_item", "多件商品订单 (0/1)"),
        ("is_cross_state", "跨州长途履约 (0/1)"),
        ("freight_ratio_10pct", "运费占商品价比 (每+10%)"),
        ("log_gmv_centered", "订单商品金额对数"),
    ]
    col_names = [f[0] for f in features]
    X = sm.add_constant(df[col_names])
    y = df["is_bad_review"]
    res = sm.Logit(y, X).fit(disp=False)

    ci = res.conf_int()
    rows = []
    for col, cn_label in features:
        coef = float(res.params[col])
        or_val = float(np.exp(coef))
        or_low = float(np.exp(ci.loc[col, 0]))
        or_high = float(np.exp(ci.loc[col, 1]))
        pval = float(res.pvalues[col])
        rows.append(
            {
                "feature": col,
                "feature_cn": cn_label,
                "coef": round(coef, 4),
                "odds_ratio": round(or_val, 3),
                "or_ci_low": round(or_low, 3),
                "or_ci_high": round(or_high, 3),
                "p_value": pval,
                "is_significant": "Yes" if pval < 0.05 else "No",
            }
        )
    or_df = pd.DataFrame(rows).sort_values("odds_ratio", ascending=True).reset_index(drop=True)

    y_pred = np.asarray(res.predict(X))
    # 使用精确 Wilcoxon/Mann-Whitney 秩方法计算 ROC-AUC
    ranks = rankdata(y_pred)
    pos_mask = y.values == 1
    n_pos = int(pos_mask.sum())
    n_neg = int((~pos_mask).sum())
    roc_auc = float((ranks[pos_mask].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))

    or_df["model_roc_auc"] = round(roc_auc, 4)
    or_df.to_csv(PROCESSED_DIR / "bi_bad_review_drivers.csv", index=False, encoding="utf-8-sig")

    calib = pd.DataFrame({"y": y.values, "y_pred": y_pred})
    calib["decile"] = pd.qcut(calib["y_pred"], 10, labels=False, duplicates="drop") + 1
    calib_df = (
        calib.groupby("decile", as_index=False)
        .agg(
            orders=("y", "count"),
            pred_pct=("y_pred", lambda s: round(s.mean() * 100.0, 2)),
            obs_pct=("y", lambda s: round(s.mean() * 100.0, 2)),
        )
        .sort_values("decile")
        .reset_index(drop=True)
    )
    return or_df, calib_df, roc_auc


def plot_fig09_rfm_payment_freight(
    rfm: pd.DataFrame, inst_sum: pd.DataFrame, fr_sum: pd.DataFrame
) -> Path:
    """绘制 fig09_rfm_payment_freight.png：RFM 客户分层与信用卡分期/运费经济分析。"""
    fig, (ax1, ax2, ax3) = plt.subplots(
        1,
        3,
        figsize=(16.0, 7.6),
        gridspec_kw={"width_ratios": [1.35, 1.0, 1.0], "wspace": 0.34},
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.148, right=0.96, top=0.76, bottom=0.14)

    # 左图：RFM 五大客群人数占比 vs GMV 占比
    rfm_plot = rfm.iloc[::-1].reset_index(drop=True)
    clean_lbls = [
        "单次低客单长尾\n(1单, <150 R$)",
        "沉睡高客单客户\n(>180天, >=150 R$)",
        "近期高消费新客\n(<=180天, >=150 R$)",
        "一般复购客户\n(>=2单)",
        "核心高价值复购\n(>=2单, <=180天)",
    ]
    ax1.set_xlim(0, 92)
    ax1.set_ylim(-0.6, 4.65)
    clean_axis(ax1, hide_left=True, hide_bottom=True)
    ax1.set_xticks([])
    ax1.set_yticks([])
    style_panel_title(ax1, "自然人 RFM 分层：人数 vs GMV 占比（%）", pad=12)

    for i, row in rfm_plot.iterrows():
        draw_rounded_hbar(ax1, 0, i + 0.16, row["user_share_pct"], 0.25, HERO_BLUE, radius_in=0.04)
        draw_rounded_hbar(ax1, 0, i - 0.16, row["gmv_share_pct"], 0.25, HERO_GREEN, radius_in=0.04)
        ax1.text(-2.0, i, clean_lbls[i], ha="right", va="center", fontsize=8.4, fontweight="bold", color=INK)
        ax1.text(
            row["user_share_pct"] + 1.5,
            i + 0.16,
            f"人 {row['user_share_pct']:.1f}% ({int(row['user_cnt']):,})",
            ha="left",
            va="center",
            fontsize=8.1,
            color=HERO_BLUE,
            fontweight="bold",
        )
        ax1.text(
            row["gmv_share_pct"] + 1.5,
            i - 0.16,
            f"GMV {row['gmv_share_pct']:.1f}% | 均{row['avg_monetary_brl']:.0f} R$",
            ha="left",
            va="center",
            fontsize=8.1,
            color=HERO_GREEN,
            fontweight="bold",
        )

    # 中图：信用卡分期档位客单价（只看信用卡 1~5 档）
    cc = inst_sum[inst_sum["tier"].str.contains("信用卡")].reset_index(drop=True)
    x_cc = np.arange(len(cc))
    ax2.set_xlim(-0.6, len(cc) - 0.4)
    ax2.set_ylim(0, cc["avg_order_gmv_brl"].max() * 1.24)
    clean_axis(ax2, hide_left=False, hide_bottom=False, grid_axis="y")
    style_panel_title(ax2, "信用卡分期档位客单价 AOV (R$)", pad=12)

    for i, row in cc.iterrows():
        col = HERO_BLUE if i < 4 else HERO_GREEN
        draw_rounded_vbar(ax2, i, 0, 0.56, row["avg_order_gmv_brl"], col, radius_in=0.04)
        ax2.text(
            i,
            row["avg_order_gmv_brl"] + 8.0,
            f"{row['avg_order_gmv_brl']:.0f}\n({row['order_share_pct']:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color=INK,
        )
    ax2.set_xticks(x_cc)
    ax2.set_xticklabels(["1期", "2~3期", "4~6期", "7~10期", "10期+"], fontsize=8.8, color=INK)
    ax2.set_ylabel("纯商品客单价 (R$)", fontsize=9.5, color=TEXT_SUB)

    # 右图：运费占商品价格比对差评率影响
    x_fr = np.arange(len(fr_sum))
    ax3.set_xlim(-0.6, len(fr_sum) - 0.4)
    ax3.set_ylim(0, fr_sum["bad_rate_pct"].max() * 1.32)
    clean_axis(ax3, hide_left=False, hide_bottom=False, grid_axis="y")
    style_panel_title(ax3, "运费占商品价值比 vs 差评率（%）", pad=12)

    for i, row in fr_sum.iterrows():
        col = HERO_GREEN if row["bad_rate_pct"] < 12.5 else (AMBER if row["bad_rate_pct"] < 15.0 else HERO_RED)
        draw_rounded_vbar(ax3, i, 0, 0.56, row["bad_rate_pct"], col, radius_in=0.04)
        ax3.text(
            i,
            row["bad_rate_pct"] + 0.5,
            f"{row['bad_rate_pct']:.1f}%\n({row['avg_review_score']:.2f}星)",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color=col,
        )
    ax3.set_xticks(x_fr)
    ax3.set_xticklabels(fr_sum["bucket"], rotation=20, ha="right", fontsize=8.4, color=INK)
    ax3.set_ylabel("1-2 星低分差评率 (%)", fontsize=9.5, color=TEXT_SUB)

    high_val_gmv = rfm.loc[rfm["rfm_segment"].isin(["1_核心高价值复购", "3_近期高消费新客", "4_沉睡高客单客户"]), "gmv_share_pct"].sum()
    cc_10plus_aov = cc.iloc[-1]["avg_order_gmv_brl"]
    cc_1_aov = cc.iloc[0]["avg_order_gmv_brl"]
    add_clean_header(
        fig,
        "自然人 RFM 价值分层、分期消费杠杆与运费负担口碑效应",
        f"沉睡与高客单新客等三类高客单群体贡献 {high_val_gmv:.1f}% 全站 GMV；信用卡 10 期以上分期客单价达 {cc_10plus_aov:.0f} R$（1期的 {cc_10plus_aov/cc_1_aov:.1f} 倍）；极高运费比差评率明显走高",
        accent_color=HERO_BLUE,
    )
    add_clean_footer(fig, "数据口径：按 customer_unique_id 归并 95,560 位非取消单自然人（99,441 全量订单明细同步分期与运费占比）")

    out_path = ASSETS_DIR / "fig09_rfm_payment_freight.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def plot_fig10_bad_review_driver_model(
    or_df: pd.DataFrame, calib_df: pd.DataFrame, roc_auc: float
) -> Path:
    """绘制 fig10_bad_review_driver_model.png：多元 Logistic 回归 OR 森林图与预测校准曲线。"""
    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(15.4, 7.6),
        gridspec_kw={"width_ratios": [1.3, 1.0], "wspace": 0.30},
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.20, right=0.955, top=0.76, bottom=0.13)

    # 左图：Logistic 回归 Odds Ratio 森林图（对数横轴，参考线 OR=1.0）
    from matplotlib.ticker import NullFormatter

    xmin = max(0.75, or_df["or_ci_low"].min() * 0.85)
    xmax = max(6.2, or_df["or_ci_high"].max() * 1.48)
    ax1.set_xscale("log")
    ax1.set_xlim(xmin, xmax)
    ax1.set_ylim(-0.6, len(or_df) - 0.35)
    clean_axis(ax1, hide_left=True, hide_bottom=False, grid_axis="x")
    ax1.xaxis.set_minor_formatter(NullFormatter())
    ax1.set_xticks([0.8, 1.0, 1.5, 2.0, 3.0, 5.0])
    ax1.set_xticklabels(["0.8x", "1.0x", "1.5x", "2.0x", "3.0x", "5.0x"], fontsize=9.0, color=INK)
    ax1.set_yticks([])
    style_panel_title(ax1, f"1-2 星差评风险多元 Logistic 回归比值比 (OR | ROC-AUC = {roc_auc:.3f})", pad=12)

    ax1.axvline(1.0, color=GRAY_MID, linestyle="--", linewidth=1.3, zorder=1)
    for i, row in or_df.iterrows():
        or_v = row["odds_ratio"]
        col = HERO_RED if or_v >= 1.8 else (AMBER if or_v > 1.05 else HERO_GREEN)
        ax1.plot([row["or_ci_low"], row["or_ci_high"]], [i, i], color=INK, linewidth=2.0, zorder=3)
        draw_hero_dot(ax1, or_v, i, col, size=85, zorder=5)
        ax1.text(
            xmin * 0.94,
            i,
            row["feature_cn"],
            ha="right",
            va="center",
            fontsize=9.2,
            fontweight="bold" if or_v >= 1.5 else "normal",
            color=INK,
        )
        p_txt = "<0.001" if row["p_value"] < 0.001 else f"{row['p_value']:.3f}"
        ax1.text(
            row["or_ci_high"] * 1.07,
            i,
            f"OR = {or_v:.2f} (95%CI {row['or_ci_low']:.2f}~{row['or_ci_high']:.2f}, p={p_txt})",
            ha="left",
            va="center",
            fontsize=8.3,
            fontweight="bold" if or_v >= 1.5 else "normal",
            color=col,
        )
    ax1.set_xlabel("比值比 Odds Ratio（对数刻度；>1 表示差评风险显著放大）", fontsize=9.5, color=TEXT_SUB)

    # 右图：十分位预测概率 vs 实际差评率校准检验
    x_d = calib_df["decile"].values
    ymax_c = max(calib_df["pred_pct"].max(), calib_df["obs_pct"].max()) * 1.18
    ax2.set_xlim(0.5, len(x_d) + 0.5)
    ax2.set_ylim(0, ymax_c)
    clean_axis(ax2, hide_left=False, hide_bottom=False, grid_axis="y")
    style_panel_title(ax2, "风险预测十分位：模型预测概率 vs 实际差评率（%）", pad=12)

    ax2.plot(x_d, calib_df["pred_pct"], color=HERO_BLUE, linestyle="--", linewidth=2.0, label="模型预测差评概率 (%)", zorder=3)
    ax2.plot(x_d, calib_df["obs_pct"], color=HERO_RED, linewidth=2.5, label="真实观测 1-2 星差评率 (%)", zorder=4)
    for _, row in calib_df.iterrows():
        draw_hero_dot(ax2, row["decile"], row["pred_pct"], HERO_BLUE, size=40, hollow=True, zorder=4)
        draw_hero_dot(ax2, row["decile"], row["obs_pct"], HERO_RED, size=55, zorder=5)

    top_dec = calib_df.iloc[-1]
    bot_dec = calib_df.iloc[0]
    ax2.text(
        top_dec["decile"] - 0.15,
        top_dec["obs_pct"] + 2.2,
        f"Top10%高风险\n实测 {top_dec['obs_pct']:.1f}%",
        ha="right",
        fontsize=8.5,
        fontweight="bold",
        color=HERO_RED,
    )
    ax2.text(
        bot_dec["decile"] + 0.15,
        bot_dec["obs_pct"] + 3.0,
        f"最低分位 {bot_dec['obs_pct']:.1f}%",
        ha="left",
        fontsize=8.5,
        fontweight="bold",
        color=HERO_GREEN,
    )
    ax2.set_xticks(x_d)
    ax2.set_xticklabels([f"D{int(d)}" for d in x_d], fontsize=9.0, color=INK)
    ax2.set_xlabel("模型风险评分十分位（D1 最低风险 → D10 最高风险）", fontsize=9.5, color=TEXT_SUB)
    ax2.set_ylabel("差评概率 (%)", fontsize=9.5, color=TEXT_SUB)
    ax2.legend(loc="upper left", frameon=False, fontsize=9.2)

    late_or = or_df.loc[or_df["feature"] == "is_late_delivery", "odds_ratio"].iloc[0]
    multi_or = or_df.loc[or_df["feature"] == "is_multi_item", "odds_ratio"].iloc[0]
    add_clean_header(
        fig,
        "全链路运营因素对 1 至 2 星差评的独立驱动量化（Logistic 回归模型）",
        f"控制其他变量后，签收逾期使差评发生比跃升至 {late_or:.2f} 倍、多件订单达 {multi_or:.2f} 倍；风险模型 ROC-AUC = {roc_auc:.3f}，Top10% 订单实测差评率高达 {top_dec['obs_pct']:.1f}%",
        accent_color=HERO_RED,
    )
    add_clean_footer(fig, "样本口径：95,127+ 笔已完成签收、含评价及有效商品金额订单；statsmodels 二元 Logistic 极大似然估计")

    out_path = ASSETS_DIR / "fig10_bad_review_driver_model.png"
    fig.savefig(out_path, dpi=220, facecolor=PAPER_BG)
    plt.close(fig)
    return out_path


def main() -> None:
    apply_editorial_rcparams()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 构建防放大宽表...")
    m = build_orders_analytical_base()

    print("2/4 计算 RFM 分层与信用卡分期/运费经济...")
    rfm = compute_rfm_segments(m)
    inst_sum, fr_sum = compute_installment_and_freight(m)

    print("3/4 拟合多元 Logistic 差评驱动回归模型与 ETA 缓冲 / Gini 分析...")
    or_df, calib_df, roc_auc = fit_bad_review_logit(m)
    print(f"   Model ROC-AUC = {roc_auc:.4f}")
    print(or_df[["feature_cn", "odds_ratio", "or_ci_low", "or_ci_high", "p_value"]].to_string(index=False))

    # 计算 ETA 承诺缓冲（Estimated - Actual）及卖家 Gini 系数、类目 80/20 帕累托 집중度
    oi_raw = pd.read_csv(RAW_DIR / "olist_order_items_dataset.csv")
    prod_raw = pd.read_csv(RAW_DIR / "olist_products_dataset.csv")
    tr_raw = pd.read_csv(RAW_DIR / "product_category_name_translation.csv", encoding="utf-8-sig")
    seller_gmv = oi_raw.groupby("seller_id")["price"].sum().sort_values().to_numpy()
    n_s = len(seller_gmv)
    seller_gini = float(
        (2.0 * np.sum(np.arange(1, n_s + 1) * seller_gmv) / (n_s * np.sum(seller_gmv)))
        - (n_s + 1) / n_s
    )
    cat_df = (
        oi_raw.merge(prod_raw[["product_id", "product_category_name"]], on="product_id", how="left")
        .merge(tr_raw, on="product_category_name", how="left")
    )
    cat_df["category_en"] = cat_df["product_category_name_english"].fillna("unknown")
    cat_rev = (
        cat_df[cat_df["category_en"] != "unknown"]
        .groupby("category_en")["price"]
        .sum()
        .sort_values(ascending=False)
    )
    cum_share = cat_rev.cumsum() / cat_rev.sum()
    pareto_cnt = int((cum_share <= 0.80).sum() + 1)
    total_cat_cnt = int(len(cat_rev))

    deliv_eta = m[(m["is_delivered"] == 1) & m["buffer_days"].notna()].copy()
    overall_buf = float(deliv_eta["buffer_days"].mean())
    eta_df = (
        deliv_eta.groupby("customer_state", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            avg_eta_promised_days=("eta_promised_days", "mean"),
            avg_actual_days=("actual_days", "mean"),
            avg_buffer_days=("buffer_days", "mean"),
            late_rate_pct=("is_late_delivery", lambda s: round(s.mean() * 100.0, 2)),
        )
    )
    eta_df = (
        eta_df[eta_df["delivered_orders"] >= 500]
        .sort_values("avg_buffer_days", ascending=True)
        .reset_index(drop=True)
    )
    for c in ["avg_eta_promised_days", "avg_actual_days", "avg_buffer_days"]:
        eta_df[c] = eta_df[c].round(2)
    eta_df["seller_gini"] = round(seller_gini, 4)
    eta_df["pareto_80_cat_cnt"] = pareto_cnt
    eta_df["total_cat_cnt"] = total_cat_cnt
    eta_df.to_csv(PROCESSED_DIR / "bi_eta_buffer_pareto.csv", index=False, encoding="utf-8-sig")
    print(
        f"   全站平均 ETA 缓冲 = +{overall_buf:.2f} 天 | 卖家 GMV Gini = {seller_gini:.4f} | "
        f"类目 80% 帕累托 = {pareto_cnt}/{total_cat_cnt}"
    )

    # 同步回写 4 张新表至 olist_bi_reporting_pack.xlsx，联动 Power BI 数据源
    comb_df = pd.read_csv(PROCESSED_DIR / "bi_freight_payment_summary.csv")
    xlsx_path = PROCESSED_DIR / "olist_bi_reporting_pack.xlsx"
    if xlsx_path.exists():
        wb = openpyxl.load_workbook(xlsx_path)
        for sname, df_s in [
            ("bi_rfm_segments", rfm),
            ("bi_freight_payment_summary", comb_df),
            ("bi_bad_review_drivers", or_df),
            ("bi_eta_buffer_pareto", eta_df),
        ]:
            if sname in wb.sheetnames:
                del wb[sname]
            ws = wb.create_sheet(title=sname)
            for row in dataframe_to_rows(df_s, index=False, header=True):
                ws.append(row)
        wb.save(xlsx_path)
        print(f"   [同步] 已写入 4 张新增分析表至 {xlsx_path.name} (Sheets={len(wb.sheetnames)})")

    print("4/4 绘制 fig09 与 fig10（冰瓷雾灰 + 深云杉墨绿控制塔主题）...")
    p9 = plot_fig09_rfm_payment_freight(rfm, inst_sum, fr_sum)
    p10 = plot_fig10_bad_review_driver_model(or_df, calib_df, roc_auc)
    print(f"   已输出: {p9.name}, {p10.name}")


if __name__ == "__main__":
    main()
