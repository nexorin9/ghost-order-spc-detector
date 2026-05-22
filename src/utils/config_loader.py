"""
工具函数：配置加载器
加载 his_config.yaml，支持字段映射验证和默认值填充
"""
from pathlib import Path
from typing import Any

import yaml


class ConfigLoader:
    """
    配置加载器

    加载 HIS 配置文件（YAML 格式），验证必需字段，
    提供字段映射查询。
    """

    REQUIRED_FIELDS = [
        "order_no",
        "patient_id",
        "doctor",
        "dept",
        "order_type",
        "create_time",
        "execute_time",
        "cancel_time",
    ]

    def load(self, config_path: str) -> dict[str, Any]:
        """
        加载并验证 YAML 配置文件

        Args:
            config_path: 配置文件路径

        Returns:
            配置字典
        """
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(path, encoding="utf-8") as f:
            config = yaml.safe_load(f)

        if not config:
            raise ValueError("配置文件为空")

        # 验证字段映射
        self.validate_mapping(config)

        return config

    def validate_mapping(self, config: dict) -> bool:
        """
        验证配置中的字段映射是否存在

        Args:
            config: 配置字典

        Returns:
            True if valid

        Raises:
            ValueError: 缺少必需字段
        """
        column_mapping: dict[str, Any] = config.get("column_mapping", config.get("field_mapping", {}))
        for field in self.REQUIRED_FIELDS:
            if field not in column_mapping:
                # 检查是否有 skip_header 或其他配置
                if field in ["skip_header"]:
                    continue
                raise ValueError(f"缺少必需字段映射: {field}")

        return True

    def get_field_mapping(self, config: dict) -> dict[str, str]:
        """
        获取标准字段名→实际列名的映射

        Args:
            config: 配置字典

        Returns:
            {标准字段名: 实际列名}
        """
        return config.get("column_mapping", config.get("field_mapping", {}))

    def get_adapter_type(self, config: dict) -> str:
        """
        获取适配器类型

        Args:
            config: 配置字典

        Returns:
            'csv' 或 'sqlite'
        """
        return config.get("adapter_type", "csv")

    def get_date_format(self, config: dict) -> str:
        """
        获取日期格式字符串

        Args:
            config: 配置字典

        Returns:
            日期格式字符串（如 "%Y-%m-%d %H:%M:%S"）
        """
        return config.get("date_format", "%Y-%m-%d %H:%M:%S")


if __name__ == "__main__":
    print("ConfigLoader 测试")

    # 创建测试配置
    test_config = {
        "adapter_type": "csv",
        "column_mapping": {
            "order_no": "order_no",
            "patient_id": "patient_id",
            "doctor": "doctor",
            "dept": "dept",
            "order_type": "order_type",
            "create_time": "create_time",
            "execute_time": "execute_time",
            "cancel_time": "cancel_time",
            "skip_header": True,
        },
        "date_format": "%Y-%m-%d %H:%M:%S",
    }

    loader = ConfigLoader()
    print("validate_mapping:", loader.validate_mapping(test_config))
    print("get_field_mapping:", loader.get_field_mapping(test_config))
    print("get_adapter_type:", loader.get_adapter_type(test_config))
    print("get_date_format:", loader.get_date_format(test_config))

    print("测试通过")
