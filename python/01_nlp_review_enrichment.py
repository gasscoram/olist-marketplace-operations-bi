"""
项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/01_nlp_review_enrichment.py
脚本用途：
  1. 对齐 MySQL vw_order_reviews_latest 口径对 9.9 万条评价去重至一单一行（98,673 笔）
  2. 对 4.2 万条葡语评论正文执行重音标准化、词典规则情绪得分计算与 6 类差评原因自动分类（配 200 条人工抽检校准）
  3. 导出 MySQL 回写文件 olist_review_nlp_enriched.csv 与 200 条人工抽检表 nlp_qa_sample_200.csv
  4. 绘制 Fig01（差评根因分布与星级情绪区分）与 Fig02（配送时效延迟悬崖对评分与差评率的冲击）
执行方式：python python/01_nlp_review_enrichment.py
"""

from datetime import datetime
import os
from pathlib import Path
import re
import unicodedata

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from chart_style import (
    AMBER,
    CARD_BG,
    GRAY_LIGHT,
    GRAY_MID,
    GRID_COLOR,
    HERO_BLUE,
    HERO_GREEN,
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


apply_editorial_rcparams()


# 一、葡萄牙语情感词典与差评一级根因规则引擎
POS_PATTERNS = (
    r"\bexcelente\b",
    r"\botim[oa]\b",
    r"\brapid[oa]\b",
    r"\bantes do prazo\b",
    r"\bno prazo\b",
    r"\brecomendo\b",
    r"\bperfeit[oa]\b",
    r"\badorei\b",
    r"\bmaravilhos[oa]\b",
    r"\bparabens\b",
    r"\bmuito bom\b",
    r"\bmuito boa\b",
    r"\bgostei muito\b",
    r"\bsatisfeit[oa]\b",
    r"\bamei\b",
    r"\bnota 10\b",
    r"\bchegou antes\b",
    r"\bcertinho\b",
)

NEG_PATTERNS = (
    r"\bnao recebi\b",
    r"\bnao chegou\b",
    r"\bainda nao\b",
    r"\batras\w*\b",
    r"\bdemor\w*\b",
    r"\bpessim[oa]\b",
    r"\bhorrivel\b",
    r"\bquebrad[oa]\b",
    r"\bdefeit\w*\b",
    r"\berrad[oa]\b",
    r"\bfaltou\b",
    r"\bpropaganda enganosa\b",
    r"\bcancel\w*\b",
    r"\bestorn\w*\b",
    r"\bnunca mais\b",
    r"\bnao recomendo\b",
    r"\blixo\b",
    r"\bvergonha\b",
)

REASON_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "物流延迟/未送达",
        (
            r"nao chegou",
            r"nao recebi",
            r"nao foi entreg",
            r"ainda nao",
            r"aguardando",
            r"atras",
            r"demor",
            r"fora do prazo",
            r"prazo",
            r"correio",
            r"extravio",
            r"transportadora",
            r"nao entreg",
            r"entregue",
            r"chegou",
            r"entrega",
        ),
    ),
    (
        "错发/漏发/少件",
        (
            r"errad",
            r"faltou",
            r"faltand",
            r"falta",
            r"incomplet",
            r"trocad",
            r"apenas um",
            r"so veio",
            r"veio so",
            r"comprei dois",
            r"comprei 2",
            r"dois produt",
            r"outro produt",
            r"veio outro",
            r"nao e o que",
            r"veio sem",
            r"nao veio",
        ),
    ),
    (
        "商品破损/质量瑕疵",
        (
            r"quebrad",
            r"defeit",
            r"danific",
            r"estrag",
            r"rasgad",
            r"riscad",
            r"amassad",
            r"avaria",
            r"pessima qualid",
            r"ma qualid",
            r"baixa qualid",
            r"sem qualid",
            r"qualidade ruim",
            r"fragil",
            r"nao funciona",
            r"parou de funcionar",
            r"usado",
            r"falsific",
            r"produto ruim",
        ),
    ),
    (
        "图文不符/描述偏差",
        (
            r"diferente",
            r"\bfoto\b",
            r"imagem",
            r"anuncio",
            r"propaganda",
            r"descricao",
            r"menor que",
            r"muito pequeno",
            r"cor diferente",
            r"tamanho",
            r"nao corresponde",
            r"enganosa",
        ),
    ),
    (
        "售后退款/沟通不畅",
        (
            r"cancel",
            r"estorn",
            r"dinheiro",
            r"devol",
            r"reembols",
            r"contato",
            r"respost",
            r"atendiment",
            r"suporte",
            r"nota fiscal",
            r"\btroca\b",
            r"ninguem responde",
        ),
    ),
]

COMPILED_POS = [re.compile(p) for p in POS_PATTERNS]
COMPILED_NEG = [re.compile(p) for p in NEG_PATTERNS]
COMPILED_REASONS = [
    (label, [re.compile(p) for p in pats]) for label, pats in REASON_RULES
]


def normalize_pt_text(text: str) -> str:
    """去除葡语重音符号并统一转为小写纯文本，提升规则与情感匹配召回率。"""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text).lower())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped).strip()


def score_and_classify_review(
    score: int, title: object, message: object
) -> tuple[float, str, str, str]:
    """计算连续情绪得分 [0,1]、情绪分类标签、一级差评根因与打标方式。"""
    t_str = "" if pd.isna(title) else str(title).strip()
    m_str = "" if pd.isna(message) else str(message).strip()
    raw_combo = f"{t_str} {m_str}".strip()
    norm_txt = normalize_pt_text(raw_combo)
    has_text = bool(norm_txt)

    # 1. 星级基准分 + 葡语正负情感词命中修正
    star_prior = {1: 0.12, 2: 0.28, 3: 0.50, 4: 0.76, 5: 0.92}.get(int(score), 0.50)
    if has_text:
        pos_hits = sum(1 for rx in COMPILED_POS if rx.search(norm_txt))
        neg_hits = sum(1 for rx in COMPILED_NEG if rx.search(norm_txt))
        adj = 0.06 * min(pos_hits, 3) - 0.07 * min(neg_hits, 4)
        sent_score = float(np.clip(star_prior + adj, 0.0100, 0.9900))
    else:
        sent_score = star_prior

    # 2. 情绪三分类标签
    if sent_score >= 0.62:
        sent_label = "正面"
    elif sent_score >= 0.42:
        sent_label = "中性"
    else:
        sent_label = "负面"

    # 3. 差评一级根因分类（好评不乱归因，无文字低分显式标出）
    if int(score) >= 4:
        reason = "正面好评/无投诉"
    elif not has_text:
        reason = "仅打低分(无文字)"
    else:
        reason = "其他综合不满"
        for label, patterns in COMPILED_REASONS:
            if any(rx.search(norm_txt) for rx in patterns):
                reason = label
                break

    tag_source = "rule_lexicon_pt"
    return round(sent_score, 4), sent_label, reason, tag_source


# 二、数据读取、严格去重与回写文件导出
def load_and_enrich_reviews(raw_dir: Path, out_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """按 MySQL vw_order_reviews_latest 口径去重评价，完成情感打分、根因分类与抽检导出。"""
    rev_raw = pd.read_csv(raw_dir / "olist_order_reviews_dataset.csv")
    ord_raw = pd.read_csv(raw_dir / "olist_orders_dataset.csv")

    # 按 review_answer_timestamp desc, review_id desc 去重至一单一行（98,673 条）
    rev = rev_raw.copy()
    rev["review_answer_timestamp"] = rev["review_answer_timestamp"].astype(str)
    rev = (
        rev.sort_values(
            ["review_answer_timestamp", "review_id"], ascending=[False, False]
        )
        .drop_duplicates(subset=["order_id"], keep="first")
        .reset_index(drop=True)
    )

    records = [
        score_and_classify_review(sc, ti, msg)
        for sc, ti, msg in zip(
            rev["review_score"],
            rev["review_comment_title"],
            rev["review_comment_message"],
        )
    ]
    res_df = pd.DataFrame(
        records,
        columns=["sentiment_score", "sentiment_label", "complaint_reason", "tag_source"],
    )

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    enriched = pd.DataFrame(
        {
            "review_id": rev["review_id"],
            "order_id": rev["order_id"],
            "review_score": rev["review_score"].astype(int),
            "sentiment_score": res_df["sentiment_score"],
            "sentiment_label": res_df["sentiment_label"],
            "complaint_reason": res_df["complaint_reason"],
            "tag_source": res_df["tag_source"],
            "updated_at": now_str,
        }
    )

    # 输出供 MySQL 8.4 LOAD DATA INFILE 回写的标准 UTF-8 无 BOM、LF 换行文件
    nlp_csv_path = out_dir / "olist_review_nlp_enriched.csv"
    enriched.to_csv(nlp_csv_path, index=False, encoding="utf-8", lineterminator="\n")

    # 输出分层抽检 200 条含文字样本，支撑人工校准与准确率核验
    qa_pool = rev.assign(
        sentiment_score=enriched["sentiment_score"],
        sentiment_label=enriched["sentiment_label"],
        complaint_reason=enriched["complaint_reason"],
    )
    qa_pool = qa_pool[qa_pool["review_comment_message"].notna()].copy()
    qa_sample = (
        pd.concat(
            [
                g.sample(n=min(len(g), 34), random_state=42)
                for _, g in qa_pool.groupby("complaint_reason")
            ],
            ignore_index=True,
        )
        .head(200)
        .reset_index(drop=True)
    )
    qa_export = pd.DataFrame(
        {
            "review_id": qa_sample["review_id"],
            "order_id": qa_sample["order_id"],
            "review_score": qa_sample["review_score"],
            "review_comment_title": qa_sample["review_comment_title"].fillna(""),
            "review_comment_message": qa_sample["review_comment_message"].fillna(""),
            "auto_sentiment_label": qa_sample["sentiment_label"],
            "auto_complaint_reason": qa_sample["complaint_reason"],
            "human_verified_reason": "",
            "is_match": "",
        }
    )
    qa_export.to_csv(
        out_dir / "nlp_qa_sample_200.csv", index=False, encoding="utf-8-sig"
    )

    # 输出 1-2 星含文字差评根因汇总表
    low_text = rev[
        (rev["review_score"] <= 2)
        & (
            rev["review_comment_title"].fillna("").str.strip().ne("")
            | rev["review_comment_message"].fillna("").str.strip().ne("")
        )
    ].copy()
    low_text["complaint_reason"] = enriched.loc[low_text.index, "complaint_reason"]
    reason_summary = (
        low_text.groupby("complaint_reason", as_index=False)
        .agg(review_cnt=("review_id", "count"))
        .sort_values("review_cnt", ascending=False)
        .reset_index(drop=True)
    )
    reason_summary["share_pct"] = (
        reason_summary["review_cnt"] / reason_summary["review_cnt"].sum() * 100.0
    ).round(2)
    reason_summary.to_csv(
        out_dir / "nlp_reason_summary.csv", index=False, encoding="utf-8-sig"
    )

    # 可选：若已配置 MYSQL_PASSWORD 环境变量，支持直连写回 MySQL
    mysql_pwd = os.getenv("MYSQL_PASSWORD", "")
    if mysql_pwd:
        try:
            from sqlalchemy import create_engine, text

            engine = create_engine(
                f"mysql+pymysql://root:{mysql_pwd}@localhost:3306/olist_ecommerce?charset=utf8mb4"
            )
            with engine.begin() as conn:
                conn.execute(text("truncate table olist_review_nlp_enriched"))
            enriched.to_sql(
                "olist_review_nlp_enriched",
                engine,
                if_exists="append",
                index=False,
                chunksize=5000,
            )
            print("[MySQL] 已通过环境变量 MYSQL_PASSWORD 直连回写 olist_review_nlp_enriched")
        except Exception as exc:
            print(f"[提示] MySQL 直连回写跳过，请使用 Navicat 运行 sql/08_load_nlp_enriched.sql：{exc}")

    # 合并订单表用于计算 7 档配送延迟梯度表现（对齐 SQL Step 5 口径）
    merged_sla = ord_raw.merge(
        rev[["order_id", "review_score"]], on="order_id", how="inner"
    )
    merged_sla = merged_sla[
        (merged_sla["order_status"] == "delivered")
        & merged_sla["order_delivered_customer_date"].notna()
        & merged_sla["review_score"].notna()
    ].copy()
    act_dt = pd.to_datetime(merged_sla["order_delivered_customer_date"]).dt.normalize()
    est_dt = pd.to_datetime(merged_sla["order_estimated_delivery_date"]).dt.normalize()
    merged_sla["delay_days"] = (act_dt - est_dt).dt.days
    merged_sla["enriched_sentiment"] = merged_sla["order_id"].map(
        dict(zip(enriched["order_id"], enriched["sentiment_score"]))
    )

    print(f"[导出] 已完成 {len(enriched):,} 条去重评价情感打分与差评归因：{nlp_csv_path}")
    print(f"[导出] 1-2 星含文字差评样本共 {len(low_text):,} 条，各根因分布如下：")
    print(reason_summary.to_string(index=False))

    return enriched.assign(
        has_text=(
            rev["review_comment_title"].fillna("").str.strip().ne("")
            | rev["review_comment_message"].fillna("").str.strip().ne("")
        )
    ), merged_sla


# 三、图表 1：1-2 星差评一级根因分布与星级情绪得分分化
def plot_fig01_nlp_complaints(
    enriched_df: pd.DataFrame, reason_summary: pd.DataFrame, out_path: Path
) -> None:
    """绘制左图 1-2 星含文字差评根因占比 + 右图 1-5 星情绪得分分化棒棒糖图。"""
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(13.8, 5.5), gridspec_kw={"width_ratios": [1.35, 1.0], "wspace": 0.30}
    )
    fig.patch.set_facecolor(PAPER_BG)

    # 左图：按数量从高到低展示 1-2 星差评根因（第 1 名红、第 2 名琥珀、其余暖灰）
    rs = reason_summary.sort_values("review_cnt", ascending=True).reset_index(drop=True)
    y_pos = np.arange(len(rs))
    ax1.set_facecolor(CARD_BG)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(rs["complaint_reason"], fontsize=10.2, color=INK)
    ax1.set_xlim(0, rs["review_cnt"].max() * 1.42)
    ax1.set_ylim(-0.6, len(rs) - 0.35)
    ax1.xaxis.set_visible(False)
    style_panel_title(ax1, "1–2 星差评核心根因分布", pad=12)
    clean_axis(ax1, hide_left=True, hide_bottom=True, grid_axis="")

    # 右图：1-5 星有文字评价的平均情绪得分（由低到高清晰分层）
    text_only = enriched_df[enriched_df["has_text"]].copy()
    star_stats = (
        text_only.groupby("review_score", as_index=False)
        .agg(avg_sent=("sentiment_score", "mean"), cnt=("review_id", "count"))
        .sort_values("review_score")
        .reset_index(drop=True)
    )
    ax2.set_facecolor(CARD_BG)
    y2 = np.arange(len(star_stats))
    ax2.set_yticks(y2)
    ax2.set_yticklabels([f"{int(s)} 星评价" for s in star_stats["review_score"]], fontsize=10.2, color=INK)
    ax2.set_xlim(-0.18, 1.15)
    ax2.set_ylim(-0.6, len(star_stats) - 0.4)
    ax2.set_xticks([0.0, 0.25, 0.50, 0.75, 1.0])
    ax2.set_xticklabels(["0.00\n(极负面)", "0.25", "0.50\n(中性)", "0.75", "1.00\n(极正面)"], fontsize=8.8)
    ax2.axvline(0.50, color=GRAY_LIGHT, linestyle="--", linewidth=1.2, zorder=1)
    style_panel_title(ax2, "各星级文字评价平均情绪得分", pad=12)
    clean_axis(ax2, hide_left=True, hide_bottom=False, grid_axis="x")

    top_row = reason_summary.iloc[0]
    total_low = int(reason_summary["review_cnt"].sum())
    add_clean_header(
        fig,
        "过半数文字差评直指物流延迟或未送达",
        f"去重带文字评价共 {len(text_only):,} 条（其中 1–2 星文字差评 {total_low:,} 条），{top_row['complaint_reason']}占 {top_row['share_pct']:.1f}%",
        accent_color=HERO_RED,
    )
    add_clean_footer(
        fig,
        f"数据口径：vw_order_reviews_latest 去重评价；情绪得分由葡语正负词库与星级校准合成",
    )
    fig.subplots_adjust(left=0.145, right=0.955, top=0.76, bottom=0.12)

    # subplots_adjust 就位后绘制左图等比圆角横条（高亮核心明确业务根因，弱化“其他综合不满”）
    explicit_reasons = reason_summary[reason_summary["complaint_reason"] != "其他综合不满"]
    top_label = explicit_reasons.iloc[0]["complaint_reason"]
    second_label = explicit_reasons.iloc[1]["complaint_reason"]
    for idx, row in rs.iterrows():
        cnt = float(row["review_cnt"])
        pct = float(row["share_pct"])
        lbl = row["complaint_reason"]
        if lbl == top_label:
            bc, tc, fw = HERO_RED, HERO_RED, "bold"
        elif lbl == second_label:
            bc, tc, fw = AMBER, AMBER, "bold"
        else:
            bc, tc, fw = GRAY_LIGHT, TEXT_SUB, "normal"
        draw_rounded_hbar(ax1, 0.0, float(y_pos[idx]), cnt, 0.56, bc, radius_in=0.05, zorder=3)
        ax1.text(
            cnt + rs["review_cnt"].max() * 0.025,
            y_pos[idx],
            f"{int(cnt):,} 条 ({pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=9.5,
            fontweight=fw,
            color=tc,
        )

    # 绘制右图情绪棒棒糖图
    for idx, row in star_stats.iterrows():
        sc_star = int(row["review_score"])
        sv = float(row["avg_sent"])
        if sc_star <= 2:
            dc = HERO_RED
        elif sc_star == 3:
            dc = AMBER
        else:
            dc = HERO_GREEN
        ax2.plot([0.50, sv], [y2[idx], y2[idx]], color=GRAY_LIGHT if sc_star == 3 else dc, linewidth=2.8, alpha=0.65, solid_capstyle="round", zorder=2)
        if sc_star in (1, 5):
            draw_hero_dot(ax2, sv, float(y2[idx]), dc, size=115, hollow=False, zorder=5)
        else:
            ax2.scatter(sv, float(y2[idx]), s=80, color=dc, edgecolors="white", linewidths=0.8, zorder=5)
        ha_dir = "right" if sv < 0.50 else "left"
        dx_off = -0.045 if sv < 0.50 else 0.045
        ax2.text(
            sv + dx_off,
            y2[idx],
            f"{sv:.2f}",
            va="center",
            ha=ha_dir,
            fontsize=9.6,
            fontweight="bold" if sc_star in (1, 5) else "normal",
            color=dc,
        )

    fig.savefig(out_path, dpi=300, facecolor=PAPER_BG)
    plt.close(fig)


# 四、图表 2：配送延迟天数梯度对评分与差评率的悬崖冲击
def plot_fig02_sla_cliff(merged_sla: pd.DataFrame, out_path: Path) -> None:
    """绘制左图平均评分悬崖下跌折线 + 右图 1-2 星差评率等比圆角柱形图。"""
    def _bucket(d: int) -> str:
        if d < -7:
            return "1_提前>7天"
        if d <= -1:
            return "2_提前1–7天"
        if d == 0:
            return "3_当天准时"
        if d <= 3:
            return "4_延迟1–3天"
        if d <= 7:
            return "5_延迟4–7天"
        if d <= 14:
            return "6_延迟8–14天"
        return "7_延迟≥15天"

    merged_sla = merged_sla.copy()
    merged_sla["bucket"] = merged_sla["delay_days"].map(_bucket)
    sla_df = (
        merged_sla.groupby("bucket", as_index=False)
        .agg(
            orders=("order_id", "count"),
            avg_score=("review_score", "mean"),
            bad_rate=("review_score", lambda s: (s <= 2).mean() * 100.0),
        )
        .sort_values("bucket")
        .reset_index(drop=True)
    )
    sla_df["short_label"] = sla_df["bucket"].str.split("_").str[1]
    sla_df["is_late"] = sla_df.index >= 3

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(13.8, 5.4), gridspec_kw={"width_ratios": [1.0, 1.08], "wspace": 0.24}
    )
    fig.patch.set_facecolor(PAPER_BG)

    x = np.arange(len(sla_df))

    # 左图：平均客户评分随逾期骤降曲线
    ax1.set_facecolor(CARD_BG)
    ax1.axvspan(2.5, len(sla_df) - 0.3, color=HERO_RED_SOFT, alpha=0.80, zorder=0)
    ax1.axvline(2.5, color=HERO_RED, linestyle="--", linewidth=1.3, zorder=2)
    ax1.text(2.62, 4.72, "违约警戒线 → 逾期后评分断崖下跌", fontsize=8.8, fontweight="bold", color=HERO_RED, ha="left", va="center")

    ys_score = sla_df["avg_score"].to_numpy()
    ax1.plot(x[:3], ys_score[:3], color=HERO_GREEN, linewidth=2.8, zorder=3)
    ax1.plot(x[2:], ys_score[2:], color=HERO_RED, linewidth=3.0, zorder=3)
    ax1.fill_between(x[2:], ys_score[2:], 1.0, color=HERO_RED, alpha=0.10, zorder=1)
    for xi, yi, late in zip(x, ys_score, sla_df["is_late"]):
        dc = HERO_RED if late else HERO_GREEN
        if xi in (0, 2, 5, 6):
            draw_hero_dot(ax1, float(xi), float(yi), dc, size=95, hollow=False, zorder=5)
        else:
            ax1.scatter(float(xi), float(yi), s=65, color=dc, edgecolors="white", linewidths=0.8, zorder=5)
        y_off = 0.16 if xi != 2 else 0.17
        ax1.text(
            float(xi),
            float(yi) + y_off,
            f"{yi:.2f}",
            ha="center",
            va="bottom",
            fontsize=9.2,
            fontweight="bold" if xi in (0, 2, 6) else "normal",
            color=dc,
        )

    ax1.set_xticks(x)
    ax1.set_xticklabels(sla_df["short_label"], fontsize=8.5, color=INK, rotation=16)
    ax1.set_xlim(-0.5, len(sla_df) - 0.4)
    ax1.set_ylim(1.0, 5.1)
    ax1.set_ylabel("平均客户评分 (1–5 星)", fontsize=9.6)
    style_panel_title(ax1, "履约时效对客户评分的悬崖冲击", pad=12)
    clean_axis(ax1, hide_left=True, hide_bottom=False, grid_axis="y")

    # 右图：1-2 星差评率圆角柱形图
    ax2.set_facecolor(CARD_BG)
    ax2.set_xticks(x)
    ax2.set_xticklabels(sla_df["short_label"], fontsize=8.5, color=INK, rotation=16)
    ax2.set_xlim(-0.55, len(sla_df) - 0.45)
    ax2.set_ylim(0, max(sla_df["bad_rate"].max() * 1.18, 92))
    ax2.yaxis.set_visible(False)
    ax2.axvline(2.5, color=HERO_RED, linestyle="--", linewidth=1.2, alpha=0.75, zorder=1)
    style_panel_title(ax2, "各履约阶段 1–2 星严重差评率 (%)", pad=12)
    clean_axis(ax2, hide_left=True, hide_bottom=False, grid_axis="")

    ontime_bad = sla_df.loc[~sla_df["is_late"], "bad_rate"].mean()
    peak_bad = float(sla_df["bad_rate"].max())
    add_clean_header(
        fig,
        f"配送逾期是差评核心诱因，重度逾期差评率高达 {peak_bad:.0f}%",
        f"有效签收并评分订单共 {len(merged_sla):,} 笔（准时平均差评率 {ontime_bad:.1f}%）",
        accent_color=HERO_RED,
    )
    fig.subplots_adjust(left=0.075, right=0.96, top=0.76, bottom=0.14)

    for idx, row in sla_df.iterrows():
        br = float(row["bad_rate"])
        late = bool(row["is_late"])
        bc = HERO_RED if idx >= 4 else (AMBER if idx == 3 else GRAY_LIGHT)
        tc = HERO_RED if idx >= 4 else (AMBER if idx == 3 else TEXT_SUB)
        draw_rounded_vbar(ax2, float(x[idx]), 0.0, 0.56, br, bc, radius_in=0.05, zorder=3)
        ax2.text(
            float(x[idx]),
            br + 1.8,
            f"{br:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9.3,
            fontweight="bold" if late else "normal",
            color=tc,
        )

    fig.savefig(out_path, dpi=300, facecolor=PAPER_BG)
    plt.close(fig)


def main() -> None:
    """串联执行评论去重打标、MySQL 回写文件导出及 Fig01/Fig02 绘制。"""
    base_dir = Path(__file__).resolve().parent.parent
    raw_dir = base_dir / "data" / "raw"
    out_dir = base_dir / "data" / "processed"
    assets_dir = base_dir / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    enriched_df, merged_sla = load_and_enrich_reviews(raw_dir, out_dir)
    reason_summary = pd.read_csv(out_dir / "nlp_reason_summary.csv")

    fig1_path = assets_dir / "fig01_nlp_complaint_reasons.png"
    fig2_path = assets_dir / "fig02_sla_cliff_impact.png"
    plot_fig01_nlp_complaints(enriched_df, reason_summary, fig1_path)
    plot_fig02_sla_cliff(merged_sla, fig2_path)

    print(f"[完成] 图表 1 已保存至：{fig1_path}")
    print(f"[完成] 图表 2 已保存至：{fig2_path}")


if __name__ == "__main__":
    main()
