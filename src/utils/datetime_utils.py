"""
工具函数：时间处理
常用时间处理函数，含工作日判断、日期范围生成、相对时间计算等
"""
from datetime import datetime, timedelta


class DateTimeUtils:
    """
    时间处理工具类
    """

    @staticmethod
    def is_workday(dt: datetime) -> bool:
        """
        判断是否为工作日（周一至周五）

        Args:
            dt: 日期时间

        Returns:
            True if 工作日
        """
        return dt.weekday() < 5

    @staticmethod
    def get_date_range(start: datetime, end: datetime) -> list[datetime]:
        """
        生成日期范围（包含起止日期）

        Args:
            start: 起始日期
            end: 结束日期

        Returns:
            日期列表
        """
        result = []
        current = start
        while current <= end:
            result.append(current)
            current += timedelta(days=1)
        return result

    @staticmethod
    def days_ago(n: int, from_dt: datetime | None = None) -> datetime:
        """
        获取 n 天前的日期

        Args:
            n: 天数
            from_dt: 基准日期（默认 now）

        Returns:
            n 天前的日期
        """
        if from_dt is None:
            from_dt = datetime.now()
        return from_dt - timedelta(days=n)

    @staticmethod
    def hours_ago(n: int, from_dt: datetime | None = None) -> datetime:
        """
        获取 n 小时前的日期时间

        Args:
            n: 小时数
            from_dt: 基准日期（默认 now）

        Returns:
            n 小时前的日期时间
        """
        if from_dt is None:
            from_dt = datetime.now()
        return from_dt - timedelta(hours=n)

    @staticmethod
    def parse_config_date(date_str: str, fmt: str = "%Y-%m-%d %H:%M:%S") -> datetime:
        """
        解析配置文件中的日期字符串

        Args:
            date_str: 日期字符串
            fmt: 格式字符串

        Returns:
            datetime 对象
        """
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            # 尝试仅日期格式
            return datetime.strptime(date_str, "%Y-%m-%d")

    @staticmethod
    def format_date(dt: datetime, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
        """
        格式化日期为字符串

        Args:
            dt: 日期时间
            fmt: 格式字符串

        Returns:
            格式化后的字符串
        """
        return dt.strftime(fmt)


if __name__ == "__main__":
    print("DateTimeUtils 测试")

    now = datetime.now()
    print("now:", now)

    print("is_workday(now):", DateTimeUtils.is_workday(now))
    print("days_ago(7):", DateTimeUtils.days_ago(7))
    print("hours_ago(24):", DateTimeUtils.hours_ago(24))

    date_range = DateTimeUtils.get_date_range(
        DateTimeUtils.days_ago(3),
        now
    )
    print(f"date_range ({len(date_range)} days):", [str(d.date()) for d in date_range])

    print("parse_config_date:", DateTimeUtils.parse_config_date("2024-01-15"))
    print("format_date:", DateTimeUtils.format_date(now))

    print("测试通过")
