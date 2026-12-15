# -*- coding: utf-8 -*-
"""
项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/05_geospatial_corridors_and_split_orders.py
脚本用途：基于巴西 27 州官方经纬度计算 Haversine 走廊距离与跨州履约瓶颈，
          识别多卖家拆单引发的评价体验落差、商品重量运费比以及跨类目关联购买组合；
          同步更新 Excel 数据包并绘制 fig11–fig12 控制塔图表
"""

from collections import Counter
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch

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
OUT_DIR = PROJECT_ROOT / "data" / "processed"
ASSETS_DIR = PROJECT_ROOT / "assets"
XLSX_PATH = OUT_DIR / "olist_bi_reporting_pack.xlsx"

# 巴西 27 个联邦单位州府经纬度 (lat, lng)
STATE_COORDS = {
    "AC": (-9.975, -67.824), "AL": (-9.666, -35.735), "AM": (-3.119, -60.022),
    "AP": (0.035, -51.069),  "BA": (-12.971, -38.501), "CE": (-3.717, -38.543),
    "DF": (-15.794, -47.883),"ES": (-20.316, -40.313), "GO": (-16.686, -49.265),
    "MA": (-2.531, -44.307), "MG": (-19.917, -43.935), "MS": (-20.469, -54.620),
    "MT": (-15.601, -56.098),"PA": (-1.456, -48.490),  "PB": (-7.115, -34.864),
    "PE": (-8.048, -34.877), "PI": (-5.089, -42.802),  "PR": (-25.428, -49.273),
    "RJ": (-22.907, -43.173),"RN": (-5.795, -35.211),  "RO": (-8.762, -63.904),
    "RR": (2.820, -60.676),  "RS": (-30.035, -51.218), "SC": (-27.595, -48.548),
    "SE": (-10.947, -37.073),"SP": (-23.551, -46.633), "TO": (-10.184, -48.334),
}


def compute_geospatial_and_structure():
    """计算 Haversine 物流走廊、多卖家拆单结构、商品重量运费比与跨类目篮子组合。"""
    orders = pd.read_csv(
        RAW_DIR / "olist_orders_dataset.csv",
        parse_dates=[
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    )
    items = pd.read_csv(RAW_DIR / "olist_order_items_dataset.csv")
    cust = pd.read_csv(RAW_DIR / "olist_customers_dataset.csv")
    sellers = pd.read_csv(RAW_DIR / "olist_sellers_dataset.csv")
    reviews = pd.read_csv(RAW_DIR / "olist_order_reviews_dataset.csv")
    prods = pd.read_csv(RAW_DIR / "olist_products_dataset.csv")
    trans = pd.read_csv(RAW_DIR / "product_category_name_translation.csv")

    deliv = orders[orders["order_status"] == "delivered"].dropna(
        subset=["order_delivered_customer_date", "order_estimated_delivery_date"]
    ).copy()
    deliv["actual_days"] = (
        deliv["order_delivered_customer_date"] - deliv["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    deliv["is_late"] = (
        deliv["order_delivered_customer_date"] > deliv["order_estimated_delivery_date"]
    ).astype(int)

    rev_agg = reviews.groupby("order_id", as_index=False)["review_score"].mean()
    rev_agg["is_bad"] = (rev_agg["review_score"] <= 2.0).astype(int)

    oi = items.groupby("order_id", as_index=False).agg(
        item_cnt=("order_item_id", "count"),
        seller_cnt=("seller_id", "nunique"),
        first_seller=("seller_id", "first"),
        price_sum=("price", "sum"),
        freight_sum=("freight_value", "sum"),
    )

    df = (
        deliv.merge(oi, on="order_id", how="inner")
        .merge(cust[["customer_id", "customer_state"]], on="customer_id", how="left")
        .merge(
            sellers[["seller_id", "seller_state"]],
            left_on="first_seller",
            right_on="seller_id",
            how="left",
        )
        .merge(rev_agg, on="order_id", how="left")
    )

    df["s_lat"] = df["seller_state"].map(lambda s: STATE_COORDS.get(s, (np.nan, np.nan))[0])
    df["s_lng"] = df["seller_state"].map(lambda s: STATE_COORDS.get(s, (np.nan, np.nan))[1])
    df["c_lat"] = df["customer_state"].map(lambda s: STATE_COORDS.get(s, (np.nan, np.nan))[0])
    df["c_lng"] = df["customer_state"].map(lambda s: STATE_COORDS.get(s, (np.nan, np.nan))[1])

    earth_r = 6371.0
    lat1, lon1, lat2, lon2 = map(np.radians, [df["s_lat"], df["s_lng"], df["c_lat"], df["c_lng"]])
    a_hav = (
        np.sin((lat2 - lat1) / 2.0) ** 2
        + np.cos(lat1) * np.cos(lat2) * (np.sin((lon2 - lon1) / 2.0) ** 2)
    )
    df["corridor_km"] = 2.0 * earth_r * np.arcsin(np.sqrt(a_hav))
    df["corridor"] = df["seller_state"] + "->" + df["customer_state"]

    # 1. 走廊汇总（样本量 >= 300 的主要履约走廊）
    cor_all = (
        df.groupby(["corridor", "seller_state", "customer_state"], as_index=False)
        .agg(
            corridor_km=("corridor_km", "mean"),
            orders=("order_id", "count"),
            avg_delivery_days=("actual_days", "mean"),
            late_rate_pct=("is_late", lambda s: s.mean() * 100.0),
            avg_freight_brl=("freight_sum", "mean"),
            bad_review_pct=("is_bad", lambda s: s.mean() * 100.0),
            gmv_brl=("price_sum", "sum"),
        )
    )
    cor_df = (
        cor_all[cor_all["orders"] >= 300]
        .sort_values("late_rate_pct", ascending=False)
        .reset_index(drop=True)
    )
    for col in ["corridor_km", "avg_delivery_days", "late_rate_pct", "avg_freight_brl", "bad_review_pct", "gmv_brl"]:
        cor_df[col] = cor_df[col].round(2)

    # 州节点聚合（地图绘制基准）
    state_nodes = (
        df.groupby("customer_state", as_index=False)
        .agg(
            orders=("order_id", "count"),
            late_rate_pct=("is_late", lambda s: s.mean() * 100.0),
            bad_review_pct=("is_bad", lambda s: s.mean() * 100.0),
        )
    )
    state_nodes["lat"] = state_nodes["customer_state"].map(lambda s: STATE_COORDS[s][0])
    state_nodes["lng"] = state_nodes["customer_state"].map(lambda s: STATE_COORDS[s][1])

    # 2. 订单拆包结构诊断
    df["order_structure"] = np.where(
        df["item_cnt"] == 1,
        "单件订单 (1件)",
        np.where(df["seller_cnt"] == 1, "多件同卖家 (>=2件/1卖家)", "跨卖家拆单 (>=2卖家)"),
    )
    struct_df = (
        df.groupby("order_structure", as_index=False)
        .agg(
            orders=("order_id", "count"),
            avg_items=("item_cnt", "mean"),
            avg_price_brl=("price_sum", "mean"),
            avg_freight_brl=("freight_sum", "mean"),
            late_rate_pct=("is_late", lambda s: s.mean() * 100.0),
            avg_review_score=("review_score", "mean"),
            bad_review_pct=("is_bad", lambda s: s.mean() * 100.0),
        )
        .sort_values("bad_review_pct", ascending=True)
        .reset_index(drop=True)
    )
    for col in ["avg_items", "avg_price_brl", "avg_freight_brl", "late_rate_pct", "avg_review_score", "bad_review_pct"]:
        struct_df[col] = struct_df[col].round(2)

    # 3. 商品重量分档与运费经济性
    ip = (
        items.merge(prods[["product_id", "product_weight_g"]], on="product_id", how="left")
        .merge(deliv[["order_id", "actual_days", "is_late"]], on="order_id", how="inner")
        .merge(rev_agg[["order_id", "is_bad"]], on="order_id", how="left")
        .dropna(subset=["product_weight_g"])
        .copy()
    )
    ip["weight_kg"] = ip["product_weight_g"] / 1000.0
    band_labels = ["<=0.5kg 轻小件", "0.5-1.5kg 标准件", "1.5-5kg 中重件", "5-15kg 大件", ">15kg 超重件"]
    ip["weight_band"] = pd.cut(
        ip["weight_kg"],
        bins=[-0.01, 0.5, 1.5, 5.0, 15.0, 1000.0],
        labels=band_labels,
    )
    wt_df = (
        ip.groupby("weight_band", observed=False, as_index=False)
        .agg(
            items=("order_item_id", "count"),
            avg_price_brl=("price", "mean"),
            avg_freight_brl=("freight_value", "mean"),
            freight_sum=("freight_value", "sum"),
            price_sum=("price", "sum"),
            avg_delivery_days=("actual_days", "mean"),
            late_rate_pct=("is_late", lambda s: s.mean() * 100.0),
            bad_review_pct=("is_bad", lambda s: s.mean() * 100.0),
        )
    )
    wt_df["band_order"] = range(1, len(wt_df) + 1)
    wt_df["freight_to_price_pct"] = (wt_df["freight_sum"] / wt_df["price_sum"] * 100.0).round(2)
    wt_df = wt_df[
        [
            "weight_band", "band_order", "items", "avg_price_brl", "avg_freight_brl",
            "freight_to_price_pct", "avg_delivery_days", "late_rate_pct", "bad_review_pct",
        ]
    ].copy()
    wt_df["weight_band"] = wt_df["weight_band"].astype(str)
    for col in ["avg_price_brl", "avg_freight_brl", "avg_delivery_days", "late_rate_pct", "bad_review_pct"]:
        wt_df[col] = wt_df[col].round(2)

    # 4. 跨类目组合篮子分析
    ic = (
        items.merge(prods[["product_id", "product_category_name"]], on="product_id", how="left")
        .merge(trans, on="product_category_name", how="left")
    )
    ic["cat"] = ic["product_category_name_english"].fillna("other")
    ord_cats = ic.groupby("order_id")["cat"].apply(lambda s: sorted(set(s)))
    multi_cat = ord_cats[ord_cats.apply(len) >= 2]
    pair_cnt = Counter()
    for cats in multi_cat:
        for p_pair in combinations(cats, 2):
            pair_cnt[p_pair] += 1
    basket_rows = [
        {"category_a": a, "category_b": b, "co_purchase_orders": cnt}
        for (a, b), cnt in pair_cnt.most_common(15)
    ]
    basket_df = pd.DataFrame(basket_rows)

    return cor_df, state_nodes, struct_df, wt_df, basket_df


def _draw_bezier_arc(ax, p1, p2, color, lw, alpha, curvature=0.22, zorder=2):
    """绘制两点间平滑二次贝塞尔流向弧线。"""
    x1, y1 = p1
    x2, y2 = p2
    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    dx, dy = x2 - x1, y2 - y1
    cx = mx - curvature * dy
    cy = my + curvature * dx
    verts = [(x1, y1), (cx, cy), (x2, y2)]
    codes = [MplPath.MOVETO, MplPath.CURVE3, MplPath.CURVE3]
    patch = PathPatch(MplPath(verts, codes), facecolor="none", edgecolor=color, lw=lw, alpha=alpha, zorder=zorder)
    ax.add_patch(patch)


def plot_brazil_logistics_corridors(cor_df: pd.DataFrame, state_nodes: pd.DataFrame) -> None:
    """绘制 fig11：巴西 27 州空间物流走廊地图与高危跨州干线排行。"""
    apply_editorial_rcparams()
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(15.6, 6.5), gridspec_kw={"width_ratios": [1.05, 1.05], "wspace": 0.24}
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.05, right=0.96, top=0.76, bottom=0.16)

    # 左图：巴西 27 州空间物流网络与高逾期弧线
    ax1.set_xlim(-73, -32)
    ax1.set_ylim(-33, 5)
    clean_axis(ax1, hide_left=False, hide_bottom=False, grid_axis="")
    ax1.grid(True, linestyle=":", linewidth=0.6, color=GRAY_LIGHT, zorder=0)
    ax1.set_aspect("equal", adjustable="box")

    # 绘制 SP 发货枢纽到主要收货州的贝塞尔走廊流线
    sp_xy = (-46.633, -23.551)
    arc_targets = [
        ("RJ", HERO_RED, 3.2, 0.90, -0.35),
        ("BA", HERO_RED, 2.2, 0.72, 0.16),
        ("CE", HERO_RED, 2.0, 0.72, 0.14),
        ("PA", HERO_RED, 1.8, 0.65, 0.12),
        ("ES", AMBER, 1.8, 0.72, -0.22),
        ("SC", HERO_BLUE, 1.7, 0.58, -0.18),
        ("RS", HERO_GREEN, 1.6, 0.52, -0.18),
        ("MG", HERO_GREEN, 2.0, 0.50, 0.18),
    ]
    for st, col, lw, alp, curv in arc_targets:
        c_lat, c_lng = STATE_COORDS[st]
        _draw_bezier_arc(ax1, sp_xy, (c_lng, c_lat), col, lw, alp, curvature=curv, zorder=2)

    sizes = np.sqrt(state_nodes["orders"].values) * 4.2 + 30
    sc = ax1.scatter(
        state_nodes["lng"],
        state_nodes["lat"],
        s=sizes,
        c=state_nodes["late_rate_pct"],
        cmap="RdYlBu_r",
        vmin=4,
        vmax=20,
        edgecolors="white",
        linewidths=1.0,
        alpha=0.92,
        zorder=4,
    )
    cbar = fig.colorbar(sc, ax=ax1, fraction=0.036, pad=0.03, shrink=0.72)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(length=0, labelsize=8.2, colors=TEXT_SUB)
    cbar.set_label("州级签收逾期率 (%)", fontsize=8.8, color=TEXT_SUB)

    # 仅标注代表性大州与枢纽州，避免标签与气泡或提示框碰撞
    label_offsets = {
        "SP": (-4.8, 0.2, "SP 枢纽\n(5.9%逾期)"),
        "RJ": (2.2, -1.3, "RJ (13.5%)"),
        "MG": (-1.5, 1.8, "MG"),
        "RS": (-2.4, -1.4, "RS"),
        "SC": (1.8, -0.7, "SC"),
        "BA": (-2.4, 0.5, "BA (13.5%)"),
        "CE": (1.6, 1.4, "CE (15.0%)"),
        "MA": (-1.9, 1.6, "MA (19.7%)"),
        "PA": (-1.6, 1.2, "PA"),
        "AM": (-0.2, 1.8, "AM"),
        "DF": (-2.2, 1.2, "DF"),
    }
    for st, (dx, dy, txt) in label_offsets.items():
        lat_s, lng_s = STATE_COORDS[st]
        is_warn = st in ("RJ", "BA", "CE", "MA")
        ax1.text(
            lng_s + dx,
            lat_s + dy,
            txt,
            fontsize=8.0,
            fontweight="bold" if is_warn or st == "SP" else "normal",
            color=HERO_RED if is_warn else INK,
            ha="center",
            va="center",
            zorder=5,
        )

    ax1.text(
        -71.5, -24.5,
        "核心发现：SP -> RJ 仅 361km\n逾期率高达 15.5%，高于\nSP -> RS (852km / 7.6%)",
        ha="left", va="center", fontsize=8.2, color=INK,
        bbox=dict(boxstyle="round,pad=0.38", facecolor=PAPER_BG, edgecolor=HERO_RED, linewidth=1.0),
        zorder=6,
    )
    ax1.set_xlabel("经度 (Longitude)", fontsize=9.2, color=TEXT_SUB, labelpad=6)
    ax1.set_ylabel("纬度 (Latitude)", fontsize=9.2, color=TEXT_SUB, labelpad=6)
    style_panel_title(ax1, "巴西 27 州物流空间枢纽与主要风险干线", pad=12)

    # 右图：重点走廊（orders >= 600）逾期率 TOP 8 + 基准走廊对比
    big_cor = cor_df[cor_df["orders"] >= 600].copy()
    top_risk = big_cor.sort_values("late_rate_pct", ascending=False).head(8)
    bench = big_cor[big_cor["corridor"].isin(["RJ->SP", "SP->RS", "RJ->RJ"])]
    plot_cor = pd.concat([top_risk, bench]).drop_duplicates("corridor").sort_values("late_rate_pct", ascending=True).reset_index(drop=True)

    y = np.arange(len(plot_cor))
    ax2.set_xlim(0, 22.8)
    ax2.set_ylim(-0.65, len(plot_cor) - 0.35)
    clean_axis(ax2, hide_left=True, hide_bottom=False, grid_axis="x")

    for idx, row in plot_cor.iterrows():
        rate = float(row["late_rate_pct"])
        if row["corridor"] == "SP->RJ":
            col = HERO_RED
        elif rate >= 11.0:
            col = "#D57A56"
        elif row["corridor"] in ("RJ->SP", "RJ->RJ", "SP->RS"):
            col = HERO_GREEN
        else:
            col = HERO_BLUE
        draw_rounded_hbar(ax2, 0, idx, rate, 0.56, col, radius_in=0.04, zorder=3)
        ax2.text(
            rate + 0.30, idx,
            f"{rate:.1f}%  |  {int(row['corridor_km']):,}km  |  差评 {row['bad_review_pct']:.1f}%",
            va="center", ha="left", fontsize=8.4,
            fontweight="bold" if row["corridor"] == "SP->RJ" else "normal",
            color=HERO_RED if row["corridor"] == "SP->RJ" else INK,
        )

    ylabels = [f"{r['corridor']} ({int(r['orders']):,}单)" for _, r in plot_cor.iterrows()]
    ax2.set_yticks(y)
    ax2.set_yticklabels(ylabels, fontsize=9.1, color=INK)
    ax2.set_xlabel("走廊签收逾期率 (%) 与 Haversine 直线距离", fontsize=9.4, color=TEXT_SUB, labelpad=8)
    style_panel_title(ax2, "大流量州际干线逾期率与逆向基准对比（单量≥600）", pad=12)

    add_clean_header(
        fig,
        "SP 至 RJ 短途干线出现 15.5% 高逾期；拥堵瓶颈大于物理距离效应",
        "SP->RJ（361 km，8,158 单）逾期率高达 15.5% 且差评率 20.1%，显著高于长途 SP->RS（852 km，7.6% 逾期）",
        accent_color=HERO_RED,
    )
    add_clean_footer(
        fig,
        "数据口径：96,470 笔已签收订单结合巴西 27 州经纬度核算 Haversine 球面距离；节点面积反映收货单量规模",
    )
    fig.savefig(ASSETS_DIR / "fig11_brazil_logistics_corridors.png", dpi=300, facecolor=PAPER_BG)
    plt.close(fig)


def plot_split_order_and_weight_risk(struct_df: pd.DataFrame, wt_df: pd.DataFrame) -> None:
    """绘制 fig12：跨卖家拆单口碑塌方与商品重量分档运费经济学。"""
    apply_editorial_rcparams()
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(15.4, 6.2), gridspec_kw={"width_ratios": [1.0, 1.12], "wspace": 0.25}
    )
    fig.patch.set_facecolor(PAPER_BG)
    fig.subplots_adjust(left=0.07, right=0.93, top=0.76, bottom=0.16)

    # 左图：订单拆包结构（逾期率 vs 差评率分组柱图）
    order_seq = ["单件订单 (1件)", "多件同卖家 (>=2件/1卖家)", "跨卖家拆单 (>=2卖家)"]
    s_plot = struct_df.set_index("order_structure").loc[order_seq].reset_index()
    x = np.arange(len(s_plot))
    ax1.set_xlim(-0.6, len(s_plot) - 0.4)
    ax1.set_ylim(0, 58)
    clean_axis(ax1, hide_left=True, hide_bottom=False, grid_axis="y")

    for i, row in s_plot.iterrows():
        late_v = float(row["late_rate_pct"])
        bad_v = float(row["bad_review_pct"])
        draw_rounded_vbar(ax1, i - 0.17, 0, 0.28, late_v, HERO_BLUE, radius_in=0.04, zorder=3)
        bad_col = HERO_RED if i == 2 else AMBER
        draw_rounded_vbar(ax1, i + 0.17, 0, 0.28, bad_v, bad_col, radius_in=0.04, zorder=3)

        ax1.text(i - 0.17, late_v + 1.0, f"{late_v:.1f}%", ha="center", va="bottom",
                 fontsize=9.0, fontweight="bold", color=HERO_BLUE)
        ax1.text(i + 0.17, bad_v + 1.0, f"{bad_v:.1f}%", ha="center", va="bottom",
                 fontsize=9.2, fontweight="bold", color=bad_col)

    xlabels = [
        f"单件订单\n({int(s_plot.loc[0, 'orders']):,}单 | {s_plot.loc[0, 'avg_review_score']:.2f}星)",
        f"多件同卖家\n({int(s_plot.loc[1, 'orders']):,}单 | {s_plot.loc[1, 'avg_review_score']:.2f}星)",
        f"跨卖家拆单\n({int(s_plot.loc[2, 'orders']):,}单 | {s_plot.loc[2, 'avg_review_score']:.2f}星)",
    ]
    ax1.set_xticks(x)
    ax1.set_xticklabels(xlabels, fontsize=9.2, color=INK)
    ax1.set_ylabel("比率 (%)", fontsize=9.8, color=TEXT_SUB, labelpad=6)

    ax1.text(
        0.95, 49.5,
        "浅青蓝：签收逾期率   |   暖铜红：1–2 星差评率\n跨卖家拆单仅 1.4% 逾期却触发 47.3% 差评\n源于首个包裹签收即邀评导致体验错位",
        ha="center", va="center", fontsize=8.4, color=INK,
        bbox=dict(boxstyle="round,pad=0.40", facecolor=HERO_RED_SOFT, edgecolor=HERO_RED, linewidth=1.0),
        zorder=5,
    )
    style_panel_title(ax1, "跨卖家拆单引发“低逾期、高差评”异常反差", pad=12)

    # 右图：商品物理重量分档（下半区：运费占比柱图；上半区：差评率折线双轴，彻底避免标注交叉）
    w_x = np.arange(len(wt_df))
    ax2.set_xlim(-0.55, len(wt_df) - 0.45)
    ax2.set_ylim(0, 42)
    clean_axis(ax2, hide_left=True, hide_bottom=False, grid_axis="y")
    ax2.set_yticks([0, 10, 20, 30, 40])
    ax2.set_yticklabels(["0%", "10%", "20%", "30%", "40%"], fontsize=9.0, color=TEXT_SUB)

    for i, row in wt_df.iterrows():
        fp = float(row["freight_to_price_pct"])
        col = AMBER if i == 0 else "#C8D5D3"
        draw_rounded_vbar(ax2, i, 0, 0.50, fp, col, radius_in=0.045, zorder=2)
        ax2.text(
            i, fp / 2.0, f"运费比\n{fp:.1f}%\n({row['avg_freight_brl']:.0f} R$)",
            ha="center", va="center", fontsize=8.3,
            fontweight="bold" if i in (0, 4) else "normal",
            color="white" if i == 0 else INK,
            zorder=3,
        )

    ax2.set_xticks(w_x)
    ax2.set_xticklabels(
        ["<=0.5kg\n轻小件", "0.5-1.5kg\n标准件", "1.5-5kg\n中重件", "5-15kg\n大件", ">15kg\n超重件"],
        fontsize=9.1, color=INK,
    )
    ax2.set_ylabel("件均运费 / 商品价格占比 (%)", fontsize=9.5, color=TEXT_SUB, labelpad=6)

    ax2_r = ax2.twinx()
    ax2_r.set_ylim(1.0, 22.5)
    ax2_r.spines["top"].set_visible(False)
    ax2_r.spines["left"].set_visible(False)
    ax2_r.spines["bottom"].set_visible(False)
    ax2_r.spines["right"].set_color(GRAY_LIGHT)
    ax2_r.tick_params(axis="y", length=0, pad=6)
    ax2_r.set_yticks([5, 10, 15, 20])
    ax2_r.set_yticklabels(["5%", "10%", "15%", "20%"], fontsize=9.0, color=HERO_RED)
    ax2_r.set_ylabel("1–2 星差评率 (%)", fontsize=9.5, color=HERO_RED, labelpad=6)

    ax2_r.plot(w_x, wt_df["bad_review_pct"], color=HERO_RED, linewidth=2.6, zorder=4)
    for i, bval in enumerate(wt_df["bad_review_pct"]):
        draw_hero_dot(ax2_r, w_x[i], bval, HERO_RED, size=68, zorder=5)
        ax2_r.text(
            w_x[i], bval + 0.85, f"差评 {bval:.1f}%",
            ha="center", va="bottom", fontsize=8.7, fontweight="bold", color=HERO_RED,
            zorder=6,
        )
    style_panel_title(ax2, "物理重量两极挤压：轻小件运费比高，超重件差评率高", pad=12)

    add_clean_header(
        fig,
        "拆包订单触发 47.3% 高差评；重量两端承压制约履约体验",
        "跨卖家拆单因未整单签收即弹窗评价导致均分跌至 2.85 星；<=0.5kg 运费占货值近两成，>15kg 差评达 18.9%",
        accent_color=AMBER,
    )
    add_clean_footer(
        fig,
        "数据口径：左图按 96,470 笔已签收订单拆包结构归并；右图统计 110,163 件带完整重量档案的已签收商品明细",
    )
    fig.savefig(ASSETS_DIR / "fig12_split_order_and_weight_risk.png", dpi=300, facecolor=PAPER_BG)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    cor_df, state_nodes, struct_df, wt_df, basket_df = compute_geospatial_and_structure()
    cor_df.to_csv(OUT_DIR / "bi_logistics_corridors.csv", index=False, encoding="utf-8-sig")
    struct_df.to_csv(OUT_DIR / "bi_order_structure_risk.csv", index=False, encoding="utf-8-sig")
    wt_df.to_csv(OUT_DIR / "bi_product_weight_sla.csv", index=False, encoding="utf-8-sig")
    basket_df.to_csv(OUT_DIR / "cross_category_baskets.csv", index=False, encoding="utf-8-sig")

    if XLSX_PATH.exists():
        with pd.ExcelWriter(XLSX_PATH, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
            cor_df.to_excel(writer, sheet_name="bi_logistics_corridors", index=False)
            struct_df.to_excel(writer, sheet_name="bi_order_structure_risk", index=False)
            wt_df.to_excel(writer, sheet_name="bi_product_weight_sla", index=False)
        print(f"[同步] 已写入走廊/拆单/重量分档 3 张表至 {XLSX_PATH}")

    plot_brazil_logistics_corridors(cor_df, state_nodes)
    plot_split_order_and_weight_risk(struct_df, wt_df)
    print("[完成] fig11_brazil_logistics_corridors.png 与 fig12_split_order_and_weight_risk.png 已生成")
    split_row = struct_df[struct_df["order_structure"] == "跨卖家拆单 (>=2卖家)"].iloc[0]
    print(f"       跨卖家拆单：orders={int(split_row['orders'])}, late={split_row['late_rate_pct']}%, bad_review={split_row['bad_review_pct']}%, score={split_row['avg_review_score']}")


if __name__ == "__main__":
    main()
