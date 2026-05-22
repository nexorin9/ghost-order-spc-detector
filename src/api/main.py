"""
FastAPI REST API
支持 POST 上传数据执行检测，GET 查询历史告警记录
"""
import sys
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, UploadFile
from pydantic import BaseModel

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.adapters.his_model import CsvAdapter, Order
from src.engine.multi_dim_engine import AlertCell, MultiDimSpCEngine
from src.ledger.ghost_ledger import GhostOrderLedger
from src.utils.baseline_store import BaselineStore
from src.utils.config_loader import ConfigLoader

app = FastAPI(
    title="幽灵医嘱 SPC 检测 API",
    description="交叉比对 HIS 医嘱系统「开立」与「执行确认」记录，用统计过程控制（SPC）检测异常医嘱",
    version="0.1.0",
)

# 内存中存储最近一次检测结果（用于 GET /alerts）
_latest_alerts: list[AlertCell] = []
_latest_orders: list[Order] = []


class DetectRequest(BaseModel):
    """检测请求参数"""
    cold_start: bool = False
    period_days: int = 30


class AlertResponse(BaseModel):
    """告警响应格式"""
    dept: str
    doctor: str
    order_type: str
    p_val: float
    ucl: float
    lcl: float
    p_bar: float
    n_total: int
    d_ghost: int
    is_cold_start: bool


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    timestamp: str


@app.get("/health", response_model=HealthResponse)
def health_check():
    """
    健康检查接口
    """
    return HealthResponse(
        status="ok",
        version="0.1.0",
        timestamp=datetime.now().isoformat(),
    )


@app.post("/detect", response_model=list[AlertResponse])
async def detect(
    config: UploadFile,
    data: UploadFile,
    cold_start: bool = Query(False, description="是否冷启动模式"),
    period_days: int = Query(30, description="检测周期（天）"),
):
    """
    上传数据和配置，执行 SPC 幽灵医嘱检测

    - **config**: HIS 配置文件（YAML格式）
    - **data**: 医嘱数据文件（CSV格式）
    - **cold_start**: 是否冷启动（无历史基线）
    - **period_days**: 检测周期
    """
    global _latest_alerts, _latest_orders

    try:
        # 保存上传的配置文件到临时文件
        config_content = await config.read()
        config_path = "/tmp/his_config.yaml"
        with open(config_path, "wb") as f:
            f.write(config_content)

        # 保存上传的数据文件到临时文件
        data_content = await data.read()
        data_path = "/tmp/orders.csv"
        with open(data_path, "wb") as f:
            f.write(data_content)

        # 加载配置和数据
        loader = ConfigLoader()
        cfg = loader.load(config_path)
        adapter = CsvAdapter(cfg)
        orders = adapter.load_orders(file_path=data_path)
        _latest_orders = orders

        # 构建多维 SPC 引擎
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)

        # 尝试加载历史基线
        baseline_store = BaselineStore("data/baseline.json")
        baseline_loaded = False
        if not cold_start:
            baseline_loaded = baseline_store.load_into_engine(engine)
            if baseline_loaded:
                pass  # 已加载历史基线

        alerts = engine.detect(
            cold_start=cold_start or not baseline_loaded,
            use_existing_baseline=baseline_loaded
        )
        _latest_alerts = alerts

        # 保存基线供下次使用
        baseline_store.save(engine)

        # 构建台账
        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alerts)

        # 转换为响应格式
        result = []
        for a in alerts:
            result.append(AlertResponse(
                dept=a.dept,
                doctor=a.doctor,
                order_type=a.order_type,
                p_val=a.p_val,
                ucl=a.ucl,
                lcl=a.lcl,
                p_bar=a.p_bar,
                n_total=a.n_total,
                d_ghost=a.d_ghost,
                is_cold_start=a.is_cold_start,
            ))

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/alerts", response_model=list[AlertResponse])
def get_alerts(
    limit: int = Query(100, description="返回数量限制"),
):
    """
    查询最近一次检测的告警记录

    - **limit**: 返回数量限制（默认100）
    """
    global _latest_alerts

    if not _latest_alerts:
        raise HTTPException(status_code=404, detail="暂无告警记录，请先调用 /detect")

    result = []
    for a in _latest_alerts[:limit]:
        result.append(AlertResponse(
            dept=a.dept,
            doctor=a.doctor,
            order_type=a.order_type,
            p_val=a.p_val,
            ucl=a.ucl,
            lcl=a.lcl,
            p_bar=a.p_bar,
            n_total=a.n_total,
            d_ghost=a.d_ghost,
            is_cold_start=a.is_cold_start,
        ))

    return result


@app.get("/timeline")
def get_timeline(
    dept: str | None = Query(None, description="病区筛选"),
    doctor: str | None = Query(None, description="医生筛选"),
):
    """
    查询最近一次检测的幽灵医嘱时间线

    - **dept**: 病区筛选（可选）
    - **doctor**: 医生筛选（可选）
    """
    global _latest_alerts, _latest_orders

    if not _latest_orders or not _latest_alerts:
        raise HTTPException(status_code=404, detail="暂无时间线数据，请先调用 /detect")

    # 构建台账
    ledger = GhostOrderLedger()
    ledger.build_timeline(_latest_orders, _latest_alerts)

    # 获取时间线
    entries = ledger.to_dict_list()

    # 筛选
    if dept:
        entries = [e for e in entries if e["dept"] == dept]
    if doctor:
        entries = [e for e in entries if e["doctor"] == doctor]

    return {
        "total": len(entries),
        "entries": entries,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
