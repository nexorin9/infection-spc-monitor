"""
测试数据生成器
验证：正常数据均值稳定，注入后显著偏离
"""
import os
import tempfile
from datetime import date

import pytest

from src.data_models import MetricType, Department
from src.data_generator import (
    generate_normal_metrics,
    inject_drift,
    inject_outbreak,
    save_to_csv,
    load_from_csv,
    DEFAULT_DEPARTMENTS,
)


class TestGenerateNormalMetrics:
    """测试正常数据生成"""

    def test_generates_correct_count(self):
        """8科室×3指标×12月=288条"""
        metrics = generate_normal_metrics(
            DEFAULT_DEPARTMENTS, date(2024, 1, 1), 12, seed=42
        )
        assert len(metrics) == 8 * 3 * 12

    def test_all_metric_types_present(self):
        metrics = generate_normal_metrics(
            DEFAULT_DEPARTMENTS, date(2024, 1, 1), 6, seed=42
        )
        types = set(m.metric_type for m in metrics)
        assert types == {MetricType.UTI, MetricType.CLABSI, MetricType.VAP}

    def test_rate_is_per_mille(self):
        """验证发生率是‰单位（cases/patient_days*1000）"""
        metric = generate_normal_metrics(
            [DEFAULT_DEPARTMENTS[0]], date(2024, 1, 1), 1, seed=42
        )[0]
        # rate should be in per mille (‰), typically 1-20 for these baselines
        assert 0 < metric.rate < 50

    def test_reproducible_with_seed(self):
        """相同种子产生相同数据"""
        m1 = generate_normal_metrics(DEFAULT_DEPARTMENTS, date(2024, 1, 1), 6, seed=123)
        m2 = generate_normal_metrics(DEFAULT_DEPARTMENTS, date(2024, 1, 1), 6, seed=123)
        assert len(m1) == len(m2)
        for a, b in zip(m1, m2):
            assert a.rate == b.rate

    def test_departments_count(self):
        """指定不同数量的科室"""
        partial = DEFAULT_DEPARTMENTS[:3]
        metrics = generate_normal_metrics(partial, date(2024, 1, 1), 6, seed=42)
        dept_names = set(m.department for m in metrics)
        assert dept_names == {"ICU", "神外", "呼吸"}


class TestInjectDrift:
    """测试漂移注入"""

    def test_drift_increases_uti_over_time(self):
        """注入正向漂移后UTI应随时间增长"""
        metrics = generate_normal_metrics(
            [DEFAULT_DEPARTMENTS[0]], date(2024, 1, 1), 12, seed=42
        )
        drifted = inject_drift(metrics, "ICU", 0.05)  # 5% 每月漂移

        # 按日期排序取UTI
        drifted_uti = [m for m in drifted if m.metric_type == MetricType.UTI]
        drifted_uti.sort(key=lambda x: x.date)
        original_uti = [m for m in metrics if m.metric_type == MetricType.UTI]
        original_uti.sort(key=lambda x: x.date)

        # drift_factor = 1.05, 所以 month_i 的 drifted = original * 1.05^i
        drift_factor = 1.05
        for i, (orig, drifted_m) in enumerate(zip(original_uti, drifted_uti)):
            expected = orig.rate * (drift_factor ** i)
            assert abs(drifted_m.rate - expected) < 0.01, \
                f"Month {i+1}: expected {expected:.4f}, got {drifted_m.rate:.4f}"

    def test_drift_preserves_other_departments(self):
        """漂移只影响指定科室"""
        metrics = generate_normal_metrics(
            DEFAULT_DEPARTMENTS, date(2024, 1, 1), 12, seed=42
        )
        # 神外漂移后，ICU应保持不变
        before_icu = {m.date: m.rate for m in metrics if m.department == "ICU" and m.metric_type == MetricType.UTI}
        after = inject_drift(metrics, "神外", 0.1, MetricType.UTI)
        after_icu = {m.date: m.rate for m in after if m.department == "ICU" and m.metric_type == MetricType.UTI}
        assert before_icu == after_icu

    def test_specific_metric_type_unchanged(self):
        """指定感染类型后，其他类型应保持不变"""
        single_dept = [Department(code="ICU", name="ICU", category="ICU")]
        metrics = generate_normal_metrics(single_dept, date(2024, 1, 1), 6, seed=42)

        # 记录CLABSI原始值
        before_clabsi = {(m.date): m.rate for m in metrics if m.metric_type == MetricType.CLABSI}

        # 只对UTI注入漂移
        after = inject_drift(metrics, "ICU", 0.1, MetricType.UTI)
        after_clabsi = {(m.date): m.rate for m in after if m.metric_type == MetricType.CLABSI}

        # CLABSI应完全不变
        assert before_clabsi == after_clabsi

    def test_drift_accumulation(self):
        """漂移是累加的：month_i 得到 rate * 1.05^i"""
        metrics = generate_normal_metrics(
            [DEFAULT_DEPARTMENTS[0]], date(2024, 1, 1), 6, seed=42
        )
        drifted = inject_drift(metrics, "ICU", 0.05)

        original_uti = [m for m in metrics if m.metric_type == MetricType.UTI]
        original_uti.sort(key=lambda x: x.date)
        drifted_uti = [m for m in drifted if m.metric_type == MetricType.UTI]
        drifted_uti.sort(key=lambda x: x.date)

        # 验证每个月的漂移值
        drift_factor = 1.05
        for i, (orig, dr) in enumerate(zip(original_uti, drifted_uti)):
            expected = orig.rate * (drift_factor ** i)
            assert abs(dr.rate - expected) < 0.01


class TestInjectOutbreak:
    """测试暴发注入"""

    def test_outbreak_increases_target_metric(self):
        """暴发期间目标指标应显著升高"""
        metrics = generate_normal_metrics(
            [DEFAULT_DEPARTMENTS[0]], date(2024, 1, 1), 12, seed=42
        )
        # 记录暴发前的VAP基线
        before_vap = [m.rate for m in metrics if m.metric_type == MetricType.VAP]

        # 在4-6月（索引3-5）注入VAP暴发3倍
        after = inject_outbreak(
            metrics, "ICU", start_month=3, duration=3, multiplier=3.0, metric_type=MetricType.VAP
        )
        after_vap = [m for m in after if m.metric_type == MetricType.VAP]

        # 暴发月（4-6月，索引3-5）应被放大
        for i in range(3, 6):
            assert after_vap[i].rate > before_vap[i] * 2.5

    def test_outbreak_ends_after_duration(self):
        """暴发结束后应恢复正常"""
        metrics = generate_normal_metrics(
            [DEFAULT_DEPARTMENTS[0]], date(2024, 1, 1), 12, seed=42
        )
        before = {m.date: m.rate for m in metrics if m.metric_type == MetricType.VAP}

        after = inject_outbreak(
            metrics, "ICU", start_month=5, duration=2, multiplier=5.0, metric_type=MetricType.VAP
        )
        after_vap = {m.date: m.rate for m in after if m.metric_type == MetricType.VAP}

        # 暴发结束后（第8月开始）应恢复正常
        for d, rate in before.items():
            if d.month >= 8:  # 8月及之后
                assert abs(after_vap[d] - rate) < 0.01

    def test_outbreak_preserves_other_departments(self):
        """暴发只影响指定科室"""
        metrics = generate_normal_metrics(
            DEFAULT_DEPARTMENTS, date(2024, 1, 1), 12, seed=42
        )
        before_others = {m.date: m.rate for m in metrics
                        if m.department == "神外" and m.metric_type == MetricType.VAP}
        after = inject_outbreak(metrics, "ICU", start_month=3, duration=3, multiplier=3.0)
        after_others = {m.date: m.rate for m in after
                       if m.department == "神外" and m.metric_type == MetricType.VAP}
        assert before_others == after_others


class TestSaveLoadCsv:
    """测试CSV保存和加载"""

    def test_save_and_load(self):
        """保存后加载应完全一致"""
        metrics = generate_normal_metrics(
            DEFAULT_DEPARTMENTS, date(2024, 1, 1), 6, seed=42
        )
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            tmp_path = f.name

        try:
            save_to_csv(metrics, tmp_path)
            loaded = load_from_csv(tmp_path)

            assert len(loaded) == len(metrics)
            for orig, loaded_m in zip(metrics, loaded):
                assert orig.department == loaded_m.department
                assert orig.metric_type == loaded_m.metric_type
                assert orig.date == loaded_m.date
                assert orig.cases == loaded_m.cases
                assert orig.patient_days == loaded_m.patient_days
                assert orig.rate == loaded_m.rate
        finally:
            os.unlink(tmp_path)

    def test_csv_content_format(self):
        """CSV应包含正确的表头"""
        metrics = generate_normal_metrics(
            [DEFAULT_DEPARTMENTS[0]], date(2024, 1, 1), 2, seed=42
        )
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            tmp_path = f.name

        try:
            save_to_csv(metrics, tmp_path)
            with open(tmp_path, "r", encoding="utf-8") as f:
                header = f.readline().strip()
            assert header == "department,metric_type,date,cases,patient_days,rate"
        finally:
            os.unlink(tmp_path)


class TestEndToEnd:
    """端到端测试：生成→注入→保存→加载"""

    def test_full_pipeline(self):
        """完整流程测试"""
        # 1. 生成正常数据
        metrics = generate_normal_metrics(
            DEFAULT_DEPARTMENTS, date(2024, 1, 1), 12, seed=42
        )
        assert len(metrics) == 288

        # 2. ICU UTI 注入漂移
        drifted = inject_drift(metrics, "ICU", 0.05, MetricType.UTI)
        assert len(drifted) == 288

        # 3. 神外 VAP 注入暴发
        outbreak = inject_outbreak(
            drifted, "神外", start_month=9, duration=2, multiplier=3.0, metric_type=MetricType.VAP
        )
        assert len(outbreak) == 288

        # 4. 保存和加载
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            tmp_path = f.name

        try:
            save_to_csv(outbreak, tmp_path)
            loaded = load_from_csv(tmp_path)
            assert len(loaded) == 288

            # 验证漂移效果：month_i 的 drifted = original * 1.05^i
            icu_uti = [m for m in loaded if m.department == "ICU" and m.metric_type == MetricType.UTI]
            icu_uti.sort(key=lambda x: x.date)
            drift_factor = 1.05
            for i, m in enumerate(icu_uti):
                # 从原始数据获取基准值
                orig = [x for x in metrics if x.department == "ICU" and x.metric_type == MetricType.UTI and x.date == m.date]
                if orig:
                    expected = orig[0].rate * (drift_factor ** i)
                    assert abs(m.rate - expected) < 0.01, f"Month {i+1}: expected {expected:.4f}, got {m.rate:.4f}"

            # 验证暴发效果：神外VAP在10-11月（索引9,10）应约为原始值的3倍
            sn_vap = [m for m in loaded if m.department == "神外" and m.metric_type == MetricType.VAP]
            sn_vap.sort(key=lambda x: x.date)
            # 从原始metrics获取基准值
            orig_sn_vap = [m for m in metrics if m.department == "神外" and m.metric_type == MetricType.VAP]
            orig_sn_vap.sort(key=lambda x: x.date)
            # 索引9,10是10月和11月，应该约为原始值*3
            assert abs(sn_vap[9].rate - orig_sn_vap[9].rate * 3.0) < 0.5, \
                f"Oct outbreak: expected ~{orig_sn_vap[9].rate * 3:.4f}, got {sn_vap[9].rate:.4f}"
            assert abs(sn_vap[10].rate - orig_sn_vap[10].rate * 3.0) < 0.5, \
                f"Nov outbreak: expected ~{orig_sn_vap[10].rate * 3:.4f}, got {sn_vap[10].rate:.4f}"
        finally:
            os.unlink(tmp_path)
