# -*- coding: utf-8 -*-
"""
项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
脚本名称：python/07_build_interactive_web_app.py
脚本用途：读取本地 processed 控制塔 CSV，生成零外部依赖的 GitHub Pages 全宽顶部导航 Web 控制塔（docs/index.html）：
          采用冰瓷雾灰 + 深云杉墨绿 + 焦糖赤陶控制塔主题（区别于项目一的左栏排版），支持跨州走廊筛选、
          拆包风控对比、QuantReg 动态 ETA 模型交互评估、卖家 P&L 边际亏损治理滑块仿真与图集预览
"""

import json
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = PROJECT_ROOT / "data" / "processed"
OUT_HTML = PROJECT_ROOT / "docs" / "index.html"


def load_embedded_payload() -> dict:
    """加载供应链走廊、拆单、重量分档、QuantReg 预测与卖家 P&L 曲线。"""
    cor_df = pd.read_csv(PROC_DIR / "bi_logistics_corridors.csv").head(18)
    struct_df = pd.read_csv(PROC_DIR / "bi_order_structure_risk.csv")
    wt_df = pd.read_csv(PROC_DIR / "bi_product_weight_sla.csv")
    eta_df = pd.read_csv(PROC_DIR / "bi_eta_ml_benchmark.csv")
    pnl_df = pd.read_csv(PROC_DIR / "bi_seller_pnl_curve.csv")

    return {
        "corridors": cor_df.to_dict(orient="records"),
        "structures": struct_df.to_dict(orient="records"),
        "weights": wt_df.to_dict(orient="records"),
        "eta_models": eta_df.to_dict(orient="records"),
        "seller_pnl": pnl_df.to_dict(orient="records"),
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>OLIST CONTROL TOWER | 跨境供应链诊断与风控模拟器</title>
  <style>
    :root {
      --bg: #F4F7F6;
      --surface: #FFFFFF;
      --spruce: #102A2C;
      --spruce-2: #173E3E;
      --harbor: #16697A;
      --emerald: #1B8A6B;
      --copper: #C85A32;
      --amber: #D69A2D;
      --text: #102A2C;
      --muted: #52696B;
      --border: #D5E0DD;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: "DengXian", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
    }
    /* 全宽顶部深云杉墨绿通栏导航（区别于项目一的左侧边栏） */
    .topbar {
      background: linear-gradient(90deg, #0E2A2B 0%, #173E3E 100%);
      color: #FFFFFF;
      padding: 14px 28px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      border-bottom: 3px solid var(--copper);
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand-icon {
      width: 36px; height: 36px; border-radius: 8px; background: var(--emerald);
      display: grid; place-items: center; font-weight: 700; font-size: 16px;
    }
    .brand h1 { font-size: 16px; letter-spacing: 0.6px; }
    .brand p { font-size: 11px; color: #B4D3CE; }
    .top-nav { display: flex; flex-wrap: wrap; gap: 8px; }
    .nav-tab {
      background: #153B3C; color: #DCEBE8; border: 1px solid #295E5B;
      border-radius: 6px; padding: 8px 14px; font-size: 13px; cursor: pointer; transition: all .18s;
    }
    .nav-tab:hover { background: #1E5455; }
    .nav-tab.active { background: var(--emerald); border-color: var(--emerald); color: #fff; font-weight: 700; }
    .status-pill {
      background: #123637; border: 1px solid #346C68; border-radius: 8px;
      padding: 7px 13px; font-size: 12px; color: #DFB25B; font-weight: 700;
    }
    .container { max-width: 1380px; margin: 0 auto; padding: 24px 26px; }
    .header-center { text-align: center; margin-bottom: 20px; }
    .header-center .rule { display: inline-block; width: 46px; height: 4px; background: var(--copper); border-radius: 2px; margin-bottom: 8px; }
    .header-center h2 { font-family: "STKaiti", "STZhongsong", serif; font-size: 25px; font-weight: normal; color: var(--spruce); }
    .header-center p { font-family: "STZhongsong", serif; font-size: 13px; color: var(--muted); margin-top: 5px; }
    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 20px; }
    .kpi-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
      padding: 15px 18px 15px 22px; position: relative;
      box-shadow: 0 2px 8px rgba(16, 42, 44, 0.04);
    }
    .kpi-card::before { content: ""; position: absolute; left: 0; top: 12px; bottom: 12px; width: 5px; border-radius: 2px; background: var(--accent, var(--harbor)); }
    .kpi-lbl { font-size: 12.5px; color: var(--muted); margin-bottom: 5px; }
    .kpi-num { font-family: "Georgia", serif; font-size: 23px; font-weight: 700; color: var(--spruce); }
    .kpi-sub { font-size: 11.5px; color: #6F8687; margin-top: 4px; }
    .grid-2 { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 18px; }
    .card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
      padding: 18px 20px; box-shadow: 0 2px 8px rgba(16, 42, 44, 0.04);
    }
    .card-title { font-family: "STKaiti", "STZhongsong", serif; font-size: 17px; text-align: center; margin-bottom: 12px; color: var(--spruce); }
    .section { display: none; }
    .section.active { display: block; }
    .pill-bar { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-bottom: 14px; }
    .pill {
      padding: 6px 13px; border-radius: 6px; border: 1px solid var(--border);
      background: #EDF3F1; color: var(--spruce); font-size: 12.5px; cursor: pointer;
    }
    .pill.active { background: var(--spruce); color: #fff; border-color: var(--spruce); }
    .hbar { display: grid; grid-template-columns: 118px 1fr 118px; align-items: center; gap: 10px; margin-bottom: 9px; font-size: 12.5px; }
    .hbar-track { height: 17px; background: #E3EBE9; border-radius: 6px; overflow: hidden; }
    .hbar-fill { height: 100%; border-radius: 6px; transition: width .25s; }
    table { width: 100%; border-collapse: collapse; font-size: 12.3px; margin-top: 8px; }
    th { background: var(--spruce); color: #fff; text-align: left; padding: 8px 10px; }
    td { padding: 8px 10px; border-bottom: 1px solid var(--border); }
    tr:nth-child(even) td { background: #F5F9F8; }
    .slider-panel { background: #EDF3F1; border: 1px solid var(--border); border-radius: 8px; padding: 14px 16px; margin-bottom: 14px; }
    input[type=range] { width: 100%; accent-color: var(--emerald); cursor: pointer; margin-top: 8px; }
    .stat-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 12px; }
    .stat-box { background: #F6FAF9; border: 1px solid var(--border); border-radius: 8px; padding: 10px; text-align: center; }
    .stat-box small { display: block; color: var(--muted); font-size: 11.5px; }
    .stat-box strong { display: block; font-size: 17px; margin-top: 4px; color: var(--spruce); font-family: Georgia, serif; }
    .gallery-img { width: 100%; border-radius: 8px; border: 1px solid var(--border); margin-top: 10px; }
    .footer-note { text-align: center; font-size: 11.5px; color: #6F8687; margin-top: 24px; padding-top: 12px; border-top: 1px solid var(--border); }
    @media (max-width: 980px) { .kpi-grid, .grid-2 { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="brand-icon">O</div>
      <div><h1>OLIST CONTROL TOWER</h1><p>跨境多表电商供应链指挥塔</p></div>
    </div>
    <nav class="top-nav">
      <button class="nav-tab active" onclick="openTab('s1', this)">空间走廊与拆单</button>
      <button class="nav-tab" onclick="openTab('s2', this)">QuantReg 动态 ETA</button>
      <button class="nav-tab" onclick="openTab('s3', this)">卖家 P&amp;L 边际模拟器</button>
      <button class="nav-tab" onclick="openTab('s4', this)">控制塔图集与简报</button>
    </nav>
    <div class="status-pill">99,441 单 | 合格GMV 71.9% | P&amp;L +25.2万 R$</div>
  </header>

  <main class="container">
    <div class="header-center">
      <span class="rule"></span>
      <h2>巴西 27 州供应链履约诊断、动态 ETA 预测与商家损益仿真台</h2>
      <p>基于 MySQL 8.4 防放大视图与 Python 时间外推建模构建，支持走廊风险筛选、模型对照与尾部商家 P&amp;L 动态测算</p>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card" style="--accent:#16697A;"><div class="kpi-lbl">北极星合格 GMV (合格率)</div><div class="kpi-num">977.2万 R$</div><div class="kpi-sub">准时签收且 ≥ 4 星占比 71.90%</div></div>
      <div class="kpi-card" style="--accent:#C85A32;"><div class="kpi-lbl">SP→RJ 枢纽干线逾期率</div><div class="kpi-num">15.49%</div><div class="kpi-sub">仅 361 km，差评率达 20.12%</div></div>
      <div class="kpi-card" style="--accent:#C85A32;"><div class="kpi-lbl">跨卖家拆单 1–2 星差评率</div><div class="kpi-num">47.26%</div><div class="kpi-sub">逾期仅 1.41%，因首包签收提前邀评</div></div>
      <div class="kpi-card" style="--accent:#1B8A6B;"><div class="kpi-lbl">QuantReg P85 预测误差</div><div class="kpi-num">10.80 天</div><div class="kpi-sub">比官方缩短 1.89 天且逾期降至 5.20%</div></div>
    </div>

    <!-- Section 1 -->
    <section id="s1" class="section active">
      <div class="grid-2">
        <div class="card">
          <div class="card-title">巴西重点州际物流走廊（按签收逾期率筛选）</div>
          <div class="pill-bar">
            <button class="pill active" onclick="filterCorridors('all', this)">Top 高单量走廊</button>
            <button class="pill" onclick="filterCorridors('sp', this)">SP 发货枢纽</button>
            <button class="pill" onclick="filterCorridors('rj', this)">RJ 目的地拥堵</button>
            <button class="pill" onclick="filterCorridors('long', this)">超长途 (&gt;1,000km)</button>
          </div>
          <div id="corridorBars"></div>
        </div>
        <div class="card">
          <div class="card-title">拆包结构反差与商品物理重量经济学</div>
          <div id="splitBars" style="margin-bottom:14px;"></div>
          <table>
            <thead><tr><th>重量分档</th><th>均运费</th><th>运费/货值比</th><th>1–2星差评率</th></tr></thead>
            <tbody id="weightTbl"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- Section 2 -->
    <section id="s2" class="section">
      <div class="grid-2">
        <div class="card">
          <div class="card-title">点击切换对比五种交付承诺模型（测试集 n = 32,145）</div>
          <div class="pill-bar" id="etaPills"></div>
          <div id="etaDetailBox" style="background:#EDF3F1;border-radius:8px;padding:16px;margin-top:8px;"></div>
        </div>
        <div class="card">
          <div class="card-title">时间外推测试集 MAE（天）与签收逾期率对照表</div>
          <table>
            <thead><tr><th>模型策略</th><th>MAE(天)</th><th>RMSE(天)</th><th>均承诺(天)</th><th>逾期率</th></tr></thead>
            <tbody id="etaTbl"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- Section 3 -->
    <section id="s3" class="section">
      <div class="grid-2">
        <div class="card">
          <div class="card-title">尾部亏损卖家清退阈值模拟器（全站 3,056 家卖家）</div>
          <div class="pill-bar">
            <button class="pill" onclick="setPnlIndex(0)">现状基线 (K=0)</button>
            <button class="pill active" onclick="setPnlIndex(3)">速赢清退最差 50 家</button>
            <button class="pill" onclick="setPnlIndex(8)">边际最优 (K*=275)</button>
          </div>
          <div class="slider-panel">
            <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700;">
              <span>按净贡献由低到高治理剔除卖家数量：</span>
              <span id="pnlKLabel" style="color:#1B8A6B;">50 家</span>
            </div>
            <input type="range" id="pnlSlider" min="0" max="11" step="1" value="3" oninput="updatePnlFromSlider()" />
          </div>
          <div class="stat-row">
            <div class="stat-box"><small>平台净贡献 (R$)</small><strong id="pnlProfit">—</strong></div>
            <div class="stat-box"><small>相对基线净利提升</small><strong id="pnlUplift" style="color:#1B8A6B;">—</strong></div>
            <div class="stat-box"><small>涉及剔除 GMV 占比</small><strong id="pnlGmvShare" style="color:#C85A32;">—</strong></div>
          </div>
        </div>
        <div class="card">
          <div class="card-title">平台净贡献利润边际改善曲线（万 R$）</div>
          <svg id="pnlSvg" viewBox="0 0 600 280" style="width:100%;height:auto;"></svg>
        </div>
      </div>
    </section>

    <!-- Section 4 -->
    <section id="s4" class="section">
      <div class="card">
        <div class="card-title">300 DPI 控制塔分析图集与管理层一页简报 PDF</div>
        <div class="pill-bar">
          <button class="pill active" onclick="showChart('fig11_brazil_logistics_corridors.png', this)">fig11 27 州空间物流走廊</button>
          <button class="pill" onclick="showChart('fig12_split_order_and_weight_risk.png', this)">fig12 拆单差评与重量分段</button>
          <button class="pill" onclick="showChart('fig13_eta_quantreg_and_seller_pnl.png', this)">fig13 QuantReg ETA 与卖家 P&amp;L</button>
          <button class="pill" onclick="showChart('fig10_bad_review_driver_model.png', this)">fig10 Logistic 差评驱动模型</button>
          <button class="pill" onclick="showChart('fig09_rfm_payment_freight.png', this)">fig09 RFM 分层与分期经济</button>
          <a id="pdfLink" class="pill" style="background:#102A2C;color:#fff;text-decoration:none;" href="../assets/executive_summary.pdf" target="_blank">打开一页简报 PDF ↗</a>
        </div>
        <img id="chartImg" class="gallery-img" src="../assets/fig11_brazil_logistics_corridors.png" alt="控制塔分析图" />
      </div>
    </section>

    <div class="footer-note">数据来源：Olist 巴西多商家真实运营库 | 由 Python 07_build_interactive_web_app.py 自动化生成</div>
  </main>

  <script>
    const DATA = __PAYLOAD_JSON__;
    const IS_LOCAL_FILE = window.location.protocol === 'file:';
    const ASSET_BASE = IS_LOCAL_FILE ? '../assets/' : 'https://raw.githubusercontent.com/gasscoram/olist-marketplace-operations-bi/main/assets/';
    const PDF_HREF = IS_LOCAL_FILE ? '../assets/executive_summary.pdf' : 'https://github.com/gasscoram/olist-marketplace-operations-bi/blob/main/assets/executive_summary.pdf';

    function setChartImage(fname) {
      const img = document.getElementById('chartImg');
      img.onerror = function() {
        img.onerror = null;
        img.src = `../assets/${fname}`;
      };
      img.src = ASSET_BASE + fname;
    }

    function openTab(id, btn) {
      document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
      document.querySelectorAll('.nav-tab').forEach(b => b.classList.remove('active'));
      document.getElementById(id).classList.add('active');
      btn.classList.add('active');
    }

    function filterCorridors(mode, btn) {
      if (btn) {
        document.querySelectorAll('#s1 .pill').forEach(x => x.classList.remove('active'));
        btn.classList.add('active');
      }
      let rows = DATA.corridors;
      if (mode === 'sp') rows = rows.filter(r => r.seller_state === 'SP');
      else if (mode === 'rj') rows = rows.filter(r => r.customer_state === 'RJ');
      else if (mode === 'long') rows = rows.filter(r => r.corridor_km >= 1000);
      rows = rows.slice(0, 8);
      document.getElementById('corridorBars').innerHTML = rows.map(r => {
        const col = r.late_rate_pct >= 12 ? '#C85A32' : (r.late_rate_pct <= 8 ? '#1B8A6B' : '#16697A');
        const w = Math.min(100, r.late_rate_pct / 20 * 100);
        return `
          <div class="hbar">
            <span>${r.corridor} (${Math.round(r.corridor_km)}km)</span>
            <div class="hbar-track"><div class="hbar-fill" style="width:${w.toFixed(1)}%;background:${col};"></div></div>
            <strong style="color:${col};text-align:right;">逾期 ${r.late_rate_pct.toFixed(1)}%</strong>
          </div>`;
      }).join('');
    }

    function renderSplitAndWeight() {
      const seq = ['单件订单 (1件)', '多件同卖家 (>=2件/1卖家)', '跨卖家拆单 (>=2卖家)'];
      const map = Object.fromEntries(DATA.structures.map(x => [x.order_structure, x]));
      document.getElementById('splitBars').innerHTML = seq.map(k => {
        const r = map[k];
        const col = r.bad_review_pct > 40 ? '#C85A32' : '#16697A';
        return `
          <div class="hbar">
            <span>${k.split(' ')[0]}</span>
            <div class="hbar-track"><div class="hbar-fill" style="width:${(r.bad_review_pct / 55 * 100).toFixed(1)}%;background:${col};"></div></div>
            <strong style="color:${col};text-align:right;">差评 ${r.bad_review_pct}% (${r.avg_review_score}★)</strong>
          </div>`;
      }).join('');
      document.getElementById('weightTbl').innerHTML = DATA.weights.map(w =>
        `<tr><td>${w.weight_band}</td><td>R$ ${w.avg_freight_brl.toFixed(2)}</td><td><strong>${w.freight_to_price_pct.toFixed(1)}%</strong></td><td style="color:${w.bad_review_pct > 17 ? '#C85A32' : '#102A2C'};font-weight:700;">${w.bad_review_pct.toFixed(1)}%</td></tr>`
      ).join('');
    }

    function renderEta() {
      const pills = document.getElementById('etaPills');
      const tbl = document.getElementById('etaTbl');
      DATA.eta_models.forEach((m, idx) => {
        const b = document.createElement('button');
        b.className = 'pill' + (m.model_name.includes('P85') ? ' active' : '');
        b.textContent = m.model_name;
        b.onclick = () => selectEta(idx, b);
        pills.appendChild(b);
        const hi = m.model_name.includes('P85') ? ' style="background:#E5F4EF;font-weight:700;"' : '';
        tbl.innerHTML += `<tr${hi}><td>${m.model_name}</td><td>${m.mae_days.toFixed(2)}</td><td>${m.rmse_days.toFixed(2)}</td><td>${m.avg_promised_days.toFixed(2)}</td><td>${m.late_rate_pct.toFixed(2)}%</td></tr>`;
      });
      const p85Idx = DATA.eta_models.findIndex(m => m.model_name.includes('P85'));
      selectEta(p85Idx >= 0 ? p85Idx : 0);
    }

    function selectEta(idx, btn) {
      if (btn) {
        document.querySelectorAll('#etaPills .pill').forEach(x => x.classList.remove('active'));
        btn.classList.add('active');
      }
      const m = DATA.eta_models[idx];
      const off = DATA.eta_models[0];
      const diffProm = (m.avg_promised_days - off.avg_promised_days).toFixed(2);
      const diffLate = (m.late_rate_pct - off.late_rate_pct).toFixed(2);
      document.getElementById('etaDetailBox').innerHTML = `
        <div style="font-size:16px;font-weight:700;color:#102A2C;margin-bottom:8px;">${m.model_name}</div>
        <div class="stat-row">
          <div class="stat-box"><small>绝对误差 MAE</small><strong>${m.mae_days.toFixed(2)} 天</strong></div>
          <div class="stat-box"><small>承诺期对比官方</small><strong style="color:${diffProm < 0 ? '#1B8A6B' : '#C85A32'};">${diffProm > 0 ? '+' : ''}${diffProm} 天</strong></div>
          <div class="stat-box"><small>逾期率对比官方</small><strong style="color:${diffLate < 0 ? '#1B8A6B' : '#C85A32'};">${diffLate > 0 ? '+' : ''}${diffLate} pp</strong></div>
        </div>`;
    }

    function setPnlIndex(idx) {
      document.getElementById('pnlSlider').value = idx;
      updatePnlFromSlider();
    }

    function updatePnlFromSlider() {
      const idx = parseInt(document.getElementById('pnlSlider').value, 10);
      const row = DATA.seller_pnl[idx];
      document.getElementById('pnlKLabel').textContent = `${row.removed_sellers_k} 家（保留 ${row.remaining_sellers.toLocaleString()} 家）`;
      document.getElementById('pnlProfit').textContent = `R$ ${Math.round(row.platform_net_profit_brl).toLocaleString()}`;
      document.getElementById('pnlUplift').textContent = `+R$ ${Math.round(row.profit_uplift_brl).toLocaleString()} (+${row.profit_uplift_pct.toFixed(1)}%)`;
      document.getElementById('pnlGmvShare').textContent = `${row.removed_gmv_share_pct.toFixed(2)}%`;

      const svg = document.getElementById('pnlSvg');
      const w = 600, h = 260, pL = 54, pR = 24, pT = 20, pB = 34;
      const plotW = w - pL - pR, plotH = h - pT - pB;
      const minP = 1380000, maxP = 1690000;
      const pts = DATA.seller_pnl.map(d => {
        const x = pL + (d.removed_sellers_k / 600) * plotW;
        const y = h - pB - ((d.platform_net_profit_brl - minP) / (maxP - minP)) * plotH;
        return [x, y, d];
      });
      let pathStr = pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
      let svgHtml = `<line x1="${pL}" y1="${h - pB}" x2="${w - pR}" y2="${h - pB}" stroke="#D5E0DD" />`;
      svgHtml += `<polyline fill="none" stroke="#16697A" stroke-width="3" points="${pathStr}" />`;
      pts.forEach(([x, y, d], i) => {
        const active = i === idx;
        svgHtml += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${active ? 7 : 3.5}" fill="${active ? '#C85A32' : '#16697A'}" stroke="#fff" stroke-width="1.5" style="cursor:pointer" onclick="setPnlIndex(${i})" />`;
        if ([0, 3, 8, 11].includes(i)) {
          svgHtml += `<text x="${x.toFixed(1)}" y="${h - 12}" text-anchor="middle" font-size="10.5" fill="#52696B">${d.removed_sellers_k}家</text>`;
        }
      });
      svg.innerHTML = svgHtml;
    }

    function showChart(fname, btn) {
      document.querySelectorAll('#s4 .pill').forEach(x => x.classList.remove('active'));
      if (btn) btn.classList.add('active');
      setChartImage(fname);
    }

    document.getElementById('pdfLink').href = PDF_HREF;
    setChartImage('fig11_brazil_logistics_corridors.png');
    filterCorridors('all');
    renderSplitAndWeight();
    renderEta();
    updatePnlFromSlider();
  </script>
</body>
</html>
"""


def main() -> None:
    payload = load_embedded_payload()
    payload_json = json.dumps(payload, ensure_ascii=False)
    html_out = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_out, encoding="utf-8")
    print(f"[完成] 已生成零依赖交互式 Web 控制塔：{OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
