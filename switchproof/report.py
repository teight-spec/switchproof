"""A standalone, offline release brief. Tables remain usable without JavaScript."""

from __future__ import annotations
import json
from html import escape as esc

NAMES = {
    "delta_cost_per_100": "Extra operating cost",
    "error_per_100": "Wrong automatic actions",
    "review_per_100": "Hand-offs to review",
}
STATES = {
    "pass": "Within limit",
    "fail": "Outside limit",
    "uncertain": "Not resolved",
    "thin": "Too few groups",
}
VERDICTS = {
    "CANARY": (
        "Ready for a canary.",
        "Every predeclared limit clears its uncertainty bound. Try a monitored rollout, not an automatic all-user launch.",
    ),
    "HOLD": (
        "Keep the incumbent.",
        "The new operating point breaks a declared limit or no calibration setting fits the operating envelope.",
    ),
    "MORE_EVIDENCE": (
        "Don’t switch yet.",
        "The evaluation cannot clear every launch condition. Keep the current policy while gathering the missing evidence.",
    ),
}
CSS = """
:root{color-scheme:light;--ink:#102d2d;--muted:#4b6360;--paper:#f6f5eb;--line:#c7cec1;--aqua:#a8ead9;--och:#f6cc81;--red:#f9aa9b}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.52 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main,header,footer{max-width:1160px;margin:auto;padding:0 40px}header{display:flex;justify-content:space-between;align-items:center;padding-top:25px;padding-bottom:24px;border-bottom:1px solid var(--line)}a{color:#15544c;text-underline-offset:3px}a:focus-visible,summary:focus-visible,input:focus-visible{outline:3px solid #b66428;outline-offset:4px}a:hover{text-decoration-thickness:2px}.wordmark{font-size:20px;letter-spacing:-1px;font-weight:730}.mark{display:inline-grid;place-items:center;height:30px;width:30px;border-radius:8px;background:var(--ink);color:var(--aqua);font-size:22px;margin-right:8px}.meta,.eyebrow,.tag{font:650 11px/1.4 ui-monospace,Menlo,monospace;letter-spacing:.11em;text-transform:uppercase}.meta,.muted{color:var(--muted)}.hero{border-radius:24px;background:#133836;color:#eff6e9;margin:27px 0 22px;padding:clamp(24px,5vw,62px);display:grid;grid-template-columns:1.65fr 1fr;gap:24px}.hero h1{margin:19px 0 12px;font-size:clamp(40px,6.2vw,78px);letter-spacing:-.047em;line-height:.99;font-weight:560}.hero p{color:#d1e4d8;max-width:570px;font-size:17px}.pill{display:inline-flex;border-radius:25px;align-items:center;padding:6px 12px;font-size:12px;font-weight:700;letter-spacing:.03em}.MORE_EVIDENCE,.uncertain,.thin{background:#fae3b7;color:#59390b}.HOLD,.fail{background:#ffddd6;color:#7b302c}.CANARY,.pass{background:#c2e9d9;color:#164f3e}.hero-aside{padding-left:26px;border-left:1px solid #4b6861;align-self:end}.hero-aside b{font-size:clamp(30px,4vw,46px);line-height:1.05;color:var(--aqua);font-weight:580;letter-spacing:-.035em}.hero-aside small{display:block;color:#d1e4d8;font-size:14px;margin-bottom:12px}.nav{display:flex;flex-wrap:wrap;gap:8px 22px;margin:10px 0 30px;font-size:14px}.section{margin:34px 0 42px}.section h2{margin:6px 0 10px;line-height:1.12;font-size:clamp(25px,3vw,37px);font-weight:570;letter-spacing:-.045em}.section p{max-width:790px}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.card,.box{padding:20px;border:1px solid var(--line);border-radius:15px;background:#fffef7}.card h3{font-size:15px;font-weight:600;margin:8px 0}.value{font-size:30px;line-height:1.15;font-weight:600;letter-spacing:-.025em}.value i{font-size:15px;color:var(--muted);font-style:normal}.track{height:6px;border-radius:7px;background:#dce5da;margin:9px 0 3px}.track span{display:block;height:100%;background:#2c7e68;border-radius:7px}.small,small{font-size:13px}.columns{display:grid;grid-template-columns:1.2fr .8fr;gap:16px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}th{color:#405952;font-size:12px;font-weight:650}td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.scroll{overflow:auto}.rowscope{font-weight:600}.divider td{border-top:2px solid #9aafa4}.status{display:inline-flex;border-radius:5px;padding:2px 7px;font-size:12px;font-weight:650;white-space:nowrap}.notice{padding:13px 18px;border-left:3px solid #92743b;background:#edeada;border-radius:0 8px 8px 0}.box h3{margin-top:0}.box p:last-child{margin-bottom:0}.inline{display:flex;align-items:center;gap:13px;flex-wrap:wrap}.inline label{font-weight:600}.inline input{min-width:90px;background:#fffef7;border:1px solid #a5b7a9;padding:7px;border-radius:6px;font:inherit}.inline input[type=number]{width:110px}.sim{font-size:22px;font-weight:650;color:#175e4d;margin:.6rem 0}details{padding:12px 15px;margin:10px 0;border:1px solid var(--line);border-radius:10px}summary{font-weight:600;cursor:pointer}footer{padding-bottom:30px;padding-top:18px;border-top:1px solid var(--line);font-size:12px}.eyebrow{color:#51706a}.hero .eyebrow{color:var(--aqua)}code{font:12px ui-monospace,Menlo,monospace;overflow-wrap:anywhere}h3{letter-spacing:-.02em}b{font-weight:650}.sr{position:absolute;left:-9999px}.skip:focus{position:fixed;top:5px;left:5px;z-index:3;background:white;padding:8px}
@media(max-width:760px){main,header,footer{padding-left:16px;padding-right:16px}.hero{grid-template-columns:1fr;gap:8px;border-radius:16px;padding:23px}.hero-aside{border-left:0;border-top:1px solid #4b6861;padding:14px 0 0}.cards,.columns{grid-template-columns:1fr}.card{padding:14px 16px}.box{padding:14px}.status{font-size:11px}.section{margin:28px 0}.hero h1{font-size:48px}.nav{gap:7px 15px}.scroll{max-width:100%}th,td{padding:7px 5px}.meta{font-size:9px}}@media print{body{background:white;font-size:11px}header,.nav,.whatif,footer{display:none}.hero{color:var(--ink);background:white;padding:12px;border:1px solid var(--line)}.hero h1{font-size:38px}.hero p,.hero .eyebrow,.hero-aside b,.hero-aside small{color:var(--ink)}details{break-inside:avoid}.section{margin:14px 0}}
"""
JS = """const u=document.querySelector("#cost"),v=document.querySelector("#volume"),o=document.querySelector("#sim");function recalc(){const err=Number(u.value),volume=Number(v.value);if(!u.value||!v.value||!Number.isFinite(err)||!Number.isFinite(volume)||err<0||volume<1||volume>100000000||err>1000000||!Number.isInteger(volume)){o.textContent="Enter a valid cost and whole traffic volume.";return}const per100=CFG.fee+CFG.ddReview*CFG.review+CFG.ddWrong*err;const d=volume*per100/100;o.textContent=Math.abs(d).toLocaleString(undefined,{maximumFractionDigits:1})+" "+CFG.unit+(d<0?" less":d>0?" more":" difference")+" at this volume."}u.addEventListener("input",recalc);v.addEventListener("input",recalc);recalc();"""


def fmt(x):
    return "—" if x is None else f"{x:,.2f}"


def scope(x):
    return "All cases" if x is None else esc(x)


def pretty_int(x):
    return f"{x:,}"


def signed(x):
    return f"{x:+,.2f}"


def render(r):
    p = r["policy"]
    d = r["decision"]
    c = p["costs"]
    top = r["summaries"][0]
    unit = esc(c["unit"])
    label, sub = VERDICTS[d]
    n = r["split_counts"]["evaluation"]
    gates = r["gates"]
    passed = sum(g["status"] == "pass" for g in gates)
    first = r["calibration_reason"]
    blocked = [g for g in gates if g["status"] != "pass"]
    worst = (
        sorted(
            blocked,
            key=lambda g: (
                {"fail": 0, "thin": 1, "uncertain": 2}[g["status"]],
                -(g["planning_additional_groups"] or 0),
            ),
        )[0]
        if blocked
        else None
    )
    if first:
        nextstep = (
            esc(first) + " Collect or redesign a separate calibration study first."
        )
    elif worst:
        g = worst
        s = scope(g["scope"])
        m = NAMES[g["metric"]].lower()
        if g["status"] == "fail":
            nextstep = f"Investigate {m} for {s}: even the lower bound exceeds the policy cap. Change the model or operating policy, then use a fresh holdout."
        elif g["status"] == "thin":
            nextstep = f"{s} is underrepresented. Collect at least {g['planning_additional_groups']:,} additional independent groups there just to reach the minimum, then reassess precision."
        elif g["planning_additional_groups"] is not None:
            nextstep = f"Start with {s}: {m} is unresolved. At the current effect and variance, plan for roughly {g['planning_additional_groups']:,} additional independent groups there. This is a planning estimate, not a power guarantee."
        else:
            nextstep = f"Start with {s}. The estimate is too close to the {m} cap for a stable sample projection. Design a fresh study."
    else:
        nextstep = "Run a limited canary with a rollback owner, a traffic cap, and live review-queue and automatic-error monitoring."
    blocks = []
    for a, b, name, measure in (
        ("base_wrong", "cand_wrong", "Wrong automatic actions", "per 100"),
        ("base_review", "cand_review", "Sent for review", "per 100"),
        ("base_cost", "cand_cost", "Operating cost", unit + " / 100"),
    ):
        length = min(
            100, top[b] if a != "base_cost" else 100 * top[b] / max(top[a], top[b], 1)
        )
        blocks.append(
            f'<article class="card"><span class="eyebrow">Challenger</span><h3>{name}</h3><div class="value">{fmt(top[b])} <i>{measure}</i></div><div class="track" aria-hidden="true"><span style="width:{length:.1f}%"></span></div><div class="small muted">Incumbent: {fmt(top[a])}</div></article>'
        )
    gate_rows = []
    for g in gates:
        start = g["metric"] == "delta_cost_per_100"
        gate_rows.append(
            f'<tr class="{"divider" if start else ""}"><td class="rowscope">{scope(g["scope"]) if start else ""}</td><td>{NAMES[g["metric"]]}</td><td class="num">{fmt(g["point"])}</td><td class="num">{fmt(g["low"])} to {fmt(g["high"])}</td><td class="num">{fmt(g["cap"])}</td><td class="num">{g["groups"]:,}</td><td><span class="status {g["status"]}">{STATES[g["status"]]}</span></td></tr>'
        )
    # Only numeric data plus restricted unit names in script; escape '<' even on direct API use.
    cfg = {
        "ddReview": top["cand_review"] - top["base_review"],
        "ddWrong": top["cand_wrong"] - top["base_wrong"],
        "fee": 100 * (c["challenger_fee"] - c["baseline_fee"]),
        "review": c["review"],
        "unit": c["unit"],
    }

    def encode(o):
        return json.dumps(o, ensure_ascii=True).replace("<", "\\u003c")

    sens = "".join(
        f'<tr><td>{fmt(q["wrong_cost"])}</td><td class="num">{signed(q["delta_per_100"])}</td></tr>'
        for q in r["sensitivity"]
    )
    failrows = "".join(
        f'<tr><td>{esc(q["slice"])}</td><td>{esc(q["truth"])}</td><td>{esc(q["classified_as"])}</td><td class="num">{q["rows"]}</td></tr>'
        for q in r["new_errors"]
    )
    if not failrows:
        failrows = '<tr><td colspan="4">No newly introduced automatic errors observed.</td></tr>'
    grid = "".join(
        f'<tr><td>{v["threshold"]:.3g}</td><td class="num">{signed(v["delta_cost_per_100"])}</td><td class="num">{fmt(v["max_operational_excess"])}</td><td>{"Eligible" if v["eligible"] else "Not eligible"}</td></tr>'
        for v in r["calibration_grid"]
    )
    examples = "".join(
        f"<tr><td><code>{esc(v['case_id'])}</code><br><small>Group {esc(v['group_id'])}</small></td><td>{esc(v['truth'])}</td><td>{esc(v['baseline'])}<br><small>{v['baseline_action']} · score {fmt(v['baseline_score'])}</small></td><td>{esc(v['challenger'])}<br><small>{v['challenger_action']} · score {fmt(v['challenger_score'])}</small></td></tr>"
        for v in r["paired_failure_traces"]
    )
    if not examples:
        examples = '<tr><td colspan="4">No newly introduced automatic errors observed.</td></tr>'
    if r.get("protocol") == "sealed_holdout":
        proof = (
            "Sealed holdout. The calibration-only receipt matched the independently supplied expected digest; no evaluation case or group ID overlaps calibration. Lock SHA-256: <code>"
            + esc(r["input_sha256"]["policy_lock"])
            + "</code>."
        )
    else:
        proof = "Combined-input analysis. Threshold selection uses only calibration rows, but this run does not prove an independent precommit. For a new release use the two-step <code>lock</code> / <code>confirm</code> protocol."
    t = r["transitions"]
    trans = "".join(
        f"<tr><td>{a}</td>"
        + "".join(
            f'<td class="num">{t[a][b]:,}</td>' for b in ("correct", "wrong", "review")
        )
        + "</tr>"
        for a in ("correct", "wrong", "review")
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light"><title>{esc(p["study"])} · Switchproof decision</title><style>{CSS}</style><body><a class="sr skip" href="#main">Skip to decision</a><header><span class="wordmark"><span class="mark" aria-hidden="true">⇄</span>Switchproof</span><span class="meta">Release evidence / V1</span></header><main id="main">
<section class="hero"><div><span class="eyebrow">{esc(p["study"])}</span><h1>{label}</h1><p>{sub}</p><span class="pill {d}">{d.replace("_", " ")}</span></div><div class="hero-aside"><b>{pretty_int(n["groups"])}</b><small>independent evaluation groups · {pretty_int(n["rows"])} rows</small><b>{passed}/{len(gates)}</b><small>predeclared guardrails cleared</small></div></section>
<nav class="nav" aria-label="Decision brief"><a href="decision.zh.html" lang="zh-CN">中文结论</a><a href="#impact">Impact</a><a href="#gates">Guardrails</a><a href="#cost">Cost assumptions</a><a href="#cases">Review cases</a><a href="#receipt">Evidence receipt</a></nav>
<section class="section" id="impact"><span class="eyebrow">01 / The decision</span><h2>What changes if we switch?</h2><p>{esc(p["baseline"])} → <b>{esc(p["challenger"])}</b>. Each independent source counts equally; repeated observations share its weight. Figures below are per 100, not raw row counts.</p><div class="cards">{"".join(blocks)}</div><p class="notice"><b>Next move.</b> {nextstep}</p></section>
<section class="section" id="gates"><span class="eyebrow">02 / Evidence, not averages</span><h2>Which conditions cleared?</h2><p>Every cap must clear its entire simultaneous {100 * p["confidence"]:.1f}% interval. The cost cap applies to the <em>difference</em> from the incumbent; the other caps apply to the challenger. Negative cost difference is better.</p><div class="scroll" tabindex="0" aria-label="Scrollable decision guardrail table"><table><thead><tr><th>Population</th><th>Per 100</th><th class="num">Estimate</th><th class="num">Interval</th><th class="num">Cap ≤</th><th class="num">Groups</th><th>Decision</th></tr></thead><tbody>{"".join(gate_rows)}</tbody></table></div><p class="small muted">Minimum {p["minimum_groups"]:,} groups per population. Not separately gated: {", ".join(esc(x) for x in r["not_gated_slices"]) or "none"}.</p></section>
<section class="section" id="cost"><span class="eyebrow">03 / Unit economics</span><h2>What if a mistake costs more?</h2><p>These are scenario assumptions, not booked savings. Both operating thresholds stay fixed; changing the numbers here does <b>not</b> change the release decision.</p><div class="columns"><div class="box whatif"><h3>Cost rehearsal</h3><div class="inline"><label>Wrong action <input id="simcost" type="number" step="any" min="0" max="1000000" value="{c["wrong"]}"></label><label>Case volume <input id="volume" type="number" min="1" max="100000000" step="1" value="1000"></label></div><p class="sim" id="sim" aria-live="polite">See the scenarios beside this calculator.</p><small>Review costs {fmt(c["review"])} {unit}; per-case inference charges are {fmt(c["baseline_fee"])} / {fmt(c["challenger_fee"])}.</small></div><div class="box"><h3>Fixed sensitivity table</h3><table><tr><th>Cost per wrong action</th><th class="num">Cost Δ / 100</th></tr>{sens}</table></div></div></section>
<section class="section" id="cases"><span class="eyebrow">04 / Failure analysis</span><h2>Where to look first.</h2><p>Most frequent new automatic errors, measured in raw rows. A previously reviewed or correct row now has a wrong automatic action. Translations here are not independent evidence.</p><div class="scroll" tabindex="0" aria-label="Error examples by label"><table><tr><th>Slice</th><th>Expected</th><th>Routed to</th><th class="num">Rows</th></tr>{failrows}</table></div><details open><summary>Trace the same case before and after the switch</summary><p class="small">One case per frequent new error, selected by lowest opaque case ID, not hand-picked. Scores are rankings; use each model’s own threshold.</p><div class="scroll"><table><tr><th>Case</th><th>True label</th><th>Incumbent route</th><th>Challenger route</th></tr>{examples}</table></div></details><p><a href="changes.csv" download>Download {r["changed_rows"]:,} changed rows (CSV)</a></p><details><summary>Full transition matrix</summary><table><tr><th>Incumbent ↓ / Challenger →</th><th class="num">Correct</th><th class="num">Wrong</th><th class="num">Review</th></tr>{trans}</table></details></section>
<section class="section" id="receipt"><span class="eyebrow">05 / Receipt</span><h2>Make the call reproducible.</h2><p class="notice">{proof}</p><p>Incumbent threshold: {r["thresholds"]["baseline"]:.3g}. Challenger threshold: {r["thresholds"]["challenger"]:.3g}, selected on {r["split_counts"]["calibration"]["groups"]:,} separate calibration groups. Scores rank predictions; they need not be probabilities. At the threshold an action is automatic.</p><details><summary>Calibration operating points</summary><div class="scroll"><table><tr><th>Threshold</th><th>Cost Δ / 100</th><th>Largest cap overage</th><th>Calibration verdict</th></tr>{grid}</table></div></details>
<details><summary>How to interpret this study</summary><p>The interval uses paired source-group losses and simultaneous empirical Bernstein bounds. Its guarantee assumes independent, representative groups and a fixed policy. It does not cover dataset shift, reviewer quality, missing labels or repeated tuning on the holdout. Revalidate against your traffic with a new sample. Referral includes its assumed downstream cost but is not counted as an automatic error.</p></details>
<p><a href="decision.json">Machine-readable decision</a> &nbsp; · &nbsp; <a href="manifest.json">Integrity manifest</a> · <a href="DATA-NOTICE.txt">Data attribution</a></p><p class="small muted">Run <code>python3 -m switchproof verify BUNDLE</code> to verify local file hashes. Hashes detect changes; they are not signatures.</p></section></main><footer>Switchproof · Runs entirely on your computer · No runtime network requests.</footer><script>const CFG={encode(cfg)};{JS.replace("#cost", "#simcost")}</script></body></html>"""


def render_zh(r):
    p = r["policy"]
    t = r["summaries"][0]
    c = p["costs"]
    s = r["split_counts"]
    titles = {
        "CANARY": "可以小流量试跑。",
        "HOLD": "暂不切换。",
        "MORE_EVIDENCE": "证据还不够。",
    }
    reasons = {
        "CANARY": "预先约定的门槛全部通过，但离线测试不能替代真实流量上的监控和回滚。",
        "HOLD": "已有门槛明确未通过，或在校准集里找不到满足人工复核和误判上限的阈值。保留原方案。",
        "MORE_EVIDENCE": "至少一项指标的区间跨过放行线，或样本量不够。正向的平均数不能代替证据，先保留现有方案。",
    }
    states = {
        "pass": "通过",
        "fail": "未通过",
        "uncertain": "区间未定",
        "thin": "样本不足",
    }
    names = dict(
        zip(
            ("delta_cost_per_100", "error_per_100", "review_per_100"),
            ("相对原方案的额外成本", "自动放行且判断错误", "转人工复核"),
        )
    )
    rows = "".join(
        f'<tr><td>{esc(g["scope"] or "全部")}</td><td>{names[g["metric"]]}</td><td>{fmt(g["point"])}</td><td>{fmt(g["low"])} 到 {fmt(g["high"])}</td><td>{fmt(g["cap"])}</td><td><span class="status {g["status"]}">{states[g["status"]]}</span></td></tr>'
        for g in r["gates"]
    )
    cards = "".join(
        f'<article class="card"><h3>{name}</h3><div class="value">{fmt(t[a])} <i>→</i> {fmt(t[b])}</div></article>'
        for name, a, b in (
            ("自动误判 / 百例", "base_wrong", "cand_wrong"),
            ("转人工 / 百例", "base_review", "cand_review"),
            ("假定成本 / 百例", "base_cost", "cand_cost"),
        )
    )
    scenarios = "".join(
        f"<tr><td>{fmt(z['wrong_cost'])}</td><td>{signed(z['delta_per_100'])}</td></tr>"
        for z in r["sensitivity"]
    )
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(p["study"])} · 切换决策</title><style>{CSS}.hero h1{{letter-spacing:-.03em;line-height:1.13}}</style><body><header><span class="wordmark">⇄ Switchproof</span><a href="report.html" lang="en">Full English report</a></header><main><section class="hero"><div><span class="eyebrow">{esc(p["study"])}</span><h1>{titles[r["decision"]]}</h1><p>{reasons[r["decision"]]}</p></div><div class="hero-aside"><b>{s["evaluation"]["groups"]:,}</b><small>独立评估组；共 {s["evaluation"]["rows"]:,} 条模型输出对。</small></div></section>
<section class="section"><h2>换了以后，谁会受影响？</h2><p>左边是现用的 {esc(p["baseline"])}，右边是候选 {esc(p["challenger"])}。每个独立来源的权重相同；同一来源的多条记录平分权重。</p><div class="cards">{cards}</div></section><section class="section"><h2>具体卡在哪里？</h2><p>各项指标按每百例计算。只有整个同时 {100 * p["confidence"]:.1f}% 区间都在上限以内才会放行。成本是相对变化，其余两项是候选方案的绝对发生率。</p><div class="scroll" tabindex="0"><table><tr><th>范围</th><th>门槛</th><th>估计</th><th>区间</th><th>上限</th><th>判断</th></tr>{rows}</table></div></section>
<section class="section"><h2>一次误判到底值多少？</h2><p>假设复核成本为 {fmt(c["review"])}，改变误判的代价，保持已经选定的阈值不动。负数表示更省；这是假设下的差值，不是实际节省。</p><table><tr><th>单次自动误判的假定成本</th><th>候选相对原方案的成本差 / 百例</th></tr>{scenarios}</table></section><p class="notice">评估依赖独立、能代表真实业务的分组，不能排除上线后的分布漂移。不要反复根据同一评估集改阈值。<a href="report.html#impact">英文完整报告</a>给出具体补证建议、样本量估计和逐条变化。</p><p><a href="changes.csv" download>下载 {r["changed_rows"]:,} 条变化</a> · <a href="decision.json">机器可读结果</a> · <a href="DATA-NOTICE.txt">数据来源与授权</a></p></main><footer>离线运行，不向服务器发送数据。</footer></body></html>"""
