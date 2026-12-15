# -*- coding: utf-8 -*-
"""
项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/run_all.py
脚本用途：一键顺序运行外文 NLP 增强、11 表导出与图表、RFM/Logistic 回归与走廊拆单建模，以及 Power BI 控制塔生成
"""

from pathlib import Path
import subprocess
import sys


SCRIPTS = [
    "01_nlp_review_enrichment.py",
    "02_generate_bi_exports_and_charts.py",
    "04_rfm_freight_bad_review_drivers.py",
    "05_geospatial_corridors_and_split_orders.py",
    "06_eta_quantreg_and_seller_pnl.py",
    "07_build_interactive_web_app.py",
    "03_build_powerbi_pbip.py",
]


def main() -> None:
    py_dir = Path(__file__).resolve().parent
    total = len(SCRIPTS)
    for idx, script in enumerate(SCRIPTS, start=1):
        print(f"\n[{idx}/{total}] 正在执行 {script} ...")
        subprocess.run([sys.executable, str(py_dir / script)], check=True)
    print("\n[全部完成] 项目二全链路分析、13 张控制塔图表、1 页高管简报 PDF、交互式 Web 控制塔与 7 页 Power BI 看板均已重现完毕。")


if __name__ == "__main__":
    main()
