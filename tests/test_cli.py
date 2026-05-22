"""
CLI 入口单元测试
测试 CLI 命令行接口
"""
import pytest
from click.testing import CliRunner
from src.cli.cli import cli


class TestCLI:
    """测试 CLI 命令"""

    def test_cli_version(self):
        """测试版本号"""
        runner = CliRunner()
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_cli_help(self):
        """测试帮助信息"""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "幽灵医嘱" in result.output or "ghost" in result.output.lower()

    def test_load_data_help(self):
        """测试 load-data 子命令帮助"""
        runner = CliRunner()
        result = runner.invoke(cli, ["load-data", "--help"])
        assert result.exit_code == 0

    def test_detect_help(self):
        """测试 detect 子命令帮助"""
        runner = CliRunner()
        result = runner.invoke(cli, ["detect", "--help"])
        assert result.exit_code == 0

    def test_report_help(self):
        """测试 report 子命令帮助"""
        runner = CliRunner()
        result = runner.invoke(cli, ["report", "--help"])
        assert result.exit_code == 0

    def test_run_help(self):
        """测试 run 子命令帮助"""
        runner = CliRunner()
        result = runner.invoke(cli, ["run", "--help"])
        assert result.exit_code == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])