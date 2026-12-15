"""
项目二工程完整度、数据保真约束与合规规范自动化测试套件
"""

from pathlib import Path
import json
import py_compile
import re
import unittest

ROOT = Path(__file__).resolve().parent.parent
BANNED_WORDS = ("\u9762\u8bd5", "\u6c42\u804c", "\u5168\u666f", "\u95ed\u73af")


class TestOlistProjectStructureAndCompliance(unittest.TestCase):
    """校验核心目录、脚本编译、合规则与 Power BI 控制塔完整度。"""

    def test_required_files_exist(self) -> None:
        required_paths = [
            "README.md",
            "LICENSE",
            "requirements.txt",
            "docs/01_business_problem.md",
            "docs/02_kpi_dictionary.md",
            "docs/03_business_insights_report.md",
            "docs/04_methodology_and_faq.md",
            "docs/05_executive_project_report.md",
            "docs/index.html",
            "assets/executive_summary.pdf",
            "powerbi/olist_marketplace_bi.pbip",
            "powerbi/POWERBI_BUILD_GUIDE.md",
            "python/run_all.py",
            "python/06_eta_quantreg_and_seller_pnl.py",
            "python/07_build_interactive_web_app.py",
            "sql/01_ddl.sql",
            "sql/10_corridor_split_order_and_product_weight.sql",
            "sql/11_seller_pnl_and_eta_features.sql",
        ]
        for rel in required_paths:
            self.assertTrue((ROOT / rel).exists(), f"缺少必需交付物：{rel}")

    def test_python_scripts_compile(self) -> None:
        for py_file in (ROOT / "python").glob("*.py"):
            py_compile.compile(str(py_file), doraise=True)

    def test_no_banned_words_in_project_files(self) -> None:
        hits = []
        for ext in ("*.md", "*.py", "*.sql", "*.yml", "*.html", "*.tmdl", "*.json"):
            for path in ROOT.rglob(ext):
                if ".git" in path.parts or "__pycache__" in path.parts:
                    continue
                content = path.read_text(encoding="utf-8", errors="ignore")
                for word in BANNED_WORDS:
                    if word in content:
                        hits.append((str(path.relative_to(ROOT)), word))
        self.assertEqual(hits, [], f"发现非规范表述：{hits}")

    def test_markdown_internal_links_resolve(self) -> None:
        md_files = [p for p in sorted(ROOT.rglob("*.md")) if ".git" not in p.parts]
        self.assertGreater(len(md_files), 0)
        for md_path in md_files:
            content = md_path.read_text(encoding="utf-8")
            self.assertNotIn("file://", content, f"{md_path.relative_to(ROOT)} 包含本地 file:// 绝对链接")
            links = re.findall(r"\]\((?!https?://|#|mailto:)([^)]+)\)", content)
            for rel_target in links:
                target = (md_path.parent / rel_target.split("#")[0]).resolve()
                self.assertTrue(target.exists(), f"{md_path.relative_to(ROOT)} 存在失效链接：{rel_target}")

    def test_charts_and_pdf_present(self) -> None:
        pngs = sorted((ROOT / "assets").glob("fig*.png"))
        self.assertEqual(len(pngs), 13, f"期望 13 张控制塔图表，实际为 {len(pngs)}")
        for p in pngs:
            self.assertGreater(p.stat().st_size, 10_000, f"图表体积异常：{p.name}")
        pdf = ROOT / "assets" / "executive_summary.pdf"
        self.assertTrue(pdf.exists())
        self.assertGreater(pdf.stat().st_size, 20_000, "高管简报 PDF 体积异常")

    def test_powerbi_pbip_integrity(self) -> None:
        tables_dir = ROOT / "powerbi/olist_marketplace_bi.SemanticModel/definition/tables"
        tmdl_files = list(tables_dir.glob("*.tmdl"))
        self.assertGreaterEqual(len(tmdl_files), 21, "控制塔语义模型表数量不足 21 张")

        tables = set()
        measure_count = 0
        for tf in tmdl_files:
            txt = tf.read_text(encoding="utf-8")
            m = re.search(r"^table\s+'?([^'\r\n]+)'?", txt, re.M)
            if m:
                tables.add(m.group(1))
            measure_count += len(re.findall(r"^\s*measure\s+", txt, re.M))
        self.assertGreaterEqual(measure_count, 78, f"DAX 度量值数量偏少：{measure_count}")

        pages_dir = ROOT / "powerbi/olist_marketplace_bi.Report/definition/pages"
        pages_meta = json.loads((pages_dir / "pages.json").read_text(encoding="utf-8"))
        self.assertEqual(len(pages_meta["pageOrder"]), 7, "Power BI 控制塔应包含 7 个页面")

        bad_refs = []
        allowed_visuals = {
            "card", "lineChart", "tableEx", "slicer", "pageNavigator", "textbox",
            "clusteredColumnChart", "areaChart", "clusteredBarChart",
            "lineClusteredColumnComboChart", "donutChart", "funnel",
        }
        for vpath in pages_dir.rglob("visual.json"):
            data = json.loads(vpath.read_text(encoding="utf-8"))
            vtype = data["visual"]["visualType"]
            self.assertIn(vtype, allowed_visuals, f"发现非原生视觉对象：{vtype}")
            serialized = json.dumps(data, ensure_ascii=False)
            for ent in re.findall(r'"Entity":\s*"([^"]+)"', serialized):
                if ent not in tables:
                    bad_refs.append((str(vpath.relative_to(ROOT)), ent))
        self.assertEqual(bad_refs, [], f"Power BI 视觉对象引用了不存在的表：{bad_refs}")

    def test_interactive_web_app_and_no_stale_counts(self) -> None:
        html_path = ROOT / "docs" / "index.html"
        html_txt = html_path.read_text(encoding="utf-8")
        self.assertGreater(len(html_txt), 10_000)
        self.assertIn("QuantReg P85", html_txt)
        self.assertIn("raw.githubusercontent.com", html_txt)
        for md_path in sorted(ROOT.rglob("*.md")):
            if ".git" in md_path.parts:
                continue
            txt = md_path.read_text(encoding="utf-8")
            rel = str(md_path.relative_to(ROOT))
            self.assertNotIn("六页", txt, f"{rel} 仍存在过时的页数表述")
            self.assertNotIn("6 页", txt, f"{rel} 仍存在过时的页数表述")
            self.assertIsNone(re.search(r"82\s*(?:项|个)?\s*(?:中文)?\s*DAX", txt), f"{rel} 仍存在过时的 82 DAX 表述")

    def test_powerbi_visual_properties_and_layout(self) -> None:
        tables_dir = ROOT / "powerbi/olist_marketplace_bi.SemanticModel/definition/tables"
        tmdl_props: dict[str, set[str]] = {}
        for tf in tables_dir.glob("*.tmdl"):
            txt = tf.read_text(encoding="utf-8")
            tm = re.search(r"^table\s+'?([^'\r\n]+)'?", txt, re.M)
            if not tm:
                continue
            cols = {a or b for a, b in re.findall(r"^\s*column\s+(?:'([^']+)'|([^\s=]+))", txt, re.M)}
            msrs = {a or b for a, b in re.findall(r"^\s*measure\s+(?:'([^']+)'|([^\s=]+))\s*=", txt, re.M)}
            tmdl_props[tm.group(1)] = cols | msrs

        pages_dir = ROOT / "powerbi/olist_marketplace_bi.Report/definition/pages"
        bad_props = []
        out_of_bounds = []
        overlaps = []
        for pdir in sorted(pages_dir.iterdir()):
            if not pdir.is_dir():
                continue
            pjson = json.loads((pdir / "page.json").read_text(encoding="utf-8"))
            ptitle = pjson.get("displayName", pdir.name)
            rects = []
            for vp in sorted((pdir / "visuals").glob("*/visual.json")):
                vd = json.loads(vp.read_text(encoding="utf-8"))
                pos = vd.get("position", {})
                x, y, w, h = pos.get("x", 0), pos.get("y", 0), pos.get("width", 0), pos.get("height", 0)
                vtype = vd["visual"]["visualType"]
                if x < 0 or y < 0 or x + w > 1921 or y + h > 1081:
                    out_of_bounds.append((ptitle, vp.parent.name, vtype, (x, y, w, h)))
                rects.append((vp.parent.name, vtype, x, y, x + w, y + h))

                def check_props(node: object) -> None:
                    if isinstance(node, dict):
                        expr = node.get("Expression")
                        prop = node.get("Property")
                        if isinstance(expr, dict) and isinstance(expr.get("SourceRef"), dict) and isinstance(prop, str):
                            ent = expr["SourceRef"].get("Entity")
                            if ent not in tmdl_props or prop not in tmdl_props[ent]:
                                bad_props.append((ptitle, vp.parent.name, ent, prop))
                        for val in node.values():
                            check_props(val)
                    elif isinstance(node, list):
                        for item in node:
                            check_props(item)

                check_props(vd)
            for i in range(len(rects)):
                for j in range(i + 1, len(rects)):
                    n1, t1, x1a, y1a, x1b, y1b = rects[i]
                    n2, t2, x2a, y2a, x2b, y2b = rects[j]
                    ix = min(x1b, x2b) - max(x1a, x2a)
                    iy = min(y1b, y2b) - max(y1a, y2a)
                    if ix > 2 and iy > 2:
                        overlaps.append((ptitle, f"{t1}({n1[:6]})", f"{t2}({n2[:6]})", f"{ix:.0f}x{iy:.0f}"))

        self.assertEqual(bad_props, [], f"视觉对象引用了不存在的字段/度量值：{bad_props}")
        self.assertEqual(out_of_bounds, [], f"视觉对象超出 1920x1080 画布：{out_of_bounds}")
        self.assertEqual(overlaps, [], f"同页视觉对象存在几何重叠：{overlaps}")

    def test_no_orphan_tmdl_tables(self) -> None:
        tables_dir = ROOT / "powerbi/olist_marketplace_bi.SemanticModel/definition/tables"
        tables = set()
        for tf in tables_dir.glob("*.tmdl"):
            m = re.search(r"^table\s+'?([^'\r\n]+)'?", tf.read_text(encoding="utf-8"), re.M)
            if m:
                tables.add(m.group(1))

        measures_txt = (tables_dir / "核心指标.tmdl").read_text(encoding="utf-8")
        measure_exprs: dict[str, str] = {}
        for mm in re.finditer(r"^\s*measure\s+(?:'([^']+)'|([^\s=]+))\s*=\s*(.+)$", measures_txt, re.M):
            mname = mm.group(1) or mm.group(2)
            measure_exprs[mname] = mm.group(3)

        pages_dir = ROOT / "powerbi/olist_marketplace_bi.Report/definition/pages"
        active_tables: set[str] = set()
        used_measures: set[str] = set()

        def walk_json(node: object) -> None:
            if isinstance(node, dict):
                ent = node.get("Entity")
                if isinstance(ent, str):
                    active_tables.add(ent)
                expr = node.get("Expression")
                prop = node.get("Property")
                if (
                    isinstance(expr, dict)
                    and isinstance(expr.get("SourceRef"), dict)
                    and expr["SourceRef"].get("Entity") == "核心指标"
                    and isinstance(prop, str)
                ):
                    used_measures.add(prop)
                for val in node.values():
                    walk_json(val)
            elif isinstance(node, list):
                for item in node:
                    walk_json(item)

        for vpath in pages_dir.rglob("visual.json"):
            walk_json(json.loads(vpath.read_text(encoding="utf-8")))

        queue = list(used_measures)
        seen_measures: set[str] = set()
        while queue:
            cur = queue.pop()
            if cur in seen_measures or cur not in measure_exprs:
                continue
            seen_measures.add(cur)
            expr = measure_exprs[cur]
            for tbl in re.findall(r"'([^']+)'\[", expr):
                active_tables.add(tbl)
            for dep_msr in re.findall(r"(?<![\]'\w])\[([^\]]+)\]", expr):
                if dep_msr in measure_exprs and dep_msr not in seen_measures:
                    queue.append(dep_msr)

        orphan_tables = sorted(tables - active_tables)
        self.assertEqual(orphan_tables, [], f"存在未被视觉对象引用的孤立 TMDL 表：{orphan_tables}")

    def test_sql_schema_alignment(self) -> None:
        sql10 = (ROOT / "sql/10_corridor_split_order_and_product_weight.sql").read_text(encoding="utf-8")
        self.assertIn("o.is_late_delivery", sql10)
        self.assertNotIn("o.is_late,", sql10)
        self.assertNotIn("o.is_bad_review", sql10)


class TestLocalOlistMetricsAndEta(unittest.TestCase):
    """若本地存在已生成数据包（data/processed），校验动态 ETA 占优性与拆单结论。"""

    def setUp(self) -> None:
        self.xlsx = ROOT / "data" / "processed" / "olist_bi_reporting_pack.xlsx"
        if not self.xlsx.exists():
            self.skipTest("CI 环境未包含本地忽略的数据文件，跳过数据数值校验")

    def test_excel_eta_and_split_orders(self) -> None:
        import openpyxl
        import pandas as pd

        wb = openpyxl.load_workbook(self.xlsx, read_only=True)
        try:
            self.assertEqual(len(wb.sheetnames), 20, f"Excel 工作表数量应为 20，实际为 {len(wb.sheetnames)}")
        finally:
            wb.close()

        eta = pd.read_csv(ROOT / "data/processed/bi_eta_ml_benchmark.csv")
        official = eta[eta["model_name"].str.contains("官方")].iloc[0]
        p85 = eta[eta["model_name"].str.contains("P85")].iloc[0]
        self.assertLess(p85["mae_days"], official["mae_days"])
        self.assertLess(p85["late_rate_pct"], official["late_rate_pct"])

        struct = pd.read_csv(ROOT / "data/processed/bi_order_structure_risk.csv")
        split_row = struct[struct["order_structure"].str.contains("跨卖家拆单")].iloc[0]
        self.assertGreater(split_row["bad_review_pct"], 45.0)


if __name__ == "__main__":
    unittest.main()
