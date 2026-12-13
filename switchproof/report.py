"""A standalone, offline release brief. Tables remain usable without JavaScript."""

from __future__ import annotations
from html import escape as esc

from .web import CSS, encode_json, fmt, page

NAMES = {
    "delta_cost_per_100": "Extra operating cost",
    "error_per_100": "Wrong automatic actions",
    "review_per_100": "Hand-offs to review",
}
NAMES_ZH = {
    "delta_cost_per_100": "相对原方案的额外成本",
    "error_per_100": "自动放行且判断错误",
    "review_per_100": "转人工复核",
}
STATES = {
    "pass": "Within limit",
    "fail": "Outside limit",
    "uncertain": "Not resolved",
    "thin": "Too few groups",
}
STATES_ZH = {
    "pass": "通过",
    "fail": "未通过",
    "uncertain": "区间未定",
    "thin": "样本不足",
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
JS = """const u=document.querySelector("#simcost"),v=document.querySelector("#volume"),o=document.querySelector("#sim");function recalc(){if(CFG.emptyEval){o.textContent="No evaluation rows available for cost simulation.";return}const err=Number(u.value),volume=Number(v.value);if(!u.value||!v.value||!Number.isFinite(err)||!Number.isFinite(volume)||err<0||volume<1||volume>100000000||err>1000000||!Number.isInteger(volume)){o.textContent="Enter a valid cost and whole traffic volume.";return}const per100=CFG.fee+CFG.ddReview*CFG.review+CFG.ddWrong*err;const d=volume*per100/100;o.textContent=Math.abs(d).toLocaleString(undefined,{maximumFractionDigits:1})+" "+CFG.unit+(d<0?" less":d>0?" more":" difference")+" at this volume."}u.addEventListener("input",recalc);v.addEventListener("input",recalc);recalc();"""


def scope(x):
    return "All cases" if x is None else esc(x)


def pretty_int(x):
    return f"{x:,}"


def signed(x):
    return "—" if x is None else f"{x:+,.2f}"


def _worst_blocked_gate(gates):
    blocked = [g for g in gates if g["status"] != "pass"]
    if not blocked:
        return None
    rank = {"fail": 0, "thin": 1, "uncertain": 2}
    return min(
        blocked,
        key=lambda g: (rank[g["status"]], -(g["planning_additional_groups"] or 0)),
    )


def _select_next_step(r):
    if r["calibration_reason"]:
        return (
            esc(r["calibration_reason"])
            + " Collect or redesign a separate calibration study first."
        )
    g = _worst_blocked_gate(r["gates"])
    if g is None:
        return "Run a limited canary with a rollback owner, a traffic cap, and live review-queue and automatic-error monitoring."
    s = scope(g["scope"])
    m = NAMES[g["metric"]].lower()
    more = g["planning_additional_groups"]
    if g["status"] == "fail":
        return f"Investigate {m} for {s}: even the lower bound exceeds the policy cap. Change the model or operating policy, then use a fresh holdout."
    if g["status"] == "thin":
        return f"{s} is underrepresented. Collect at least {more:,} additional independent groups there just to reach the minimum, then reassess precision."
    if more is not None:
        return f"Start with {s}: {m} is unresolved. At the current effect and variance, plan for roughly {more:,} additional independent groups there. This is a planning estimate, not a power guarantee."
    return f"Start with {s}. The estimate is too close to the {m} cap for a stable sample projection. Design a fresh study."


def _select_next_step_zh(r):
    if r["calibration_reason"]:
        return "校准集未满足分组样本量或误判/转人工限制，请先补充或重新设计独立的校准集。"
    g = _worst_blocked_gate(r["gates"])
    if g is None:
        return "预先约定的门槛均已通过：请在明确回滚负责人、流量上限与实时人工队列/误判监控的前提下开展小流量试跑。"
    s = esc(g["scope"] or "全部样本")
    m = NAMES_ZH[g["metric"]]
    more = g["planning_additional_groups"]
    if g["status"] == "fail":
        return f"优先排查「{s}」的{m}：置信区间下界已高于上限。请调整模型或运行策略后在全新评估集上复测。"
    if g["status"] == "thin":
        return f"「{s}」样本量不足：至少还需补充 {more:,} 个独立评估组以达到最小分组门槛。"
    if more is not None:
        return f"优先补充「{s}」的样本：「{m}」区间尚未跨过放行线。按当前方差粗略估计约需补充 {more:,} 个独立组（规划估计值，非统计功效承诺）。"
    return f"「{s}」的{m}点估计过于贴近放行上限，无法给出稳定的补样规模估计，建议重新设计研究方案。"


def _render_impact_cards(top, unit):
    blocks = []
    for a, b, name, measure in (
        ("base_wrong", "cand_wrong", "Wrong automatic actions", "per 100"),
        ("base_review", "cand_review", "Sent for review", "per 100"),
        ("base_cost", "cand_cost", "Operating cost", unit + " / 100"),
    ):
        val_a = top.get(a)
        val_b = top.get(b)
        if val_b is None or val_a is None:
            length = 0.0
        elif a != "base_cost":
            length = min(100.0, max(0.0, val_b))
        else:
            length = min(100.0, max(0.0, 100 * val_b / max(val_a, val_b, 1)))
        blocks.append(
            f'<article class="card"><span class="eyebrow">Challenger</span><h3>{name}</h3>'
            f'<div class="value">{fmt(val_b)} <i>{measure}</i></div>'
            f'<div class="track" aria-hidden="true"><span style="width:{length:.1f}%"></span></div>'
            f'<div class="small muted">Incumbent: {fmt(val_a)}</div></article>'
        )
    return "".join(blocks)


def _render_gate_rows(gates):
    rows = []
    for g in gates:
        start = g["metric"] == "delta_cost_per_100"
        classes = []
        if start:
            classes.append("divider")
        if g["status"] != "pass":
            classes.append("gate-blocked")
        cls_attr = f' class="{" ".join(classes)}"' if classes else ""
        rows.append(
            f'<tr{cls_attr}><td class="rowscope">{scope(g["scope"]) if start else ""}</td>'
            f'<td>{NAMES[g["metric"]]}</td><td class="num">{fmt(g["point"])}</td>'
            f'<td class="num">{fmt(g["low"])} to {fmt(g["high"])}</td>'
            f'<td class="num">{fmt(g["cap"])}</td><td class="num">{g["groups"]:,}</td>'
            f'<td><span class="status {g["status"]}">{STATES[g["status"]]}</span></td></tr>'
        )
    return "".join(rows)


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
    nextstep = _select_next_step(r)
    blocks = _render_impact_cards(top, unit)
    gate_rows = _render_gate_rows(gates)

    empty_eval = top.get("cand_wrong") is None or top.get("base_wrong") is None
    cfg = {
        "ddReview": 0.0 if empty_eval else (top["cand_review"] - top["base_review"]),
        "ddWrong": 0.0 if empty_eval else (top["cand_wrong"] - top["base_wrong"]),
        "fee": 100 * (c["challenger_fee"] - c["baseline_fee"]),
        "review": c["review"],
        "unit": c["unit"],
        "emptyEval": empty_eval,
    }

    sens = "".join(
        f'<tr><td class="num">{fmt(q["wrong_cost"])}</td><td class="num">{signed(q["delta_per_100"])}</td></tr>'
        for q in r["sensitivity"]
    )
    failrows = "".join(
        f'<tr><td>{esc(q["slice"])}</td><td>{esc(q["truth"])}</td><td>{esc(q["classified_as"])}</td><td class="num">{q["rows"]}</td></tr>'
        for q in r["new_errors"]
    )
    if not failrows:
        failrows = '<tr><td colspan="4">No newly introduced automatic errors observed.</td></tr>'
    grid = "".join(
        f'<tr><td class="num">{v["threshold"]:.3g}</td><td class="num">{signed(v["delta_cost_per_100"])}</td><td class="num">{fmt(v["max_operational_excess"])}</td><td>{"Eligible" if v["eligible"] else "Not eligible"}</td></tr>'
        for v in r["calibration_grid"]
    )
    examples = "".join(
        f"<tr><td><code>{esc(v['case_id'])}</code><br><small>Group {esc(v['group_id'])}</small></td><td>{esc(v['truth'])}</td><td>{esc(v['baseline'])}<br><small>{esc(str(v['baseline_action']))} · score {fmt(v['baseline_score'])}</small></td><td>{esc(v['challenger'])}<br><small>{esc(str(v['challenger_action']))} · score {fmt(v['challenger_score'])}</small></td></tr>"
        for v in r["paired_failure_traces"]
    )
    if not examples:
        examples = '<tr><td colspan="4">No newly introduced automatic errors observed.</td></tr>'
    trace_open = " open" if (d != "CANARY" and r["paired_failure_traces"]) else ""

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
    sim_disabled = " disabled" if empty_eval else ""
    body = f"""
<section class="hero"><div><span class="eyebrow">{esc(p["study"])}</span><h1>{label}</h1><p>{sub}</p><span class="pill {d}">{d.replace("_", " ")}</span></div><div class="hero-aside"><b>{pretty_int(n["groups"])}</b><small>independent evaluation groups · {pretty_int(n["rows"])} rows</small><b>{passed}/{len(gates)}</b><small>predeclared guardrails cleared</small></div></section>
<nav class="nav" aria-label="Decision brief"><a href="decision.zh.html" lang="zh-CN">中文结论</a><a href="#impact">Impact</a><a href="#gates">Guardrails</a><a href="#cost">Cost assumptions</a><a href="#cases">Review cases</a><a href="#receipt">Evidence receipt</a></nav>
<section class="section" id="impact"><span class="eyebrow">01 / The decision</span><h2>What changes if we switch?</h2><p>{esc(p["baseline"])} → <b>{esc(p["challenger"])}</b>. Each independent source counts equally; repeated observations share its weight. Figures below are per 100, not raw row counts.</p><div class="cards">{blocks}</div><p class="notice"><b>Next move.</b> {nextstep}</p></section>
<section class="section" id="gates"><span class="eyebrow">02 / Evidence, not averages</span><h2>Which conditions cleared?</h2><p>Every cap must clear its entire simultaneous {100 * p["confidence"]:.1f}% interval. The cost cap applies to the <em>difference</em> from the incumbent; the other caps apply to the challenger. Negative cost difference is better.</p><div class="scroll" tabindex="0" aria-label="Scrollable decision guardrail table"><table><thead><tr><th>Population</th><th>Per 100</th><th class="num">Estimate</th><th class="num">Interval</th><th class="num">Cap ≤</th><th class="num">Groups</th><th>Decision</th></tr></thead><tbody>{gate_rows}</tbody></table></div><p class="small muted">Minimum {p["minimum_groups"]:,} groups per population. Not separately gated: {", ".join(esc(x) for x in r["not_gated_slices"]) or "none"}.</p></section>
<section class="section" id="cost"><span class="eyebrow">03 / Unit economics</span><h2>What if a mistake costs more?</h2><p>These are scenario assumptions, not booked savings. Both operating thresholds stay fixed; changing the numbers here does <b>not</b> change the release decision.</p><div class="columns"><div class="box whatif"><h3>Cost rehearsal</h3><div class="inline"><label>Wrong action <input id="simcost" type="number" step="any" min="0" max="1000000" value="{c["wrong"]}"{sim_disabled}></label><label>Case volume <input id="volume" type="number" min="1" max="100000000" step="1" value="1000"{sim_disabled}></label></div><p class="sim" id="sim" aria-live="polite">See the scenarios beside this calculator.</p><small>Review costs {fmt(c["review"])} {unit}; per-case inference charges are {fmt(c["baseline_fee"])} / {fmt(c["challenger_fee"])}.</small></div><div class="box"><h3>Fixed sensitivity table</h3><table><thead><tr><th class="num">Cost per wrong action</th><th class="num">Cost Δ / 100</th></tr></thead><tbody>{sens}</tbody></table></div></div></section>
<section class="section" id="cases"><span class="eyebrow">04 / Failure analysis</span><h2>Where to look first.</h2><p>Most frequent new automatic errors, measured in raw rows. A previously reviewed or correct row now has a wrong automatic action. Translations here are not independent evidence.</p><div class="scroll" tabindex="0" aria-label="Error examples by label"><table><thead><tr><th>Slice</th><th>Expected</th><th>Routed to</th><th class="num">Rows</th></tr></thead><tbody>{failrows}</tbody></table></div><details{trace_open}><summary>Trace the same case before and after the switch</summary><p class="small">One case per frequent new error, selected by lowest opaque case ID, not hand-picked. Scores are rankings; use each model’s own threshold.</p><div class="scroll" tabindex="0" aria-label="Paired failure trace table"><table><thead><tr><th>Case</th><th>True label</th><th>Incumbent route</th><th>Challenger route</th></tr></thead><tbody>{examples}</tbody></table></div></details><p><a href="changes.csv" download>Download {r["changed_rows"]:,} changed rows (CSV)</a></p><details><summary>Full transition matrix</summary><div class="scroll" tabindex="0" aria-label="Full transition matrix"><table><thead><tr><th>Incumbent ↓ / Challenger →</th><th class="num">Correct</th><th class="num">Wrong</th><th class="num">Review</th></tr></thead><tbody>{trans}</tbody></table></div></details></section>
<section class="section" id="receipt"><span class="eyebrow">05 / Receipt</span><h2>Make the call reproducible.</h2><p class="notice">{proof}</p><p>Incumbent threshold: {r["thresholds"]["baseline"]:.3g}. Challenger threshold: {r["thresholds"]["challenger"]:.3g}, selected on {r["split_counts"]["calibration"]["groups"]:,} separate calibration groups. Scores rank predictions; they need not be probabilities. At the threshold an action is automatic.</p><details><summary>Calibration operating points</summary><div class="scroll" tabindex="0" aria-label="Calibration operating points"><table><thead><tr><th class="num">Threshold</th><th class="num">Cost Δ / 100</th><th class="num">Largest cap overage</th><th>Calibration verdict</th></tr></thead><tbody>{grid}</tbody></table></div></details>
<details><summary>How to interpret this study</summary><p>The interval uses paired source-group losses and simultaneous empirical Bernstein bounds. Its guarantee assumes independent, representative groups and a fixed policy. It does not cover dataset shift, reviewer quality, missing labels or repeated tuning on the holdout. Revalidate against your traffic with a new sample. Referral includes its assumed downstream cost but is not counted as an automatic error.</p></details>
<p><a href="decision.json">Machine-readable decision</a> &nbsp; · &nbsp; <a href="manifest.json">Integrity manifest</a> · <a href="DATA-NOTICE.txt">Data attribution</a></p><p class="small muted">Run <code>python3 -m switchproof verify BUNDLE</code> to verify local file hashes. Hashes detect changes; they are not signatures.</p></section>"""
    return page(
        f'{esc(p["study"])} · Switchproof decision',
        body,
        lang="en",
        skip_href="#main",
        skip_label="Skip to decision",
        header_right='<span class="meta">Release evidence / V1</span>',
        footer="Switchproof · Runs entirely on your computer · No runtime network requests.",
        script=f"const CFG={encode_json(cfg)};{JS}",
    )


def render_zh(r):
    p = r["policy"]
    t = r["summaries"][0]
    c = p["costs"]
    s = r["split_counts"]
    d = r["decision"]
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
    rows = []
    for g in r["gates"]:
        start = g["metric"] == "delta_cost_per_100"
        classes = []
        if start:
            classes.append("divider")
        if g["status"] != "pass":
            classes.append("gate-blocked")
        cls_attr = f' class="{" ".join(classes)}"' if classes else ""
        rows.append(
            f'<tr{cls_attr}><td class="rowscope">{esc(g["scope"] or "全部") if start else ""}</td>'
            f'<td>{NAMES_ZH[g["metric"]]}</td><td class="num">{fmt(g["point"])}</td>'
            f'<td class="num">{fmt(g["low"])} 到 {fmt(g["high"])}</td>'
            f'<td class="num">{fmt(g["cap"])}</td><td class="num">{g["groups"]:,}</td>'
            f'<td><span class="status {g["status"]}">{STATES_ZH[g["status"]]}</span></td></tr>'
        )
    cards = "".join(
        f'<article class="card"><h3>{name}</h3><div class="value">{fmt(t.get(a))} <i>→</i> {fmt(t.get(b))}</div></article>'
        for name, a, b in (
            ("自动误判 / 百例", "base_wrong", "cand_wrong"),
            ("转人工 / 百例", "base_review", "cand_review"),
            ("假定成本 / 百例", "base_cost", "cand_cost"),
        )
    )
    scenarios = "".join(
        f'<tr><td class="num">{fmt(z["wrong_cost"])}</td><td class="num">{signed(z["delta_per_100"])}</td></tr>'
        for z in r["sensitivity"]
    )
    next_zh = _select_next_step_zh(r)
    body = f"""
<section class="hero"><div><span class="eyebrow">{esc(p["study"])}</span><h1>{titles[d]}</h1><p>{reasons[d]}</p><span class="pill {d}">{d.replace("_", " ")}</span></div><div class="hero-aside"><b>{s["evaluation"]["groups"]:,}</b><small>独立评估组；共 {s["evaluation"]["rows"]:,} 条模型输出对。</small></div></section>
<section class="section"><h2>换了以后，谁会受影响？</h2><p>左边是现用的 {esc(p["baseline"])}，右边是候选 {esc(p["challenger"])}。每个独立来源的权重相同；同一来源的多条记录平分权重。</p><div class="cards">{cards}</div><p class="notice"><b>下一步建议：</b>{next_zh}</p></section>
<section class="section"><h2>具体卡在哪里？</h2><p>各项指标按每百例计算。只有整个同时 {100 * p["confidence"]:.1f}% 区间都在上限以内才会放行。成本是相对变化，其余两项是候选方案的绝对发生率。</p><div class="scroll" tabindex="0" aria-label="可滚动门槛表"><table><thead><tr><th>范围</th><th>门槛</th><th class="num">估计</th><th class="num">区间</th><th class="num">上限</th><th class="num">独立组</th><th>判断</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div><p class="small muted">每个范围至少需要 {p["minimum_groups"]:,} 个独立评估组。未单独设门槛的分组：{", ".join(esc(x) for x in r["not_gated_slices"]) or "无"}。</p></section>
<section class="section"><h2>一次误判到底值多少？</h2><p>假设复核成本为 {fmt(c["review"])}，改变误判的代价，保持已经选定的阈值不动。负数表示更省；这是假设下的差值，不是实际节省。</p><div class="scroll" tabindex="0" aria-label="敏感性假设表"><table><thead><tr><th class="num">单次自动误判的假定成本</th><th class="num">候选相对原方案的成本差 / 百例</th></tr></thead><tbody>{scenarios}</tbody></table></div></section>
<p class="notice">评估依赖独立、能代表真实业务的分组，不能排除上线后的分布漂移。不要反复根据同一评估集改阈值。<a href="report.html#impact">英文完整报告</a>给出逐条变化追踪与完整状态转移矩阵。</p>
<p><a href="changes.csv" download>下载 {r["changed_rows"]:,} 条变化</a> · <a href="decision.json">机器可读结果</a> · <a href="DATA-NOTICE.txt">数据来源与授权</a></p>"""
    return page(
        f'{esc(p["study"])} · 切换决策',
        body,
        lang="zh-CN",
        skip_href="#main",
        skip_label="跳到结论",
        header_right='<a href="report.html" lang="en">Full English report</a>',
        footer="离线运行，不向服务器发送数据。",
    )
