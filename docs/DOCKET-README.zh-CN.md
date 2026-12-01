# Switchproof 2.0：模型发布档案

新版不是给新模型再打一遍分，而是解决**发布负责人凭什么敢打开下一阶段流量**。先冻结版本、门槛和观察窗口；同一批请求先记录服务结果，标签晚到后再结算。缺失结果不会从分母里消失，观察完成也不等于已经批准上线。

[下载单文件应用](https://github.com/teight-spec/switchproof/releases/latest/download/switchproof.pyz)，有 Python 3.10 以上即可，不用安装第三方库。

```sh
python3 switchproof.pyz studio
```

Windows 使用 `py -3 switchproof.pyz studio`。打开本机浏览器工作台的 **Shadow docket**，选干净或故障回放，也可以导入团队的档案 ZIP，用独立保存的首尾摘要核验。想直接看报告就[下载双语回放决策包](https://github.com/teight-spec/switchproof/releases/latest/download/shadow-replays.zip)，解压打开 `adverse/review.zh.html`，不需要 Python。

### 为什么这次不能放行？

真实训练的意图之外的第二个任务：匿名手写数字分类，两个回放共用 1,797 条 UCI 测试数组。第一窗 15 项全部通过；故障回放第二窗的 839 次尝试中，人为注入了 158 次超时，实际用于判定的区间是每百次 **11.34–26.33**，超过事先规定的 **8**。560 条标签按时到达、168 条迟到、111 条没有提供。错判和成本尚不能断言；超时门槛已经明确失败。因此软件拒绝接受试跑，建议留在原版本。干净回放可以记录试跑接受，但没有真实上线行为。

实际用 UCI 数据跑了分类器。时钟、响应时间、超时、晚到标签和列遮挡是明确标注的模拟条件；13 位测试书写者之间的差异不能用这些数组单独验证。 [复现实验和数据限制](../studies/optdigits/README.md)

### 上手路径

- **采集**：从真实请求名册和两侧结果表配对。没有回执就标记缺失，不伪造耗时。
- **放行判断**：过时标签不纳入及时真值；按未知真值的上下界，检查每窗错误、人工容量、成本、未及时返回及标签覆盖。
- **回执**：冻结版本、阈值和时间窗口，后续操作只追加。回执不可替代真实身份、数据采集完整性或部署系统，程序不会执行回滚。
- **原版兼容**：点 **One-off comparison** 回到旧流程；[原版中文帮助](ONE-OFF.zh-CN.md)。旧报告不能补造当年没有记录的请求。

[输入和操作](DOCKET-INPUTS.md) · [方法](SHADOW-METHOD.md) · [验收证据](DOCKET-VALIDATION.md) · [English](DOCKET-README.md)
