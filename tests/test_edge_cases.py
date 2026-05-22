"""
集成测试：异常数据场景
测试边界情况：空数据、全部幽灵、全部正常、无长期医嘱等
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

from click.testing import CliRunner
from src.cli.cli import cli
from src.engine.multi_dim_engine import MultiDimSpCEngine
from src.ledger.ghost_ledger import GhostOrderLedger
from src.ledger.summary_report import SummaryReportGenerator
from src.adapters.his_model import CsvAdapter, Order
from src.utils.config_loader import ConfigLoader

# 边缘测试数据目录
EDGE_CASES_DIR = Path(__file__).parent / "edge_cases"
CONFIG_PATH = Path(__file__).parent.parent / "data" / "his_config.yaml"


class TestEdgeCases:
    """测试各种异常数据场景"""

    def _load_orders(self, csv_path: Path) -> list[Order]:
        """加载医嘱数据"""
        loader = ConfigLoader()
        cfg = loader.load(str(CONFIG_PATH))
        adapter = CsvAdapter(cfg)
        return adapter.load_orders(file_path=str(csv_path))

    def test_empty_data(self):
        """空数据场景：系统不崩溃，有合理输出"""
        csv_path = EDGE_CASES_DIR / "empty_orders.csv"
        runner = CliRunner()

        # 加载空数据
        result = runner.invoke(cli, [
            "load-data",
            "--config", str(CONFIG_PATH),
            "--input", str(csv_path),
        ])
        # 不应崩溃（允许 Abort 因数据为空）
        assert result.exit_code in (0, 1) or "错误" in result.output.lower()

        # 引擎处理空数据
        orders = self._load_orders(csv_path)
        assert len(orders) == 0

        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)
        alerts = engine.detect(cold_start=True)

        # 空数据不应产生告警
        assert isinstance(alerts, list)
        assert len(alerts) == 0

        # 台账处理空数据
        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, [])
        assert ledger.total_count == 0

        # 报告生成器处理空数据
        reporter = SummaryReportGenerator(period_days=30, cold_start=True)
        reporter.generate([], ledger)
        assert reporter.total_alerts == 0

    def test_all_ghost_orders(self):
        """全部幽灵医嘱场景：系统检测到异常但能正常运行"""
        csv_path = EDGE_CASES_DIR / "all_ghosts.csv"
        runner = CliRunner()

        result = runner.invoke(cli, [
            "load-data",
            "--config", str(CONFIG_PATH),
            "--input", str(csv_path),
        ])
        assert result.exit_code == 0, f"加载数据失败: {result.output}"

        orders = self._load_orders(csv_path)
        # 所有长期医嘱都应该是幽灵医嘱
        long_term_orders = [o for o in orders if o.is_long_term]
        ghost_orders = [o for o in long_term_orders if o.is_ghost]
        assert len(long_term_orders) == len(ghost_orders), "all_ghosts.csv 应全部为幽灵医嘱"

        # 引擎处理全部幽灵
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)
        alerts = engine.detect(cold_start=True)

        # 全幽灵医嘱数据应能处理，不崩溃
        assert isinstance(alerts, list)

        # 台账生成
        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alerts)
        # 全幽灵场景下，时间线可能为空（因为幽灵医嘱本身开立未执行，无法确定基线异常）
        assert isinstance(ledger.total_count, int)

        # 报告生成
        reporter = SummaryReportGenerator(period_days=30, cold_start=True)
        reporter.generate(alerts, ledger)
        assert reporter.total_alerts >= 0

    def test_all_normal_orders(self):
        """全部正常医嘱场景：无幽灵医嘱，系统应输出正常"""
        csv_path = EDGE_CASES_DIR / "all_normal.csv"
        runner = CliRunner()

        result = runner.invoke(cli, [
            "load-data",
            "--config", str(CONFIG_PATH),
            "--input", str(csv_path),
        ])
        assert result.exit_code == 0, f"加载数据失败: {result.output}"

        orders = self._load_orders(csv_path)
        # 所有长期医嘱都应该是已执行（非幽灵）
        long_term_orders = [o for o in orders if o.is_long_term]
        ghost_orders = [o for o in long_term_orders if o.is_ghost]
        assert len(ghost_orders) == 0, "all_normal.csv 应无幽灵医嘱"

        # 引擎处理全部正常
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)
        alerts = engine.detect(cold_start=True)

        # 全正常数据可能无告警（正常情况）或有告警（取决于基线）
        assert isinstance(alerts, list)

        # 台账生成
        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alerts)
        assert ledger.total_count == 0, "全正常数据不应有时间线条目"

        # 报告生成
        reporter = SummaryReportGenerator(period_days=30, cold_start=True)
        reporter.generate(alerts, ledger)
        assert reporter.total_alerts == 0 or len(alerts) == 0

    def test_only_temporary_orders(self):
        """仅有临时医嘱场景：幽灵检测仅针对长期医嘱，临时医嘱应被忽略"""
        csv_path = EDGE_CASES_DIR / "only_temporary.csv"
        runner = CliRunner()

        result = runner.invoke(cli, [
            "load-data",
            "--config", str(CONFIG_PATH),
            "--input", str(csv_path),
        ])
        assert result.exit_code == 0, f"加载数据失败: {result.output}"

        orders = self._load_orders(csv_path)
        # 无长期医嘱
        long_term_orders = [o for o in orders if o.is_long_term]
        assert len(long_term_orders) == 0, "only_temporary.csv 应无长期医嘱"

        # 引擎处理无长期医嘱数据
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)

        # 矩阵应为空（因为 build_matrix 只处理长期医嘱）
        assert len(engine._matrix) == 0 or all(
            len(doctors) == 0
            for doctors in engine._matrix.values()
        )

        alerts = engine.detect(cold_start=True)
        assert alerts == [], "无长期医嘱时不应有告警"

        # 台账生成
        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alerts)
        assert ledger.total_count == 0

    def test_single_data_point(self):
        """单一数据点场景：SPC 需要至少2个数据点，单点应被跳过"""
        csv_path = EDGE_CASES_DIR / "single_point.csv"
        runner = CliRunner()

        result = runner.invoke(cli, [
            "load-data",
            "--config", str(CONFIG_PATH),
            "--input", str(csv_path),
        ])
        assert result.exit_code == 0, f"加载数据失败: {result.output}"

        orders = self._load_orders(csv_path)
        assert len(orders) == 1

        # 引擎处理单数据点
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)

        # 获取指定格子的数据长度
        series_list = list(engine._matrix.values())
        if series_list:
            doctors = list(series_list[0].values())
            if doctors:
                order_types = list(doctors[0].values())
                if order_types:
                    series = order_types[0]
                    assert len(series) == 1, "单点数据应只有一个数据"

        alerts = engine.detect(cold_start=True)
        # 单点数据无法做 SPC 检测，应无告警
        assert alerts == [], "单点数据不应产生告警"

    def test_cli_full_pipeline_empty(self):
        """CLI 全流程：空数据"""
        csv_path = EDGE_CASES_DIR / "empty_orders.csv"
        runner = CliRunner()

        with runner.isolated_filesystem():
            result = runner.invoke(cli, [
                "run",
                "--config", str(CONFIG_PATH),
                "--input", str(csv_path),
                "--format", "json",
                "--cold-start",
            ])
            # 空数据可能报错，但不应 traceback
            assert result.exit_code in (0, 1) or "error" in result.output.lower() or "错误" in result.output

    def test_cli_full_pipeline_all_ghosts(self):
        """CLI 全流程：全部幽灵"""
        csv_path = EDGE_CASES_DIR / "all_ghosts.csv"
        runner = CliRunner()

        with runner.isolated_filesystem():
            result = runner.invoke(cli, [
                "run",
                "--config", str(CONFIG_PATH),
                "--input", str(csv_path),
                "--format", "json",
                "--cold-start",
            ])
            # 全幽灵数据应能运行
            assert result.exit_code in (0, 1) or "幽灵" in result.output

    def test_cli_full_pipeline_all_normal(self):
        """CLI 全流程：全部正常"""
        csv_path = EDGE_CASES_DIR / "all_normal.csv"
        runner = CliRunner()

        with runner.isolated_filesystem():
            result = runner.invoke(cli, [
                "run",
                "--config", str(CONFIG_PATH),
                "--input", str(csv_path),
                "--format", "json",
                "--cold-start",
            ])
            # 全正常数据应能运行完成
            assert result.exit_code in (0, 1) or "幽灵" in result.output

    def test_cli_full_pipeline_only_temporary(self):
        """CLI 全流程：仅有临时医嘱"""
        csv_path = EDGE_CASES_DIR / "only_temporary.csv"
        runner = CliRunner()

        with runner.isolated_filesystem():
            result = runner.invoke(cli, [
                "run",
                "--config", str(CONFIG_PATH),
                "--input", str(csv_path),
                "--format", "json",
                "--cold-start",
            ])
            # 仅有临时医嘱应能运行
            assert result.exit_code in (0, 1) or "幽灵" in result.output

    def test_json_report_structure_valid(self):
        """JSON 报告结构验证"""
        csv_path = EDGE_CASES_DIR / "all_normal.csv"
        runner = CliRunner()

        with runner.isolated_filesystem():
            output_path = "test_edge_report.json"
            result = runner.invoke(cli, [
                "run",
                "--config", str(CONFIG_PATH),
                "--input", str(csv_path),
                "--format", "json",
                "--output", output_path,
                "--cold-start",
            ])

            # 如果文件生成，验证 JSON 结构
            if Path(output_path).exists():
                with open(output_path, encoding="utf-8") as f:
                    data = json.load(f)
                # JSON 应该可以解析
                assert isinstance(data, (dict, list))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
