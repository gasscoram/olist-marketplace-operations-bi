"""
项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/chart_style.py
脚本用途：统一本项目全部 300 DPI 中文图表的冰瓷雾灰与深云杉墨绿控制塔配色、华文楷体居中标题、
          光晕焦点点与等比圆角柱条绘制原语
"""

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle


# 一、高端出版级配色系统（冰瓷雾灰底 + 深云杉墨绿 + 港湾青蓝 + 焦糖赤陶）
PAPER_BG = "#F4F7F6"
CARD_BG = "#F4F7F6"
INK = "#102A2C"
TEXT_SUB = "#52696B"
GRAY_LIGHT = "#DCE4E2"
GRAY_MID = "#8EA1A0"
HERO_BLUE = "#16697A"
HERO_BLUE_SOFT = "#E6F1F3"
HERO_GREEN = "#1B8A6B"
HERO_GREEN_SOFT = "#E5F4EF"
HERO_RED = "#C85A32"
HERO_RED_SOFT = "#FBECE6"
AMBER = "#D69A2D"
GRID_COLOR = "#E2E9E7"

FONT_TITLE = "STKaiti"
FONT_SUBTITLE = "STZhongsong"
FONT_BODY = ["DengXian", "Microsoft YaHei", "DejaVu Sans"]


def apply_editorial_rcparams() -> None:
    """配置全局冰瓷雾灰底、典雅华文字体与无边框高清渲染规范。"""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONT_BODY
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["text.parse_math"] = False
    plt.rcParams["figure.dpi"] = 300
    plt.rcParams["figure.facecolor"] = PAPER_BG
    plt.rcParams["axes.facecolor"] = CARD_BG
    plt.rcParams["axes.edgecolor"] = GRAY_LIGHT
    plt.rcParams["axes.linewidth"] = 0.8
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False
    plt.rcParams["text.color"] = INK
    plt.rcParams["axes.labelcolor"] = TEXT_SUB
    plt.rcParams["xtick.color"] = TEXT_SUB
    plt.rcParams["ytick.color"] = INK


def add_clean_header(
    fig: plt.Figure,
    title: str,
    subtitle: str = "",
    accent_color: str = HERO_BLUE,
) -> None:
    """绘制冰瓷森林控台居中纤细饰线、居中楷体主标题与居中仿宋副标题。"""
    fig.add_artist(
        Rectangle(
            (0.420, 0.962),
            0.160,
            0.0018,
            facecolor=GRAY_MID,
            edgecolor="none",
            transform=fig.transFigure,
            clip_on=False,
        )
    )
    fig.add_artist(
        Rectangle(
            (0.478, 0.959),
            0.044,
            0.0065,
            facecolor=accent_color,
            edgecolor="none",
            transform=fig.transFigure,
            clip_on=False,
        )
    )
    fig.text(
        0.50,
        0.900 if subtitle else 0.888,
        title,
        fontfamily=[FONT_TITLE, "DengXian", "Microsoft YaHei", "DejaVu Sans"],
        fontsize=19.2,
        fontweight="normal",
        color=INK,
        ha="center",
        va="bottom",
    )
    if subtitle:
        fig.text(
            0.50,
            0.858,
            subtitle,
            fontfamily=[FONT_SUBTITLE, "DengXian", "Microsoft YaHei", "DejaVu Sans"],
            fontsize=9.8,
            color=TEXT_SUB,
            ha="center",
            va="bottom",
        )


def add_clean_footer(fig: plt.Figure, source: str = "") -> None:
    """绘制底部居中极细分割线与单行精简注脚（为空则跳过绘制）。"""
    if not source:
        return
    fig.add_artist(
        Rectangle(
            (0.14, 0.054),
            0.72,
            0.0012,
            facecolor=GRAY_LIGHT,
            edgecolor="none",
            transform=fig.transFigure,
            clip_on=False,
        )
    )
    fig.text(
        0.50,
        0.020,
        source,
        fontfamily=[FONT_SUBTITLE, "DengXian", "Microsoft YaHei", "DejaVu Sans"],
        fontsize=8.2,
        color=GRAY_MID,
        ha="center",
        va="bottom",
    )


def style_panel_title(ax: plt.Axes, text: str, pad: int = 12) -> None:
    """设置居中、适度艺术感（华文楷体）的子图面板标题。"""
    ax.set_title(
        text,
        loc="center",
        fontfamily=[FONT_TITLE, "DengXian", "Microsoft YaHei", "DejaVu Sans"],
        fontsize=13.8,
        fontweight="normal",
        color=INK,
        pad=pad,
    )


def clean_axis(
    ax: plt.Axes,
    hide_left: bool = True,
    hide_bottom: bool = True,
    grid_axis: str = "",
) -> None:
    """隐藏冗余边框与刻度短线，仅保留克制网格或纯粹留白。"""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(not hide_left)
    ax.spines["bottom"].set_visible(not hide_bottom)
    if not hide_left:
        ax.spines["left"].set_color(GRAY_LIGHT)
    if not hide_bottom:
        ax.spines["bottom"].set_color(GRAY_LIGHT)
    ax.tick_params(axis="both", length=0, pad=6)
    if grid_axis:
        ax.grid(axis=grid_axis, linestyle="-", linewidth=0.7, color=GRID_COLOR)
        ax.set_axisbelow(True)
    else:
        ax.grid(False)


def draw_hero_dot(
    ax: plt.Axes,
    x: float,
    y: float,
    color: str,
    size: float = 105,
    hollow: bool = False,
    zorder: int = 5,
) -> None:
    """在重点数据节点外圈叠加半透明柔和光晕，增强视觉焦点纵深感。"""
    ax.scatter(
        x,
        y,
        s=size * 2.8,
        color=color,
        alpha=0.16,
        edgecolors="none",
        zorder=zorder - 1,
    )
    if hollow:
        ax.scatter(
            x,
            y,
            s=size,
            facecolors=PAPER_BG,
            edgecolors=color,
            linewidths=2.3,
            zorder=zorder,
        )
    else:
        ax.scatter(
            x,
            y,
            s=size,
            color=color,
            edgecolors="white",
            linewidths=0.9,
            zorder=zorder,
        )


def _calc_rounding(ax: plt.Axes, radius_in: float = 0.055) -> tuple[float, float]:
    """根据当前坐标系长宽比换算等比视觉圆角（须在设置 xlim/ylim 与 subplots_adjust 后调用）。"""
    fig_w, fig_h = ax.figure.get_size_inches()
    pos = ax.get_position()
    ax_w = max(pos.width * fig_w, 0.5)
    ax_h = max(pos.height * fig_h, 0.5)
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    dx = max(abs(x1 - x0), 1e-9)
    dy = max(abs(y1 - y0), 1e-9)
    in_per_x = ax_w / dx
    in_per_y = ax_h / dy
    rx = radius_in / in_per_x
    aspect = in_per_y / in_per_x
    return rx, aspect


def draw_rounded_hbar(
    ax: plt.Axes,
    left: float,
    y_center: float,
    width: float,
    height: float,
    color: str,
    radius_in: float = 0.05,
    zorder: int = 3,
) -> None:
    """绘制等比无变形圆角横向条形（先设定 xlim/ylim/subplots_adjust 后调用）。"""
    if width <= 0:
        return
    rx, aspect = _calc_rounding(ax, radius_in=radius_in)
    rx = min(rx, width * 0.45, (height * 0.45) / max(aspect, 1e-6))
    patch = FancyBboxPatch(
        (left, y_center - height / 2.0),
        width,
        height,
        boxstyle=f"round,pad=0,rounding_size={rx}",
        mutation_aspect=aspect,
        facecolor=color,
        edgecolor="none",
        zorder=zorder,
    )
    ax.add_patch(patch)


def draw_rounded_vbar(
    ax: plt.Axes,
    x_center: float,
    bottom: float,
    width: float,
    height: float,
    color: str,
    radius_in: float = 0.06,
    zorder: int = 3,
) -> None:
    """绘制等比无变形圆角纵向柱形（先设定 xlim/ylim/subplots_adjust 后调用）。"""
    if height <= 0:
        return
    rx, aspect = _calc_rounding(ax, radius_in=radius_in)
    rx = min(rx, width * 0.45, (height * 0.45) / max(aspect, 1e-6))
    patch = FancyBboxPatch(
        (x_center - width / 2.0, bottom),
        width,
        height,
        boxstyle=f"round,pad=0,rounding_size={rx}",
        mutation_aspect=aspect,
        facecolor=color,
        edgecolor="none",
        zorder=zorder,
    )
    ax.add_patch(patch)
