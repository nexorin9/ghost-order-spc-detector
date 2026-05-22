"""
历史基线持久化模块
将每次检测的 p̄ 基线保存到 JSON 文件，下次运行时自动加载
"""
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from src.engine.multi_dim_engine import MultiDimSpCEngine
from src.engine.spc_engine import PChart


class BaselineStore:
    """
    基线存储器

    保存和加载多维度 SPC 引擎的基线数据（UCL/LCL/p_bar），
    避免每次运行时都需要从历史数据重新计算。
    """

    def __init__(self, path: str = "data/baseline.json"):
        """
        初始化基线存储器

        Args:
            path: 基线文件路径（相对于项目根目录）
        """
        self.path = Path(path)
        self._baselines: dict[str, dict[str, dict[str, dict]]] = {}

    def _ensure_dir(self) -> None:
        """确保父目录存在"""
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, engine: MultiDimSpCEngine) -> None:
        """
        保存引擎的基线数据到文件

        Args:
            engine: MultiDimSpCEngine 实例（需先运行 detect()）
        """
        self._ensure_dir()

        # 构建基线数据结构
        baselines: dict[str, dict[str, dict[str, dict]]] = {}

        for dept, doctors in engine._charts.items():
            baselines[dept] = {}
            for doctor, order_types in doctors.items():
                baselines[dept][doctor] = {}
                for order_type, chart in order_types.items():
                    ucl, lcl, p_bar = chart.get_control_limits()
                    baselines[dept][doctor][order_type] = {
                        "ucl": ucl,
                        "lcl": lcl,
                        "p_bar": p_bar,
                        "is_cold_start": chart.is_cold_start,
                    }

        data = {
            "version": "1.0",
            "saved_at": datetime.now().isoformat(),
            "baselines": baselines,
        }

        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load(self) -> dict[str, dict[str, dict[str, dict]]] | None:
        """
        从文件加载基线数据

        Returns:
            基线字典或 None（若文件不存在）
        """
        if not self.path.exists():
            return None

        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)

            return data.get("baselines", {})
        except (OSError, json.JSONDecodeError):
            return None

    def load_into_engine(self, engine: MultiDimSpCEngine) -> bool:
        """
        将基线数据加载到引擎中

        Args:
            engine: MultiDimSpCEngine 实例

        Returns:
            是否成功加载（False 表示基线文件不存在或格式错误）
        """
        baselines = self.load()
        if baselines is None:
            return False

        try:
            # 确保 charts 结构存在
            if not hasattr(engine, '_charts') or not engine._charts:
                engine._charts = defaultdict(lambda: defaultdict(dict))

            for dept, doctors in baselines.items():
                for doctor, order_types in doctors.items():
                    for order_type, baseline in order_types.items():
                        # 恢复控制限到 PChart
                        p_bar = baseline["p_bar"]
                        ucl = baseline["ucl"]
                        lcl = baseline["lcl"]
                        is_cold_start = baseline.get("is_cold_start", False)

                        # 创建新的 PChart 并设置内部状态
                        chart = PChart()
                        chart._p_bar = p_bar
                        chart._ucl = ucl
                        chart._lcl = lcl
                        chart._cold_start = is_cold_start

                        # 存入 charts
                        engine._charts[dept][doctor][order_type] = chart

            return True
        except (KeyError, TypeError):
            return False

    def get_baseline_info(self) -> dict | None:
        """
        获取基线文件的基本信息

        Returns:
            包含 version、saved_at、num_entries 的字典，或 None
        """
        baselines = self.load()
        if baselines is None:
            return None

        count = 0
        for dept, doctors in baselines.items():
            for doctor, order_types in doctors.items():
                count += len(order_types)

        return {
            "version": "1.0",
            "saved_at": datetime.now().isoformat(),
            "num_entries": count,
        }

    def clear(self) -> None:
        """删除基线文件"""
        if self.path.exists():
            self.path.unlink()


def save_baseline(baseline_data: dict, path: str) -> None:
    """
    保存基线数据的快捷函数

    Args:
        baseline_data: 基线数据字典
        path: 保存路径
    """
    store = BaselineStore(path)
    store._baselines = baseline_data
    store._ensure_dir()

    data = {
        "version": "1.0",
        "saved_at": datetime.now().isoformat(),
        "baselines": baseline_data,
    }

    with open(store.path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_baseline(path: str) -> dict | None:
    """
    加载基线数据的快捷函数

    Args:
        path: 文件路径

    Returns:
        基线数据字典或 None
    """
    store = BaselineStore(path)
    return store.load()


if __name__ == "__main__":
    # 简单测试
    print("BaselineStore 测试")

    # 创建临时测试数据
    from datetime import datetime

    from src.adapters.his_model import Order
    from src.engine.multi_dim_engine import MultiDimSpCEngine

    # 生成测试医嘱
    orders = []
    for i in range(100):
        is_ghost = i % 10 == 9
        orders.append(Order(
            order_no=f"ORD{i:04d}",
            patient_id=f"P{i:04d}",
            doctor=f"Doctor{i % 3}",
            dept=f"Dept{i % 2}",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=None if is_ghost else datetime(2024, 1, 2),
            cancel_time=None,
        ))

    # 构建并检测
    engine = MultiDimSpCEngine()
    engine.build_matrix(orders)
    alerts = engine.detect(cold_start=False)

    # 保存基线
    store = BaselineStore("data/test_baseline.json")
    store.save(engine)
    print(f"基线已保存到 {store.path}")

    # 重新构建引擎并加载基线
    engine2 = MultiDimSpCEngine()
    engine2.build_matrix(orders)
    engine2.detect(cold_start=False)

    loaded = store.load_into_engine(engine2)
    print(f"基线加载结果: {loaded}")

    # 验证
    if alerts and engine._charts:
        dept0 = list(engine._charts.keys())[0]
        doctor0 = list(engine._charts[dept0].keys())[0]
        order0 = list(engine._charts[dept0][doctor0].keys())[0]

        orig = engine._charts[dept0][doctor0][order0]
        restored = engine2._charts[dept0][doctor0][order0]

        print(f"原始基线 - UCL: {orig._ucl:.4f}, LCL: {orig._lcl:.4f}, p_bar: {orig._p_bar:.4f}")
        print(f"恢复基线 - UCL: {restored._ucl:.4f}, LCL: {restored._lcl:.4f}, p_bar: {restored._p_bar:.4f}")

        assert orig._ucl == restored._ucl, "UCL 不匹配"
        assert orig._lcl == restored._lcl, "LCL 不匹配"
        assert orig._p_bar == restored._p_bar, "p_bar 不匹配"

        print("\nBaselineStore 测试通过")
