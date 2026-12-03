# Switchproof：工单路由切换评审

**换工单路由之前，用同一批旧工单回放两个方案：哪里会错分，哪组哪一班会缺人审时间，再决定要不要试跑。**

[下载单文件应用](https://github.com/teight-spec/switchproof/releases/latest/download/switchproof.pyz)，用 Python 3.10 以上运行，不用注册、联网或装第三方库：

```sh
python3 switchproof.pyz studio
```

Windows 用 `py -3 switchproof.pyz studio`。点 **Open staffing case**，再点 **中文结论**。不想运行程序也可[下载中文报告包](https://github.com/teight-spec/switchproof/releases/latest/download/routing-reviews.zip)，解压打开 `constrained/review.zh.html`。

### 减少人审，为什么还是不能切？

两套模型在 1,898 条公开基准数据上真的跑了预测。总人审从 **275 降到 172**，自动错分却从 **19 增到 27**。在紧张班表下，峰值班的专员组仍需 **68 分钟**、只排了 **60 分钟**，不能拿别班的空闲抵。报告建议先给这一班补 **8 分钟**，或改政策后重新验证。还有一个留了 460 条未知标签的回放，系统只请求审定，不把未知工单当成预测正确。

时间、排班和缺失标签条件是回放设定，不是企业真实营运、成本节约或采用验证。

### 用自己的工单

适合**能分别导出现用和候选路由**的客服运营与 ML 团队。只用脱敏名册、两侧结果、人工时段表和独立审定；不是整份 Zendesk 导出，当前 Group 也不是真值。先冻结文件和门槛，后开审定。可以恢复原锁、分批合并审定，报告只分享汇总，匿名工单工作单另留在团队内。

通过仅表示可以提交小流量试跑评审。审批、流量和回滚仍在你原来的变更流程里。

冻结前可点 **Check exports**。它会指出每份文件最先要修的地方，区分两边都有回执、只有一边有和两边都没有，也区分主动报错和没回执。不读审定、不冻结、不做上线决定。如果团队用现有 SQL 或表格已能稳定做同样的校验、排班核对和交接，不用换工具。

[导入和操作](docs/ROUTING-INPUTS.md) · [什么时候值得用，什么时候不值得](docs/ROUTING-THESIS.md) · [复现实验](studies/banking-routing/README.md) · [English](README.md)

原 [1.0 单次比较](docs/ONE-OFF.zh-CN.md)、[2.0 影子档案](docs/DOCKET-README.zh-CN.md) 保留。

### 本地源码运行与验证

```sh
python3 -m switchproof studio
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 scripts/check_routing_cli.py dist/switchproof.pyz
```
