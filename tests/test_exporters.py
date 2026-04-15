"""
导出模块测试
验证 CSV/JSON 导出功能正确性
"""
import csv
import json
import os
import tempfile
from datetime import date

import pytest

from src.data_models import MetricType
from src.exporters import (
    export_alerts_csv,
    export_alerts_json,
    export_overview_json,
    export_risk_matrix_csv,
)


class TestExportAlertsCSV:
    """测试 export_alerts_csv 功能"""

    def test_export_single_alert(self):
        alerts = [
            {
                "department": "ICU",
                "metric_type": MetricType.UTI,
                "date": date(2024, 1, 15),
                "value": 5.2,
                "level": "WARNING",
                "alert_type": "UCL_VIOLATION",
                "description": "发生率超出UCL控制限",
            }
        ]
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".csv", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_alerts_csv(alerts, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            assert len(rows) == 1
            assert rows[0]["department"] == "ICU"
            assert rows[0]["metric_type"] == "UTI"
            assert rows[0]["date"] == "2024-01-15"
            assert rows[0]["value"] == "5.2"
            assert rows[0]["level"] == "WARNING"
        finally:
            os.unlink(filepath)

    def test_export_multiple_alerts(self):
        alerts = [
            {
                "department": "ICU",
                "metric_type": MetricType.UTI,
                "date": date(2024, 1, 15),
                "value": 5.2,
                "level": "WARNING",
                "alert_type": "UCL_VIOLATION",
                "description": "告警1",
            },
            {
                "department": "神外",
                "metric_type": MetricType.VAP,
                "date": date(2024, 2, 20),
                "value": 8.1,
                "level": "CRITICAL",
                "alert_type": "WE_RULE2",
                "description": "连续6点递增",
            },
        ]
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".csv", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_alerts_csv(alerts, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            assert len(rows) == 2
            assert rows[0]["department"] == "ICU"
            assert rows[1]["department"] == "神外"
        finally:
            os.unlink(filepath)

    def test_export_empty_alerts(self):
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".csv", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_alerts_csv([], filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            # 空列表应写入带表头的空文件
            assert len(rows) == 0
            # 表头应存在
            assert reader.fieldnames is not None
        finally:
            os.unlink(filepath)


class TestExportAlertsJSON:
    """测试 export_alerts_json 功能"""

    def test_export_single_alert(self):
        alerts = [
            {
                "department": "ICU",
                "metric_type": MetricType.UTI,
                "date": date(2024, 1, 15),
                "value": 5.2,
                "level": "WARNING",
                "alert_type": "UCL_VIOLATION",
                "description": "发生率超出UCL控制限",
            }
        ]
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_alerts_json(alerts, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert len(data) == 1
            assert data[0]["department"] == "ICU"
            assert data[0]["metric_type"] == "UTI"
            assert data[0]["date"] == "2024-01-15"
        finally:
            os.unlink(filepath)

    def test_export_multiple_alerts(self):
        alerts = [
            {
                "department": "ICU",
                "metric_type": MetricType.UTI,
                "date": date(2024, 1, 15),
                "value": 5.2,
                "level": "WARNING",
                "alert_type": "UCL_VIOLATION",
                "description": "告警1",
            },
            {
                "department": "神外",
                "metric_type": MetricType.VAP,
                "date": date(2024, 2, 20),
                "value": 8.1,
                "level": "CRITICAL",
                "alert_type": "WE_RULE2",
                "description": "连续6点递增",
            },
        ]
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_alerts_json(alerts, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert len(data) == 2
            assert data[0]["department"] == "ICU"
            assert data[1]["department"] == "神外"
        finally:
            os.unlink(filepath)

    def test_export_empty_alerts(self):
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_alerts_json([], filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert data == []
        finally:
            os.unlink(filepath)


class TestExportOverviewJSON:
    """测试 export_overview_json 功能"""

    def test_export_overview(self):
        overview = {
            "total_departments": 3,
            "total_months": 12,
            "total_alerts": 5,
            "top_risk_departments": ["ICU", "神外"],
            "departments": {
                "ICU": {
                    "metrics": {
                        "UTI": {"risk_score": 45, "alert_count": 2},
                        "CLABSI": {"risk_score": 20, "alert_count": 1},
                        "VAP": {"risk_score": 30, "alert_count": 0},
                    },
                    "risk_score": 45,
                },
                "神外": {
                    "metrics": {
                        "UTI": {"risk_score": 10, "alert_count": 0},
                        "CLABSI": {"risk_score": 15, "alert_count": 1},
                        "VAP": {"risk_score": 80, "alert_count": 2},
                    },
                    "risk_score": 80,
                },
            },
        }
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_overview_json(overview, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert data["total_departments"] == 3
            assert data["total_alerts"] == 5
            assert data["departments"]["ICU"]["risk_score"] == 45
        finally:
            os.unlink(filepath)


class TestExportRiskMatrixCSV:
    """测试 export_risk_matrix_csv 功能"""

    def test_export_risk_matrix(self):
        overview = {
            "departments": {
                "ICU": {
                    "metrics": {
                        "UTI": {"risk_score": 45, "top_alert_type": "WE_RULE1"},
                        "CLABSI": {"risk_score": 20, "top_alert_type": "UCL_VIOLATION"},
                        "VAP": {"risk_score": 30, "top_alert_type": ""},
                    },
                    "risk_score": 45,
                    "top_alert_type": "WE_RULE1",
                },
                "神外": {
                    "metrics": {
                        "UTI": {"risk_score": 10, "top_alert_type": ""},
                        "CLABSI": {"risk_score": 15, "top_alert_type": ""},
                        "VAP": {"risk_score": 80, "top_alert_type": "UCL_VIOLATION"},
                    },
                    "risk_score": 80,
                    "top_alert_type": "UCL_VIOLATION",
                },
            }
        }
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".csv", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_risk_matrix_csv(overview, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            assert len(rows) == 2
            # 找到 ICU 行
            icu_row = next(r for r in rows if r["department"] == "ICU")
            assert icu_row["UTI"] == "45"
            assert icu_row["CLABSI"] == "20"
            assert icu_row["VAP"] == "30"
            assert icu_row["max_risk"] == "45"
            # 找到 神外 行
            shenwai_row = next(r for r in rows if r["department"] == "神外")
            assert shenwai_row["VAP"] == "80"
            assert shenwai_row["max_risk"] == "80"
            assert shenwai_row["top_alert_type"] == "UCL_VIOLATION"
        finally:
            os.unlink(filepath)

    def test_export_empty_overview(self):
        overview = {"departments": {}}
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".csv", encoding="utf-8") as f:
            filepath = f.name
        try:
            export_risk_matrix_csv(overview, filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            # 表头存在，无数据行
            assert len(rows) == 0
            assert reader.fieldnames == ["department", "UTI", "CLABSI", "VAP", "max_risk", "top_alert_type"]
        finally:
            os.unlink(filepath)
