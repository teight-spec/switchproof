"""Prepare a privacy-minimal, bilingual review dossier from a validated ledger."""

from __future__ import annotations
from html import escape as e
from .contracts import dump, sha
from .web import CSS, fmt, fmt_range, page

MORE_CSS = """
.timeline {
  list-style: none;
  border-left: 2px solid #b8c7b6;
  margin: 16px 0 18px 8px;
  padding: 0 0 0 22px;
}

.timeline li {
  position: relative;
  margin: 0 0 12px;
  padding: 16px 19px;
  border: 1px solid var(--line);
  border-radius: 13px;
  background: var(--surface);
}

.timeline li::before {
  position: absolute;
  content: "";
  inset: 22px auto auto -31px;
  width: 15px;
  height: 15px;
  background: #5f8f79;
  outline: 4px solid var(--paper);
  border-radius: 100%;
}

.timeline h3 {
  margin: 0;
  color: var(--ink);
  font-size: 18px;
}

.timeline p {
  margin: 6px 0 0;
  font-size: 14px;
  color: var(--muted);
}

.date {
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

.empty {
  border: 1px dashed #9bac9b;
  border-radius: 10px;
  padding: 18px;
  color: var(--muted);
}

.subheading {
  font-size: 18px;
  margin: 22px 0 8px;
}

.info {
  padding: 14px 18px;
  border-radius: 9px;
  background: #e6eee1;
}

.disposition {
  margin: 16px 0 4px;
  padding: 13px 16px;
  background: #fff8dc;
  color: #344331;
  border-radius: 10px;
}

.details-table th {
  vertical-align: bottom;
}

.proofgrid {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0 20px;
}

.proofgrid dt,
.proofgrid dd {
  margin: 0;
  padding: 9px 0;
  border-bottom: 1px solid var(--line);
}

.proofgrid dt {
  font-weight: 600;
}

@media (max-width: 600px) {
  .proofgrid {
    grid-template-columns: 1fr;
  }

  .proofgrid dt {
    border-bottom: 0;
    padding-bottom: 2px;
  }

  .proofgrid dd {
    padding-top: 0;
  }
}
"""
TITLE = {
    "HOLD": ("Do not promote.", "不要推广。"),
    "READY_FOR_CANARY": ("Ready for a limited canary.", "可以安排小流量试跑。"),
    "MORE_EVIDENCE": ("Not enough evidence.", "证据还不够。"),
    "WAITING": ("Collect the next window.", "等待下一阶段数据。"),
}
ACTION = {
    "wrong_per_100": ("Wrong automatic actions", "自动误判"),
    "review_per_100": ("Referred to review", "转人工"),
    "extra_cost_per_100": ("Paired extra cost", "成对成本增量"),
    "late_or_failed_per_100": (
        "Late, failed or unobserved attempts",
        "超时、失败或无回执",
    ),
    "missing_label_per_100": ("Unresolved labels", "未及时获得标签"),
}
ORIGIN = {
    "shadow": ("Declared shadow export", "申报的影子流量导出"),
    "replay": ("Replay only", "仅为回放"),
    "synthetic": ("Generated test only", "仅为生成测试"),
}
STATUS = {
    "pass": ("Pass", "通过"),
    "fail": ("Fail", "未通过"),
    "thin": ("Too few groups", "分组样本不足"),
    "uncertain": ("Unresolved", "区间未定"),
    "planned": ("Planned", "待采集"),
    "captured": ("Capture sealed", "已冻结请求"),
    "closed": ("Closed", "已结案"),
}
REVIEWS = {
    "accept-for-canary": ("Limited canary accepted", "已记录小流量试跑接受"),
    "hold": ("Hold recorded", "已记录暂缓"),
    "request-new-evidence": ("New evidence requested", "已要求补证"),
}
PRETTY = {
    "correct": ("Correct automatic", "自动正确"),
    "review": ("Review", "人工复核"),
    "wrong": ("Wrong automatic", "自动错误"),
}


def summary(s, replayed=False, head_matched=False, provenance=None):
    windows = {w["name"]: dict(w, state="planned") for w in s.launch["windows"]}
    confirmations = []
    for h, ev in zip(s.hashes, s.events):
        step = ev["step"]
        rec = ev["record"]
        confirmations.append(
            {"step": step, "window": ev["window"], "digest": h, "parent": ev["parent"]}
        )
        if step == "review":
            continue
        entry = windows[ev["window"]]
        if step == "capture":
            entry.update(
                state="captured",
                preview=rec["preview"],
                capture_hash=h,
                telemetry_sha256=rec["telemetry_sha256"],
            )
        else:
            entry.update(
                state="closed",
                metrics=rec["metrics"],
                close_hash=h,
                labels_sha256=rec["labels_sha256"],
            )
    return {
        "format": "switchproof.docket-review",
        "version": 2,
        "anchor": s.anchor,
        "head": s.head,
        "head_matched": head_matched,
        "replayed": replayed,
        "campaign": s.launch["campaign"],
        "revision": s.launch["revision"],
        "owner_role": s.launch["owner_role"],
        "baseline_revision": s.launch["baseline_revision"],
        "challenger_revision": s.launch["challenger_revision"],
        "rollback_ref": s.launch["rollback_ref"],
        "evidence_origin": s.launch["evidence_origin"],
        "deadline_ms": s.launch["deadline_ms"],
        "confidence": s.launch["policy"]["confidence"],
        "cost_unit": s.launch["policy"]["costs"]["unit"],
        "minimum_groups": s.launch["policy"]["minimum_groups"],
        "policy": s.launch["policy"],
        "calibration_threshold": s.calibration["threshold"],
        "calibration_viable": s.calibration["viable"],
        "calibration_csv": s.calibration["input_sha256"],
        "calibration_groups": len(s.calibration["groups"]),
        "verdict": s.verdict,
        "windows": list(windows.values()),
        "events": confirmations,
        "disposition": s.disposition,
        "provenance": provenance,
    }


def selected_blocker(o):
    priority = {
        "late_or_failed_per_100": 0,
        "wrong_per_100": 1,
        "missing_label_per_100": 2,
        "review_per_100": 3,
        "extra_cost_per_100": 4,
    }
    blockers = [
        (w, row)
        for w in o["windows"]
        for row in w.get("metrics", {}).get("gates", [])
        if row["state"] != "pass"
    ]
    if not blockers:
        return None
    return min(
        blockers,
        key=lambda wr: (
            {"fail": 0, "thin": 1, "uncertain": 2}[wr[1]["state"]],
            priority[wr[1]["guardrail"]],
            -(wr[1]["low"] - wr[1]["cap"]),
        ),
    )


def next_step(o, i):
    d = o["disposition"]
    origin = o["evidence_origin"]
    if d and d["disposition"] == "hold" and o["verdict"] != "HOLD":
        return (
            "Keep the incumbent. The owner’s record supersedes eligibility for this docket.",
            "保留现用版本。这个项目档案已经记录暂缓决定。",
        )[i]
    if d and d["disposition"] == "request-new-evidence":
        return (
            "Open a new docket with fresh windows; do not replace these receipts.",
            "开一份新档案收集新样本；不要用新结果替换这里的回执。",
        )[i]
    b = selected_blocker(o)
    if b and (b[1]["state"] == "fail" or o["verdict"] == "MORE_EVIDENCE"):
        w, g = b
        tag = f"{e(w['name'])} · {e(g['scope'] or ('Overall', '总体')[i])}"
        title = ACTION[g["guardrail"]][i]
        cap = fmt(g["cap"])
        interval = fmt_range(g["low"], g["high"])
        if g["state"] == "fail":
            return (
                f"{tag}: {title} has a simultaneous interval of {interval}, above the frozen cap of {cap} per 100. Keep {e(o['rollback_ref'])}; investigate the paired failures before a fresh docket.",
                f"{tag}：{title}区间 {interval}，明确超过每百例上限 {cap}。保留 {e(o['rollback_ref'])}，查清成对故障后再用新样本评估。",
            )[i]
        if g["state"] == "thin":
            gap = o["minimum_groups"] - g["groups"]
            return (
                f"{tag}: the old window was short by {gap:,} groups. Preplan at least {o['minimum_groups']:,} fresh independent groups for this population per new window.",
                f"{tag}：旧窗口差 {gap:,} 个组。新评估应为此分组每窗至少采集 {o['minimum_groups']:,} 个新的独立组。",
            )[i]
        missing = w["metrics"]["attempts"] - w["metrics"]["observed_labels"]
        return (
            f"{tag}: {title} ({interval}) does not clear the cap of {cap}. {missing:,} attempts in the window lacked timely labels. Improve coverage or gather independent confirmation without retuning this holdout.",
            f"{tag}：{title}区间 {interval} 未能清楚越过上限 {cap}。窗口有 {missing:,} 次请求未及时拿到标签；补覆盖、收独立样本，不在这里重调阈值。",
        )[i]
    if o["verdict"] == "HOLD" and not o["calibration_viable"]:
        return (
            "No frozen threshold cleared the calibration envelopes. Change the proposal and use separate calibration and confirmation samples.",
            "校准中没有阈值满足限制。调整候选方案，然后重做独立校准和确认。",
        )[i]
    for w in o["windows"]:
        if w.get("preview", {}).get("novel_scopes"):
            scopes = e(", ".join(w["preview"]["novel_scopes"]))
            return (
                f"Undeclared scope in {e(w['name'])}: {scopes}. Design a new confirmatory window with that scope named explicitly.",
                f"{e(w['name'])} 出现未预先声明的分组：{scopes}。把它纳入新方案并重新确认。",
            )[i]
    if o["verdict"] == "WAITING":
        w = next(x for x in o["windows"] if x["state"] != "closed")
        if w["state"] == "captured":
            return (
                f"Close {e(w['name'])} with the identical paired-attempt export and labels as of <b>{e(str(w['cutoff']))}</b>. Keep late labels visible, but outside the decision.",
                f"用同一份已冻结的请求导出和截至 <b>{e(str(w['cutoff']))}</b> 的标签结算 {e(w['name'])}。迟到标签单独计数，不进入决策。",
            )[i]
        return (
            f"Capture {e(w['name'])} after {e(str(w['end']))} and before {e(str(w['cutoff']))}. Record every paired attempt, including failures.",
            f"在 {e(str(w['end']))} 之后、{e(str(w['cutoff']))} 之前采集 {e(w['name'])}。包含失败在内的每一次成对请求都要记录。",
        )[i]
    if o["verdict"] == "READY_FOR_CANARY":
        if origin != "shadow":
            return (
                "This replay exercised all acceptance gates. It grants no authority to send traffic to a real system.",
                "此回放通过了放行门槛，但不授权用于真实流量。",
            )[i]
        return (
            f"Use a separate monitored canary plan. Define exposure, on-call owner and restore target {e(o['rollback_ref'])}. Switchproof never deploys or rolls back.",
            f"按独立的试跑方案设定流量、值班人和回退目标 {e(o['rollback_ref'])}。Switchproof 不会替你部署或回滚。",
        )[i]
    return (
        "Revisit the calibration support and predeclared scope, then collect a new sample.",
        "复核校准样本数量和预先声明的范围，再做独立采样。",
    )[i]


def render(o, chinese=False, standalone=True):
    i = int(chinese)

    def T(en, zh):
        return zh if chinese else en

    loc = T("en", "zh-CN")
    name = e(o["campaign"])
    v = o["verdict"]
    origin = ORIGIN[o["evidence_origin"]][i]
    d = o["disposition"]
    signed = d and REVIEWS[d["disposition"]][i]
    controlling = (
        {"hold": "HOLD", "request-new-evidence": "MORE_EVIDENCE"}.get(
            d["disposition"], v
        )
        if d
        else v
    )
    label = TITLE[controlling][i]
    nclosed = sum(w["state"] == "closed" for w in o["windows"])
    attempts = sum(w.get("preview", {}).get("attempts", 0) for w in o["windows"])
    scls = {
        "HOLD": "fail",
        "MORE_EVIDENCE": "uncertain",
        "READY_FOR_CANARY": "pass",
        "WAITING": "thin",
    }[v]
    verdict_note = T("Evidence state", "证据判断")
    sign_note = (
        f'<p class="disposition"><b>{e(signed)}</b> · {e(d["reference"])}. '
        + T(
            "A manual record, not identity proof or a deployment.",
            "这是人工决定记录，不代表身份认证或实际部署。",
        )
        + "</p>"
        if signed
        else f"<p>{T('No owner disposition recorded.', '尚未记录人工决定。')}</p>"
    )
    timeline = []
    panels = []
    for j, w in enumerate(o["windows"], 1):
        state = w["state"]
        panel = []
        p = w.get("preview")
        m = w.get("metrics")
        stamp = f'<span class="date">{e(str(w["start"]).replace("T", " "))} — {e(str(w["end"]).replace("T", " "))}</span>'
        trail = STATUS[state][i]
        captures = f" · {p['attempts']:,} {T('attempts', '次尝试')}" if p else ""
        if m:
            passes = sum(x["state"] == "pass" for x in m["gates"])
            count = len(m["gates"])
            fails = sum(x["state"] == "fail" for x in m["gates"])
            mark = T(
                f"{passes}/{count} guardrails cleared", f"{passes}/{count} 项门槛通过"
            )
            if fails:
                mark += T(f" · {fails} confirmed failures", f" · {fails} 项明确未通过")
        else:
            mark = T("No quality decision yet", "尚未作出质量判断")
        timeline.append(
            f'<li><a href="#w{j}"><b>{j:02d} · {e(w["name"])}</b></a> · <span class="status {("pass" if state == "closed" and m and not fails else "uncertain")}">{trail}</span><p>{stamp}{captures} · {mark}</p></li>'
        )
        if p:
            service = p["challenger_service_failures"]
            causes = T(
                f"{service.get('timeout', 0):,} timeout · {service.get('error', 0):,} error · {service.get('late', 0):,} over deadline · {service.get('missing', 0):,} missing receipt",
                f"超时 {service.get('timeout', 0):,} · 报错 {service.get('error', 0):,} · 超过时限 {service.get('late', 0):,} · 无回执 {service.get('missing', 0):,}",
            )
            novelty = e(", ".join(p["novel_scopes"]))
            mix_rows = "".join(
                f'<tr><td>{e(s)}</td><td class="num">{fmt(p["reference_mix"].get(s, 0) * 100)}%</td><td class="num">{fmt(p["seen_mix"].get(s, 0) * 100)}%</td></tr>'
                for s in sorted(set(p["reference_mix"]) | set(p["seen_mix"]))
            )
            mtitle = T(
                f"Traffic mix · {100 * p['mix_tv']:.1f}% variation",
                f"流量构成 · 差异 {100 * p['mix_tv']:.1f}%",
            )
            known = "—"
            if m:
                known = f"{m['observed_labels']:,}"
                late = m["late_labels"]
                absent = m["attempts"] - m["observed_labels"] - late
                label_note = T(
                    f"{late:,} late; {absent:,} not supplied",
                    f"迟到 {late:,}，未提供 {absent:,}",
                )
            else:
                label_note = T("Not scored", "尚未结算")
            panel.append(
                f'<div class="cards"><article class="card"><span class="eyebrow">{T("Any response", "全部请求")}</span><h3>{T("Attempts including failures", "请求总数含失败")}</h3><div class="value">{p["attempts"]:,}</div><small>{p["groups"]:,} {T("declared source groups", "个声明的来源组")}</small></article>'
                f'<article class="card"><span class="eyebrow">{T("Service", "服务")}</span><h3>{T("Challenger late or failed / 100", "候选超时、失败或无回执 / 百例")}</h3><div class="value">{fmt(p["challenger_service_per_100"])}</div><small>{T("Incumbent", "原版本")}: {fmt(p["baseline_service_per_100"])} · {causes}</small></article>'
                f'<article class="card"><span class="eyebrow">{T("Truth by cutoff", "截点标签")}</span><h3>{T("Labels available at cutoff", "截点已知标签")}</h3><div class="value">{known}</div><small>{label_note}</small></article></div>'
            )
            if p["mix_warning"] or novelty:
                panel.append(
                    f'<p class="notice">{T("Check changed traffic composition. This is a descriptive warning, not proof of drift or of lost quality.", "复核流量构成。这是描述性提醒，不证明真实漂移或者模型质量下降。")} '
                    + (
                        T(f"Undeclared: {novelty}.", f"未声明分组：{novelty}。")
                        if novelty
                        else ""
                    )
                    + "</p>"
                )
            panel.append(
                f'<details><summary>{mtitle}</summary><div class="scroll" tabindex="0" aria-label="{T("Traffic mix table", "流量构成表")}"><table><thead><tr><th>{T("Scope", "分组")}</th><th class="num">{T("Calibration", "校准")}</th><th class="num">{T("Window", "窗口")}</th></tr></thead><tbody>{mix_rows}</tbody></table></div></details>'
            )
        else:
            panel.append(
                f'<p class="empty">{T("Awaiting a paired attempt export; this window cannot contribute a decision yet.", "等待成对请求导出。这个窗口尚无结论。")}</p>'
            )
        if m:
            gate_rows = []
            group = ""
            for g in m["gates"]:
                tag = e(g["scope"] or T("Overall", "总体"))
                cl = "divider" if group != tag else ""
                gate_rows.append(
                    f'<tr class="{cl}"><td class="rowscope">{tag if cl else ""}</td><td>{ACTION[g["guardrail"]][i]}</td><td class="num">{fmt_range(g["sample_low"], g["sample_high"])}</td><td class="num">{fmt_range(g["low"], g["high"])}</td><td class="num">{fmt(g["cap"])}</td><td class="num">{g["groups"]}</td><td><span class="status {g["state"]}">{STATUS[g["state"]][i]}</span></td></tr>'
                )
                group = tag
            panel.append(
                f'<details {"open" if fails or nclosed == 1 else ""}><summary>{T("Fixed guardrails", "预先锁定的门槛")} · {mark}</summary><div class="scroll" tabindex="0" aria-label="{T("Scrollable guardrails table", "可滚动门槛表")}"><table class="details-table"><thead><tr><th>{T("Scope", "分组")}</th><th>{T("Per 100", "每百例")}</th><th class="num">{T("Observed range", "观察范围")}</th><th class="num">{T("Simultaneous bounds", "同时区间")}</th><th class="num">{T("Cap ≤", "上限 ≤")}</th><th class="num">{T("Groups", "独立组")}</th><th>{T("Gate", "判断")}</th></tr></thead><tbody>{"".join(gate_rows)}</tbody></table></div></details>'
            )
            patterns = "".join(
                f'<tr><td>{e(r["scope"])}</td><td>{e(r["expected"])}</td><td>{PRETTY[r["before"]][i]}</td><td>{e(r["routed_to"])}</td><td class="num">{r["rows"]:,}</td></tr>'
                for r in m["new_wrong_patterns"]
            )
            patterns = (
                patterns
                or f'<tr><td colspan="5">{T("No new automatic mistake among known labels.", "已知标签中未发现新增自动误判。")}</td></tr>'
            )
            movement = "".join(
                f'<tr><td>{PRETTY[r["baseline"]][i]}</td><td>{PRETTY[r["challenger"]][i]}</td><td class="num">{r["rows"]:,}</td></tr>'
                for r in m["known_paired_movements"]
            )
            panel.append(
                f'<details><summary>{T("What changed on the same labelled cases?", "同一批已标注样本上有什么变化？")}</summary><p>{T("Paired transitions include only timely labels; unknowns remain in the decision bounds. Below are the most frequent new wrong routes on these known cases, not the complete event log.", "成对变化只看及时标注的样本；未知标签仍纳入结论区间。下表是最常见的新增误判，不是完整原始记录。")}</p><div class="scroll" tabindex="0" aria-label="{T("Frequent new wrong routes", "常见新增误判表")}"><table><thead><tr><th>{T("Scope", "分组")}</th><th>{T("Expected", "应分到")}</th><th>{T("Incumbent action", "原版本处理")}</th><th>{T("Challenger route", "候选分到")}</th><th class="num">{T("Cases", "条数")}</th></tr></thead><tbody>{patterns}</tbody></table></div>'
            )
            if movement:
                panel.append(
                    f'<h3 class="subheading">{T("Known transitions", "已知成对动作分布")}</h3><div class="scroll" tabindex="0" aria-label="{T("Known paired transitions", "已知成对动作分布表")}"><table><thead><tr><th>{T("Incumbent", "原版本")}</th><th>{T("Challenger", "候选版本")}</th><th class="num">{T("Cases", "条数")}</th></tr></thead><tbody>{movement}</tbody></table></div>'
                )
            panel.append("</details>")
        fold_healthy_window = (
            len(o["windows"]) > 3
            and state == "closed"
            and bool(m)
            and all(x["state"] == "pass" for x in m["gates"])
            and not (p and (p["mix_warning"] or p["novel_scopes"]))
        )
        inner_html = "".join(panel)
        if fold_healthy_window:
            fold_label = T(
                f"All guardrails cleared ({mark}) — expand window cards & tables",
                f"本窗口全部门槛已通过（{mark}）— 展开指标明细",
            )
            inner_html = f"<details><summary>{fold_label}</summary>{inner_html}</details>"
        panels.append(
            f'<section class="section" id="w{j}"><span class="eyebrow">{T("Shadow window", "影子窗口")} / {j:02d}</span><h2>{e(w["name"])}</h2><p class="muted">{stamp} · {T("Labels cut off", "标签截点")} {e(str(w["cutoff"]))}</p>{inner_html}</section>'
        )
    known = o["replayed"]
    check = o["head_matched"]
    proof_text = (
        T(
            "Replayed exactly from calibration, paired attempts and adjudication exports.",
            "已用校准、成对请求和标签导出逐项复算一致。",
        )
        if known
        else (
            T(
                "Chain matched the supplied anchor and head. Arithmetic was not replayed in this view.",
                "回执链匹配提供的首尾摘要。此界面没有从原始导出复算。",
            )
            if check
            else T(
                "Chain checked, but there was no independent head pin to detect truncation.",
                "已检查内部回执链，但没有独立的末尾摘要，无法证明记录未被截断。",
            )
        )
    )
    links = (
        f'<a lang="{T("zh-CN", "en")}" href="{T("review.zh.html", "review.html")}">{T("中文", "English")}</a>'
        if standalone
        else '<a href="'
        + T("review-zh", "review-en")
        + '">'
        + T("中文", "English")
        + "</a>"
    )
    source = ""
    if o["provenance"]:
        source = f'<p class="notice">{e(o["provenance"])}</p>'
    faith = T(
        "Digests are not signatures and do not establish who created a file or whether these exports are exhaustive. There is no deployment connection, live rollback, or protection against drift beyond the declared windows.",
        "摘要不是签名，无法证明文件作者或导出是否完整；也没有部署接口、实时回滚，不能保证实际业务以后不会漂移。",
    )
    body = f"""
<section class="hero"><div><span class="eyebrow">{name} · R{o["revision"]}</span><h1>{label}</h1><p>{e(o["baseline_revision"])} → {e(o["challenger_revision"])}</p><span class="pill {scls}">{verdict_note} · {v.replace("_", " ")}</span> <span class="pill uncertain">{origin}</span></div><div class="hero-aside"><b>{nclosed}/{len(o["windows"])}</b><small>{T("preplanned windows closed", "个预定窗口已结算")}</small><b>{attempts:,}</b><small>{T("paired attempts captured", "次成对请求已捕获")}</small></div></section>
<nav class="nav" aria-label="{T("Review navigation", "报告目录")}"><a href="#move">{T("Next move", "下一步")}</a><a href="#timeline">{T("Window timeline", "窗口时间线")}</a><a href="#proof">{T("Evidence receipt", "证据回执")}</a>{links}</nav>
<section class="section" id="move"><span class="eyebrow">01 / {T("Decision", "发布决定")}</span><h2>{T("What should the owner do?", "负责人下一步做什么？")}</h2><p class="notice">{next_step(o, i)}</p>{sign_note}{source}<p class="muted">{T("Accountable role", "负责角色")}: {e(o["owner_role"])}. {T("Restore reference", "回退版本")}: <code>{e(o["rollback_ref"])}</code>. {T("Recorded advice only; no traffic changed.", "仅记录建议；没有改变流量。")}</p></section>
<section class="section" id="timeline"><span class="eyebrow">02 / {T("Predeclared windows", "预先声明的窗口")}</span><h2>{T("Find the window that changed the call.", "找出改变结论的那个窗口。")}</h2><p>{T("A good window cannot cover up a failed one. Keep late and missing outcomes in view; they can widen the estimate rather than disappear.", "表现好的窗口不能抵消失败窗口。迟到和缺失标签依然影响区间，不从分母剔除。")}</p><ol class="timeline">{"".join(timeline)}</ol></section>
{"".join(panels)}
<section class="section" id="proof"><span class="eyebrow">03 / {T("Review receipt", "复核回执")}</span><h2>{T("What exactly was verified?", "到底核验了什么？")}</h2><p class="info">{proof_text}</p><dl class="proofgrid"><dt>{T("Plan anchor", "计划摘要")}</dt><dd><code>{e(str(o["anchor"]))}</code></dd><dt>{T("Latest receipt", "最新回执")}</dt><dd><code>{e(str(o["head"]))}</code></dd><dt>{T("Thresholds", "阈值")}</dt><dd>{o["policy"]["baseline_threshold"]:.4g} → {o["calibration_threshold"]:.4g} · {o["calibration_groups"]:,} {T("calibration groups", "个校准组")}</dd><dt>{T("Captured deadline", "冻结时限")}</dt><dd>{e(str(o["deadline_ms"]))} ms</dd></dl><details><summary>{T("Statistical interpretation and limitations", "怎样理解区间和局限")}</summary><p>{T("Observed paired ranges account for all possible true labels on unadjudicated cases. The finite-sample bounds protect a fixed set of scopes, outcomes and scheduled looks.", "成对观察范围考虑未标注样本所有可能真值；有限样本区间保护预先固定的分组、指标及观察次数。")} {T("Confidence under the declared assumptions:", "在上述前提下的置信水平：")} {100 * o["confidence"]:.1f}%. {T("Dependent groups, arbitrary analyst peeks, label errors or a changed traffic mix can invalidate inference.", "组间关联、临时追加观察、错标或流量变化可能使推断失效。")}</p><p>{faith}</p></details></section>"""
    return page(
        f"{name} · Switchproof",
        body,
        lang=loc,
        extra_css=MORE_CSS,
        skip_href="#main",
        skip_label=T("Skip to decision", "跳到判断"),
        header_right=f'<span class="meta">{T("Release docket / 2.0", "发布档案 / 2.0")}</span>',
        footer=T("Switchproof · Local processing only", "Switchproof · 仅本机处理"),
    )


def packet(doc, attribution=None):
    metadata = {
        "summary.json": dump(doc),
        "review.html": render(doc).encode(),
        "review.zh.html": render(doc, True).encode(),
        "DATA-NOTICE.txt": (
            attribution
            or "Input rights are not inferred. Preserve any source notices before redistribution. This decision includes summaries and opaque fingerprints, not source exports.\n"
        ).encode(),
    }
    metadata["SHA256.json"] = dump({k: sha(v) for k, v in metadata.items()})
    return metadata
