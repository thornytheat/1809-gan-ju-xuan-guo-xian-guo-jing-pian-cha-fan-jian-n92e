# 深度登记 · AI/ML

## 功能模块

| 模块 ID | 职责 | 算法与约束 | 核心实现 | 独立测试 |
| --- | --- | --- | --- | --- |
| M1 | grading_card · 单据规范校验、同版冲突隔离和来源对账 | 分级返拣单 | `src/citralign/grading_card/service.py` | `tests/test_grading_card.py` |
| M2 | orchards_at_cut · 按收件与标签成熟时点分别回放三套时间窗 | 分级返拣单 | `src/citralign/orchards_at_cut/service.py` | `tests/test_orchards_at_cut.py` |
| M3 | size_profile · 按工艺派生指标、锁定训练窗口尺度和异常边界 | 分级返拣单 | `src/citralign/size_profile/service.py` | `tests/test_size_profile.py` |
| M4 | fruit_knn · 训练主模型、逐单推断并留存可追溯参数 | 分级返拣单 | `src/citralign/fruit_knn/service.py` | `tests/test_fruit_knn.py` |
| M5 | packline_score · 使用独立校准与留出窗，报告区间覆盖和历史基线 | 分级返拣单 | `src/citralign/packline_score/service.py` | `tests/test_packline_score.py` |
| M6 | harvest_shift · 按历史分桶和工位构成报告分布变化 | 分级返拣单 | `src/citralign/harvest_shift/service.py` | `tests/test_harvest_shift.py` |
| M7 | size_repick · 按多条状态约束和可用容量形成处置单 | 分级返拣单 | `src/citralign/size_repick/service.py` | `tests/test_size_repick.py` |
| M8 | grade_docket · 原子签发、并发拦截和 CSV 守恒导出 | 分级返拣单 | `src/citralign/grade_docket/service.py` | `tests/test_grade_docket.py` |
| M9 | trial_tuning · 滚筒间距与皮带速度的小幅试调网格、历史工况凸包和跨线安全余量 | 分级返拣单 | `src/citralign/trial_tuning/service.py` | `tests/test_trial_tuning.py` |

## 陷阱登记

| TRAP | 输入情况 | 设计 | 实现 | 测试锚点 |
| --- | --- | --- | --- | --- |
| TRAP-14 | 同修订版本冲突 | 显式边界验证与可定位回执 | `src/citralign/grading_card/service.py` | `tests/test_grading_card.py::test_revision_collision_quarantines_both` |
| TRAP-19 | 异常证据优先于容量条件 | 显式边界验证与可定位回执 | `src/citralign/size_repick/service.py` | `tests/test_size_repick.py::test_rule_order_is_explicit_when_failures_overlap` |
| TRAP-23 | 迟到记录只有收件后才可见 | 显式边界验证与可定位回执 | `src/citralign/orchards_at_cut/service.py` | `tests/test_orchards_at_cut.py::test_event_and_receipt_must_both_be_visible` |
| TRAP-24 | 分配总量与剩余容量守恒 | 显式边界验证与可定位回执 | `src/citralign/size_repick/service.py` | `tests/test_size_repick.py::test_default_reservation_reconciles` |
| TRAP-32 | 恒定观测列稳健缩放 | 显式边界验证与可定位回执 | `src/citralign/size_profile/service.py` | `tests/test_size_profile.py::test_zero_spread_is_well_defined` |
| TRAP-42 | 未来修订隔离 | 显式边界验证与可定位回执 | `src/citralign/orchards_at_cut/service.py` | `tests/test_orchards_at_cut.py::test_future_correction_cannot_reach_training` |
| TRAP-43 | 空正例平均精确率 | 显式边界验证与可定位回执 | `src/citralign/packline_score/service.py` | `tests/test_packline_score.py::test_class_prior_never_explodes` |
| TRAP-44 | 分布外警戒转人工 | 显式边界验证与可定位回执 | `src/citralign/size_profile/service.py` | `tests/test_size_profile.py::test_ood_can_veto_a_high_point_forecast` |
| TRAP-53 | 逐笔与批量推断一致 | 显式边界验证与可定位回执 | `src/citralign/fruit_knn/service.py` | `tests/test_fruit_knn.py::test_batch_and_singleton_agree` |
| TRAP-54 | 上游变化更新预览指纹 | 显式边界验证与可定位回执 | `src/citralign/grade_docket/service.py` | `tests/test_grade_docket.py::test_changed_input_rejects_old_preview` |
| TRAP-61 | 单值常见但搭配超出工位历史工况 | 显式边界验证与可定位回执 | `src/citralign/trial_tuning/envelope.py` | `tests/test_trial_tuning.py::test_pair_outside_station_history_is_vetoed` |
| TRAP-62 | 测量误差与预测区间叠加后跨线 | 显式边界验证与可定位回执 | `src/citralign/trial_tuning/service.py` | `tests/test_trial_tuning.py::test_worst_case_stacks_both_measurement_errors_and_interval` |
| TRAP-63 | 相同输入试调建议必须可重放 | 显式边界验证与可定位回执 | `src/citralign/trial_tuning/service.py` | `tests/test_trial_tuning.py::test_advice_is_deterministic_and_read_only` |

## 对账与不变量规则

- 返拣占用分钟 = 已预留量 + 剩余量。
- 预览绑定输入数据、建模结果和容量参数。签发凭当前版本比较并返回可回放快照。
- 原始交付数量等于接收笔数和隔离笔数之和。
- 试调建议为只读派生：不修改原始读数、候选单与已签发排班；迟到记录不参与，相同输入重算得到相同建议。
- 试调最坏情形 = 两项测量误差四角点预测的校准上界最大值 + 校准残差半径；余量低于安全余量的组合一律不推荐。
