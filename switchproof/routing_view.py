"""Operations brief. Standalone export intentionally contains no ticket identifiers."""

from __future__ import annotations
from html import escape as e
from .contracts import dump, sha
from .web import CSS, fmt, fmt_range, page

LOOK = """
:root {
  --ink: #142c3b;
  --paper: #f3f5f5;
  --surface: #fff;
  --muted: #48606b;
  --line: #c6d1d6;
  --aqua: #c1e7f2;
  --accent: #194e69;
  --focus: #994e20;
}

header {
  border-bottom-color: #becdd4;
}

.hero {
  background: #143347;
}

.hero p,
.hero-aside small {
  color: #deedf2;
}

.hero-aside {
  border-color: #618195;
}

.eyebrow {
  color: #47657a;
}

.hero .eyebrow {
  color: #b3d9ec;
}

.hero h1 {
  font-size: clamp(36px, 5.8vw, 68px);
}

.strong-amber {
  background: #feecd0;
  border-left-color: #8c5524;
}

.guidance p {
  margin: 10px 0;
}

.critical {
  background: #fdf0e4;
}

.r-label {
  font-weight: 600;
}

.ops-table caption {
  text-align: left;
  font-size: 13px;
  color: var(--muted);
  padding: 0 0 8px;
}

.evidence-owner {
  margin-top: 6px;
  font-size: 14px;
  color: var(--muted);
}

.ops-nav {
  display: flex;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
}

.ops-proof {
  overflow-wrap: anywhere;
}

.info {
  background: #dfeef3;
  border-left: 3px solid #658e9e;
  padding: 11px 15px;
  border-radius: 0 7px 7px 0;
}
"""
LABEL = {
    "wrong_per_100": ("Wrong automatic routes", "自动错分"),
    "extra_cost_per_100": ("Extra paired cost", "成对成本增量"),
    "missing_label_per_100": ("No audited destination", "缺少独立审定"),
    "unavailable_incumbent_per_100": (
        "Incumbent output unavailable",
        "原方案结果不可用",
    ),
    "unavailable_candidate_per_100": ("Candidate output unavailable", "候选结果不可用"),
}
LANG_STATUS = {
    "thin": ("Too few groups", "样本不足"),
    "uncertain": ("Not resolved", "区间未定"),
    "fail": ("Outside cap", "明确超限"),
    "pass": ("Within cap", "通过"),
}


def span(a, b):
    return fmt_range(a, b, sep="–")


def best_load(d):
    return max(
        d["load"],
        key=lambda x: (
            x["candidate_excess_minutes"],
            x["candidate_minutes"] - x["net_minutes"],
        ),
    )


def call(d, i):
    def t(en, zh):
        return (en, zh)[i]

    state = d["decision"]
    if state == "STOP_CAPACITY":
        h = best_load(d)
        loc = e(h["block"]) + " · " + e(h["team"])
        over = h["candidate_excess_minutes"]
        extra = t(
            f" Reserve at least <b>{over:,} additional net minutes</b> in that block before another review, or change the routing policy and retest it on fresh tickets.",
            f" 复核前先在这班补足<b>至少 {over:,} 分钟</b>可用人工时间；如改路由政策，重新采独立工单验证。",
        )
        old = (
            t(
                f"The incumbent would also exceed this budget ({h['baseline_minutes']:,} minutes); switching alone does not fix it.",
                f"原方案也会超预算（需要 {h['baseline_minutes']:,} 分钟）；单纯换路由不能解决。",
            )
            if h["baseline_excess_minutes"]
            else t(
                "The incumbent fits this particular block.", "原方案在这个班次能容纳。"
            )
        )
        return t("This shift lacks review time.", "这个班次的人审不够。"), t(
            f"<b>{loc}</b>: {h['candidate_reviews']:,} expected reviews × {h['minutes_each']:,} minutes = <b>{h['candidate_minutes']:,} minutes</b>. The plan has {h['net_minutes']:,} net minutes after ordinary work. {old}{extra}",
            f"<b>{loc}</b>：候选需 {h['candidate_reviews']:,} 次人工复核，每次 {h['minutes_each']:,} 分钟，共 <b>{h['candidate_minutes']:,} 分钟</b>；扣除日常工作，本班只有 {h['net_minutes']:,} 分钟。{old}{extra}",
        )
    if state == "STOP_RESULTS":
        g = next(
            x
            for x in d["gates"]
            if x["metric"] == "unavailable_candidate_per_100" and x["status"] == "fail"
        )
        a = d["model_actions"]["candidate"]
        count = a["error"] + a["absent"]
        lo = span(g["low"], g["high"])
        cap = fmt(g["cap"])
        return t(
            "Too many candidate outputs are unavailable.", "候选结果缺失太多。"
        ), t(
            f"{count:,} results were absent or declared errors. The {lo} per 100 interval exceeds the {cap} frozen cap. Have the ML owner repair collection or the failed job and freeze a fresh matched export. Label adjudication cannot solve this.",
            f"有 {count:,} 次无回执或明确错误，每百次区间 {lo} 超过冻结上限 {cap}。请 ML 负责人先修采集或失败任务，再冻结新的匹配导出。补标签不能修复结果缺失。",
        )
    if state == "STOP_QUALITY":
        failing = [
            g
            for g in d["gates"]
            if g["status"] == "fail"
            and g["metric"] in ("wrong_per_100", "extra_cost_per_100")
        ]
        g = sorted(
            failing,
            key=lambda x: (x["metric"] != "wrong_per_100", -(x["low"] - x["cap"])),
        )[0]
        m = LABEL[g["metric"]][i]
        loc = e(g["scope"] or t("All tickets", "全体工单"))
        pair = span(g["low"], g["high"])
        cap = fmt(g["cap"])
        return t("Hold the routing change.", "暂缓切换路由。"), t(
            f"{loc}: {m.lower()} sits in {pair} per 100, above the frozen {cap} cap. Keep the existing policy. Ask the ML owner to inspect the private confirmed examples and plan new evidence.",
            f"{loc}：{m}区间为每百次 {pair}，超过冻结上限 {cap}。保留原方案，交由 ML 负责人查明私有错误清单里的案例，再作新评估。",
        )
    if state == "AUDIT":
        if any(
            g["metric"] == "unavailable_incumbent_per_100" and g["status"] == "fail"
            for g in d["gates"]
        ):
            return t("The comparison is incomplete.", "原方案证据不完整。"), t(
                "The incumbent output cap clearly failed. Recover the original paired result export or replay both orchestrations on a fresh shared roster. Filling in truth labels will not restore missing incumbent evidence.",
                "原方案的结果不可用比例明确超限。找回原方案成对结果，或用新名册重跑两边。补真值不能找回缺失的原方案。",
            )
        n = d["support"]["unknown"]
        p = next((g for g in d["gates"] if g["status"] != "pass"), None)
        reason = ""
        if p:
            where = e(p["scope"] or t("all tickets", "全体工单"))
            label = LABEL[p["metric"]][i]
            reason = t(
                f" First unresolved guardrail: {label.lower()} ({where}).",
                f" 先看未通过证据判定的 {where} · {label}。",
            )
        msg = (
            t(
                f"Give the blind worksheet to a separate auditor: {n:,} tickets have no approved route reference. Do not copy the current Group as truth, and do not retune on this holdout.",
                f"仍有 {n:,} 张工单没有独立审定。把盲审表交给审核人；不要把系统当前 Group 当真值，也不要在同一测试集上改阈值。",
            )
            if n
            else t(
                "Check the blocked reception or precision gate, then collect a fresh representative sample. A complete audit is not automatically enough.",
                "核对结果接收率和样本精度，再收集新的代表性样本。标签填齐并不等于能放行。",
            )
        )
        return t("Evidence is incomplete.", "证据还不够。"), msg + reason
    return t("Ready for a pilot review.", "可以提交试跑评审。"), t(
        "The declared data and staffing gates cleared. Ask the support operations owner to record a monitored pilot and an abort plan in the actual change ticket. Switchproof neither approves it nor sends traffic.",
        "已满足本次样本和班表下的门槛。请客服运营负责人在变更单中记录小流量试跑、监测和停止条件。这里没有批准上线，也不会发送流量。",
    )


def render(d, chinese=False):
    i = int(chinese)

    def t(en, zh):
        return (en, zh)[i]

    loc = t("en", "zh-CN")
    p = d["plan"]
    n = d["support"]
    b = d["model_actions"]["baseline"]
    c = d["model_actions"]["candidate"]
    ar = b["review"] + b["error"] + b["absent"]
    br = c["review"] + c["error"] + c["absent"]
    headline, next_move = call(d, i)
    main_class = {
        "STOP_CAPACITY": "fail",
        "STOP_QUALITY": "fail",
        "STOP_RESULTS": "fail",
        "AUDIT": "uncertain",
        "PILOT_REVIEW": "pass",
    }[d["decision"]]
    origin = (
        t("Rehearsal only", "仅供回放")
        if d["evidence_origin"] == "rehearsal"
        else t("Declared historical export", "申报的历史导出")
    )
    rows = []
    for x in sorted(
        d["load"], key=lambda x: (-x["candidate_excess_minutes"], x["block"], x["team"])
    ):
        exceed = x["candidate_excess_minutes"]
        spare = max(0, x["net_minutes"] - x["candidate_minutes"])
        spare_note = (
            ""
            if exceed
            else f' <small class="muted">({t(f"+{spare:,} min spare", f"余 {spare:,} 分钟")})</small>'
        )
        rows.append(
            f'<tr class="{"critical" if exceed else ""}"><td class="r-label">{e(x["block"])}</td><td>{e(x["team"])}</td><td class="num">{x["attempts"]:,}</td><td class="num">{x["baseline_reviews"]:,} / {x["baseline_minutes"]:,}</td><td class="num">{x["candidate_reviews"]:,} / {x["candidate_minutes"]:,}</td><td class="num">{x["net_minutes"]:,}</td><td class="num"><span class="status {"fail" if exceed else "pass"}">{exceed:,} {t("min", "分钟")}</span>{spare_note}</td></tr>'
        )

    def _format_scope_gate_rows(scope_gates):
        out_rows = []
        previous = -1
        for g in scope_gates:
            scope_val = g["scope"]
            is_first = previous != scope_val
            classes = []
            if is_first:
                classes.append("divider")
            if g["status"] != "pass":
                classes.append("critical")
            cl = " ".join(classes)
            prev = e(scope_val or t("All tickets", "全体工单")) if is_first else ""
            out_rows.append(
                f'<tr class="{cl}"><td class="rowscope">{prev}</td><td>{LABEL[g["metric"]][i]}</td><td class="num">{span(g["observed_low"], g["observed_high"])}</td><td class="num">{span(g["low"], g["high"])}</td><td class="num">{fmt(g["cap"])}</td><td class="num">{g["groups"]:,}</td><td><span class="status {g["status"]}">{LANG_STATUS[g["status"]][i]}</span></td></tr>'
            )
            previous = scope_val
        return "".join(out_rows)

    scope_order = []
    gates_by_scope = {}
    for g in d["gates"]:
        sc = g["scope"]
        if sc not in gates_by_scope:
            scope_order.append(sc)
            gates_by_scope[sc] = []
        gates_by_scope[sc].append(g)

    fold_passing_teams = len(d["gates"]) > 15 and any(
        g["status"] != "pass" for g in d["gates"]
    )
    primary_gates = []
    folded_gates = []
    folded_team_count = 0
    for sc in scope_order:
        sc_gates = gates_by_scope[sc]
        all_clear = sc is not None and all(g["status"] == "pass" for g in sc_gates)
        if fold_passing_teams and all_clear:
            folded_team_count += 1
            folded_gates.extend(sc_gates)
        else:
            primary_gates.extend(sc_gates)

    gates_html = _format_scope_gate_rows(primary_gates)
    folded_gates_html = ""
    if folded_gates:
        folded_summary = t(
            f"Show {folded_team_count} fully passing team scopes ({len(folded_gates)} cleared gates)",
            f"展开其余 {folded_team_count} 个全部达标的人工组（共 {len(folded_gates)} 项通过门槛）",
        )
        folded_gates_html = (
            f'<details><summary>{folded_summary}</summary>'
            f'<div class="scroll" tabindex="0" aria-label="{t("Passing team guardrails", "已达标人工组指标表")}">'
            f'<table><thead><tr><th>{t("Scope", "范围")}</th><th>{t("Per 100", "每百例")}</th><th class="num">{t("Observed range", "观察范围")}</th><th class="num">{t("Simultaneous bounds", "同时区间")}</th><th class="num">{t("Cap ≤", "上限 ≤")}</th><th class="num">{t("Groups", "来源组")}</th><th>{t("Decision", "判定")}</th></tr></thead>'
            f'<tbody>{_format_scope_gate_rows(folded_gates)}</tbody></table></div></details>'
        )

    errors = "".join(
        f'<tr><td>{e(x["team"])}</td><td>{e(x["expected"])}</td><td>{e(x["candidate"])}</td><td class="num">{x["tickets"]:,}</td></tr>'
        for x in d["new_wrong_patterns"]
    )
    if not errors:
        errors = f'<tr><td colspan="4">{t("No newly observed wrong automatic route among audited tickets.", "已审定工单中未观察到新增自动误分。")}</td></tr>'
    source_note = t(
        "This file contains aggregate observations only. Ticket identifiers and the blind worksheets are not included in the shareable report.",
        "这份报告只有汇总，不含工单标识或盲审工作表；可以把盲审表留在团队内部。",
    )

    def observed_wrong(arm):
        q = d["wrong_counts"][arm]
        if q["confirmed"] == q["possible_max"]:
            return f"{q['confirmed']:,}"
        return f"{q['confirmed']:,}–{q['possible_max']:,}"

    wrong_comparison = t(
        f"Automatic wrong routes across the same attempted tickets: {observed_wrong('baseline')} incumbent vs {observed_wrong('candidate')} candidate. A range gives all possible completions of the missing labels, not a production estimate.",
        f"同一批尝试的自动错分：原方案 {observed_wrong('baseline')} 次，候选 {observed_wrong('candidate')} 次。若显示范围，是缺失标签所有可能结果，不是生产预测。",
    )
    confidence_pct = 100 * p["risk"]["confidence"]
    min_groups_req = p["risk"]["minimum_groups"]
    interval_rule = t(
        f"Simultaneous {confidence_pct:.1f}% family-wide bounds; minimum {min_groups_req:,} independent source groups per scope. Observed range spans all possible completions of unknown labels; a gate clears only when the upper simultaneous bound ≤ Cap.",
        f"采用 {confidence_pct:.1f}% 同时置信区间，每个范围至少需要 {min_groups_req:,} 个独立来源组。“观察范围”反映未审定工单的所有可能真值，“同时区间”叠加有限样本不确定性；仅当同时区间上界 ≤ 上限时判定通过。",
    )
    fixture = (
        f'<p class="notice">{e(d["provenance"])}</p>' if d.get("provenance") else ""
    )
    body = f'''
<section class="hero"><div><span class="eyebrow">{e(p["study"])}</span><h1>{headline}</h1><p>{e(p["incumbent"]["version"])} → {e(p["candidate"]["version"])}</p><span class="pill {main_class}">{d["decision"].replace("_", " ")}</span> <span class="pill uncertain">{origin}</span></div><div class="hero-aside"><b>{n["attempts"]:,}</b><small>{t("attempted tickets, including missing outputs", "次尝试，含缺失结果")}</small><b>{ar:,} → {br:,}</b><small>{t("tickets sent to a human", "交由人工复核的次数")}</small></div></section>
<nav class="nav" aria-label="{t("Report sections", "报告目录")}"><a href="#move">{t("Next step", "下一步")}</a><a href="#staff">{t("Staffing", "人工容量")}</a><a href="#confidence">{t("Routing evidence", "误分证据")}</a><a href="#audit">{t("Audit handoff", "审定交接")}</a><a href="#pin">{t("Receipt", "回执")}</a><a lang="{t("zh-CN", "en")}" href="{t("review.zh.html", "review.html")}">{t("中文", "English")}</a></nav>
<section class="section guidance" id="move"><span class="eyebrow">01 / {t("The change ticket", "变更决策")}</span><h2>{t("What should the owner do?", "负责人下一步做什么？")}</h2><p class="notice strong-amber">{next_move}</p><p class="evidence-owner">{t("Owner role", "负责角色")}: {e(p["owner_role"])} · {t("Decision support only. Never a deployment.", "仅用于决策，不会部署。")}</p>{fixture}</section>
<section class="section" id="staff"><span class="eyebrow">02 / {t("Physical workload", "实际工作量口径")}</span><h2>{t("Compare shifts, not just the total.", "不能只看合计，要看每个班次。")}</h2><p>{t("Each team’s review minutes equal its physical referrals times the declared minutes per review. The net budget excludes ordinary backlog; leftover time elsewhere does not rescue this block.", "每组人工分钟 = 本班需转人工次数 × 单次时长。可用分钟是扣除日常工作的余量，不能用别班或别组的空闲时间抵消。")}</p><div class="scroll" tabindex="0" aria-label="{t("Scrollable staffing table", "可滚动班表")}"><table class="ops-table"><caption>{t("Counterfactual load on recorded arrivals; no wait-time or throughput forecast.", "只回放这批工单到达时的反事实负载，不预测等待时间或处理速度。")}</caption><thead><tr><th>{t("Block", "班次")}</th><th>{t("Review team", "人工组")}</th><th class="num">{t("Attempts", "尝试")}</th><th class="num">{t("Incumbent (tickets / total min)", "原方案（单数 / 总分钟）")}</th><th class="num">{t("Candidate (tickets / total min)", "候选（单数 / 总分钟）")}</th><th class="num">{t("Net min", "净分钟")}</th><th class="num">{t("Shortfall", "缺口")}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div><p class="small muted">{t("Fallback includes explicit referrals and all unavailable outputs. Staff spend due to repairing wrong automatic routes is excluded from this staffing table and accounted for only by the declared consequence cost.", "转人工含明确复核和不可用结果。本表不含补救错分的人工，错分只按设定的后果成本估计。")}</p></section>
<section class="section" id="confidence"><span class="eyebrow">03 / {t("Trusted outcomes", "审定结果")}</span><h2>{t("When do we know enough?", "什么时候证据够？")}</h2><p class="info">{wrong_comparison}</p><p>{n["audited"]:,} {t("audited", "已审定")} · {n["unknown"]:,} {t("unknown", "未知")} · {n["source_groups"]:,} {t("declared source groups", "个声明来源组")}.</p><p>{t("Unreviewed truth does not default to correct. Both observed possibilities and simultaneous bounds use the same attempted tickets. Capacity above uses actual row counts; this table weights source groups equally.", "未审定不当作正确。观察范围和同时区间都含完整尝试。上面的人审容量按实际行数；此处按来源组等权。")} {interval_rule}</p><div class="scroll" tabindex="0" aria-label="{t("Scrollable outcome table", "可滚动指标表")}"><table><thead><tr><th>{t("Scope", "范围")}</th><th>{t("Per 100", "每百例")}</th><th class="num">{t("Observed range", "观察范围")}</th><th class="num">{t("Simultaneous bounds", "同时区间")}</th><th class="num">{t("Cap ≤", "上限 ≤")}</th><th class="num">{t("Groups", "来源组")}</th><th>{t("Decision", "判定")}</th></tr></thead><tbody>{gates_html}</tbody></table></div>{folded_gates_html}<p class="small muted">{t("Assumed cost per wrong automatic route", "一次自动错分的假定成本")}: {p["cost"]["wrong_route"]}; {t("per referral", "一次人工复核")}: {p["cost"]["review"]} {e(p["cost"]["unit"])}. {t("Not observed savings.", "不是实际节省。")}</p></section>
<section class="section" id="audit"><span class="eyebrow">04 / {t("Hand off", "交接")}</span><h2>{t("Start with these newly wrong routes.", "先查这些新增错分。")}</h2><p>{t("These are audited cases where the candidate automatically routed a ticket wrong and the incumbent either referred or got it right. Never infer errors for unadjudicated tickets.", "仅列已审定案例：候选自动错分，而原方案原本转人工或分对。未审定的工单不会被强行认定为错。")}</p><div class="scroll" tabindex="0" aria-label="{t("Newly wrong routes table", "新增错分案例表")}"><table><thead><tr><th>{t("Review team", "人工组")}</th><th>{t("Audited destination", "审定目的组")}</th><th>{t("Candidate route", "候选分组")}</th><th class="num">{t("Tickets", "数量")}</th></tr></thead><tbody>{errors}</tbody></table></div><p class="notice">{source_note}</p></section>
<section class="section ops-proof" id="pin"><span class="eyebrow">05 / {t("Operator receipt", "操作回执")}</span><h2>{t("Keep the exact version and staffing plan.", "保留同一版本和班表。")}</h2><p>{t("Lock SHA-256", "冻结摘要")} <code>{e(str(d["lock_sha256"]))}</code></p><p>{t("A matching digest binds the declared policy and bytes, not who approved them or when somebody first saw the labels. Intervals assume independently representative groups; a rehearsal, desk assignment, or simulated budget is not actual traffic.", "摘要绑定声明的政策与输入字节，不证明谁授权或何时看过标签。区间假定来源组独立且具代表性；回放和模拟班表不代表实际流量。")}</p><a href="decision.json">{t("Machine-readable summary", "机器可读摘要")}</a> · <a href="DATA-NOTICE.txt">{t("Data notice", "数据来源")}</a></section>'''
    return page(
        f'{e(p["study"])} · Switchproof',
        body,
        lang=loc,
        extra_css=LOOK,
        skip_href="#main",
        skip_label=t("Skip to the decision", "跳至结论"),
        header_right=f'<span class="meta">{t("Ticket routing / 3.0", "工单路由 / 3.0")}</span>',
        footer=t("Switchproof · Your evidence stays local", "Switchproof · 仅本机处理证据"),
    )


def report(d, attribution):
    files = {
        "decision.json": dump(d),
        "review.html": render(d).encode(),
        "review.zh.html": render(d, True).encode(),
        "DATA-NOTICE.txt": attribution.encode(),
    }
    files["SHA256.json"] = dump({name: sha(v) for name, v in sorted(files.items())})
    return files
