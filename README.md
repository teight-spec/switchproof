# Switchproof · Ticket routing review

[![License: MIT](https://img.shields.io/badge/License-MIT-2f6f4f?style=flat-square)](LICENSE)
[![Verify](https://github.com/teight-spec/switchproof/actions/workflows/verify.yml/badge.svg)](https://github.com/teight-spec/switchproof/actions/workflows/verify.yml)

**换掉票据路由器之前，先在历史票据上回放两套策略**：看错分去了哪，以及哪个团队、哪个班次会被人审时间卡住。

![switchproof 离线发布评审流水线示意](docs/assets/architecture.svg)

*示意图：预注册校准 → 留出集复现 → 班次约束检查；不是界面截图，Studio 界面截图待补。*

## 30 秒入口

- **跑起来**：`python3 switchproof.pyz studio`（Python 3.10+，零依赖、无账号、无服务）；或[下载最新 zipapp](https://github.com/teight-spec/switchproof/releases/latest/download/switchproof.pyz)
- **直接看结论**：下载 [routing brief 示例](https://github.com/teight-spec/switchproof/releases/latest/download/routing-reviews.zip)，打开 `constrained/review.zh.html`
- **看它为什么不能只看一个总分**：[docs/ROUTING-THESIS.md](docs/ROUTING-THESIS.md) · [docs/ROUTING-VALIDATION.md](docs/ROUTING-VALIDATION.md)
- **许可证**：[MIT](LICENSE) 覆盖原创代码与文档；**示例数据**（MASSIVE / UCI Optdigits / BANKING77 及派生预测表）仍按 [CC BY 4.0](switchproof/sample/LICENSE-CC-BY-4.0.txt) 及各自 NOTICE 使用，详见 [RIGHTS.md](RIGHTS.md)

---

[中文说明](README.zh-CN.md) · [Use your own exports](docs/ROUTING-INPUTS.md) ·
[When to use it instead of SQL](docs/ROUTING-THESIS.md) · [Study and raw reproduction](studies/banking-routing/README.md)

## A better overall number is not a passing shift

In a replay of **1,898** benchmark tickets, the proposed policy sends **172**
tickets to a human rather than **275**, while known automatic misroutes
rise from **19** to **27**. Under a constrained staffing plan, the peak
specialist desk would still need **68 minutes** and has **60**. Switchproof
stops the review, names the **8-minute shortfall**, and shows that the
incumbent is also over capacity. A third replay keeps the same attempts
but has 460 missing independent labels; it requests adjudication instead of
assuming these cases are correct.

![The constrained routing review identifies a specific shift blocking a change despite fewer aggregate handoffs.](docs/assets/routing-constraint.png)

The classifiers actually ran on the licensed BANKING77 benchmark.
Staffing, timestamps, desk assignment, and missingness are fictional
rehearsal conditions. The example does not measure customer operations,
time saved, sales, traffic outcomes or ROI.

## Run it with no account

Download [switchproof.pyz](https://github.com/teight-spec/switchproof/releases/latest/download/switchproof.pyz).
Requires Python 3.10+, no service, package install or API key.

```sh
python3 switchproof.pyz studio
```

Windows: `py -3 switchproof.pyz studio`. From source: `python3 -m switchproof studio` (or `pip install -e .` to install the `switchproof` CLI command).
Open the staffing case, or select your own exports. For an installation-free
look, [download the routing brief](https://github.com/teight-spec/switchproof/releases/latest/download/routing-reviews.zip)
and open `constrained/review.zh.html` or `constrained/review.html`.

Before freezing your inputs, use **Check exports** (CLI: `routing preflight`).
It names the file owners to go back to, shows which attempts have receipts on
one or both sides, and distinguishes declared errors from missing rows. It does
not read audits or give clearance to deploy. Recipients can also inspect a
received shareable ZIP without original ticket exports using **Review a
received brief** (CLI: `routing inspect-brief`).

## Who should use this?

A support operations owner and a technical owner who can run or export both
current and proposed policies on **one independent historical attempt roster**.
The examples and the adapter align minimal ID/UTC/explicit reviewer team exports;
you supply both policies, your staff constraints, and independent destination
audits. No full helpdesk export, comments, customer names or requester data.
Default output is a shareable aggregate brief plus separately downloaded
internal worklists. A second reviewer can verify just the brief without the
ticket IDs.

**Start with a single change ticket.** Compare the two policies on one
preselected historical slice. Record the staffing and thresholds before
opening the labels. Have Support Ops verify the limiting desk; send unknowns
to a separate adjudicator using the blank worksheet. It can be resumed from
the saved lock and original exports. If all conditions pass, ask the owner
for a monitored pilot and a separate stop procedure. Switchproof does not
authorize or schedule either action.

If you only need the native classifications or live assignments in your
helpdesk, use its existing built-in workflow. If you have only one export or
no way to attest the attempted denominator, don't use this to certify a change.
If your spreadsheet/SQL and evaluator already do a correct, repeatable staffed
release review with a handoff both owners can verify, keep that workflow.

## Versions, method, and rights

- [V1 one-off comparisons](docs/ONE-OFF.md) and [V2 staged shadow dockets](docs/DOCKET-README.md) remain available.
- [Why this buyer and workflow](docs/ROUTING-PRODUCT.md) · [Method and validation](docs/ROUTING-VALIDATION.md)
- [Project rights](RIGHTS.md) · [BANKING77 attribution](switchproof/sample/banking_routing/NOTICE.md)

```sh
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 scripts/check_routing_cli.py dist/switchproof.pyz
```

## License

Original Switchproof code and documentation: [MIT](LICENSE) © 2026 teight-spec. Sample datasets and derived prediction tables remain under their upstream licenses; see [RIGHTS.md](RIGHTS.md).
