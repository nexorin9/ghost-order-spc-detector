"""
趋势描述生成器（弱 LLM）
用少量 LLM API 调用（或模板填充）生成趋势描述文字，
描述本周幽灵医嘱率较上周相比升/降，供汇报使用。
LLM 仅为措辞，不做判断。
"""
import os
import re


class TrendDescriber:
    """
    趋势描述生成器

    支持两种模式：
    1. 模板填充（无 LLM API key 时使用）
    2. LLM 生成（当 OPENAI_API_KEY 或 ANTHROPIC_API_KEY 环境变量存在时）

    LLM 生成的描述限制在 50 字以内。
    """

    DEFAULT_TEMPLATE = (
        "当前幽灵医嘱率为 {current_rate:.2f}%，"
        "较上周期 {direction_text}。"
    )

    def __init__(self, api_key: str | None = None):
        """
        初始化趋势描述生成器

        Args:
            api_key: LLM API 密钥（可选）。若为 None，则从环境变量 OPENAI_API_KEY 或 ANTHROPIC_API_KEY 获取。
        """
        self.api_key = api_key or self._get_api_key()
        self._use_llm = bool(self.api_key)

    def _get_api_key(self) -> str | None:
        """从环境变量获取 API key"""
        return os.environ.get("OPENAI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")

    def describe_trend(
        self,
        current_rate: float,
        previous_rate: float | None = None,
    ) -> str:
        """
        生成趋势描述

        Args:
            current_rate: 当前周期幽灵率（0.0 ~ 1.0）
            previous_rate: 上周期幽灵率（可选，0.0 ~ 1.0）

        Returns:
            趋势描述字符串（限制 50 字以内）
        """
        if previous_rate is None or previous_rate == 0:
            # 无历史数据，使用单周期描述
            return self._template_fill_single(current_rate)

        change_abs = current_rate - previous_rate
        change_pct = (change_abs / previous_rate) * 100 if previous_rate > 0 else 0

        if self._use_llm:
            return self._llm_describe(current_rate, previous_rate, change_abs, change_pct)
        else:
            return self._template_fill(current_rate, previous_rate, change_abs, change_pct)

    def _template_fill_single(self, current_rate: float) -> str:
        """模板填充：单周期（无历史对比）"""
        current_pct = current_rate * 100
        if current_rate > 0.15:
            desc = f"当前幽灵率为 {current_pct:.1f}%，处于较高水平，需重点关注。"
        elif current_rate > 0.05:
            desc = f"当前幽灵率为 {current_pct:.1f}%，处于可控范围。"
        elif current_rate > 0:
            desc = f"当前幽灵率为 {current_pct:.1f}%，处于较低水平。"
        else:
            desc = "未检测到幽灵医嘱。"

        # 限制在 50 字以内
        return self._truncate(desc, 50)

    def _template_fill(
        self,
        current_rate: float,
        previous_rate: float,
        change_abs: float,
        change_pct: float,
    ) -> str:
        """模板填充：双周期对比"""
        current_pct = current_rate * 100
        prev_pct = previous_rate * 100
        change_pct_abs = abs(change_pct)

        if change_abs > 0.05:
            direction = "上升"
            direction_text = f"上升 {change_abs * 100:.1f} 个百分点（{prev_pct:.1f}%→{current_pct:.1f}%），增幅 {change_pct_abs:.0f}%，需重点关注"
        elif change_abs < -0.05:
            direction = "下降"
            direction_text = f"下降 {abs(change_abs) * 100:.1f} 个百分点（{prev_pct:.1f}%→{current_pct:.1f}%），降幅 {change_pct_abs:.0f}%，趋势向好"
        else:
            direction = "持平"
            direction_text = f"基本持平（{prev_pct:.1f}%→{current_pct:.1f}%），波动在正常范围内"

        desc = f"幽灵医嘱率{direction_text}。"
        return self._truncate(desc, 50)

    def _llm_describe(
        self,
        current_rate: float,
        previous_rate: float,
        change_abs: float,
        change_pct: float,
    ) -> str:
        """
        调用 LLM 生成趋势描述

        Args:
            current_rate: 当前周期幽灵率
            previous_rate: 上周期幽灵率
            change_abs: 绝对变化量
            change_pct: 百分比变化

        Returns:
            LLM 生成的描述（限制 50 字以内）
        """
        # 构建提示词
        current_pct = current_rate * 100
        prev_pct = previous_rate * 100
        change_abs_pct = change_abs * 100

        direction = "上升" if change_abs > 0 else "下降" if change_abs < 0 else "持平"

        prompt = (
            f"用一句话描述以下医疗数据趋势，不超过50字：\n"
            f"上周期幽灵医嘱率为 {prev_pct:.1f}%，"
            f"本周期为 {current_pct:.1f}%，"
            f"{direction}了 {abs(change_abs_pct):.1f} 个百分点。\n"
            f"请生成一句简洁的趋势描述，供医院医务科汇报使用。"
        )

        try:
            if "OPENAI_API_KEY" in os.environ or (self.api_key and self.api_key.startswith("sk-")):
                return self._call_openai(prompt)
            elif "ANTHROPIC_API_KEY" in os.environ or (self.api_key and self.api_key.startswith("sk-")):
                return self._call_anthropic(prompt)
            else:
                # 无法识别 API key 类型，降级到模板
                return self._template_fill(current_rate, previous_rate, change_abs, change_pct)
        except Exception:
            # LLM 调用失败，降级到模板
            return self._template_fill(current_rate, previous_rate, change_abs, change_pct)

    def _call_openai(self, prompt: str) -> str:
        """调用 OpenAI API"""
        import openai
        openai.api_key = self.api_key

        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "你是一个医疗数据趋势描述助手，请用50字以内的一句话描述趋势。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=60,
            temperature=0.7,
        )
        text = response.choices[0].message.content.strip()
        return self._truncate(text, 50)

    def _call_anthropic(self, prompt: str) -> str:
        """调用 Anthropic API"""
        import anthropic
        client = anthropic.Anthropic(api_key=self.api_key)

        response = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=60,
            messages=[
                {"role": "user", "content": prompt},
            ],
        )
        text = response.content[0].text.strip()
        return self._truncate(text, 50)

    def _truncate(self, text: str, max_len: int) -> str:
        """截断文本到最大长度（保留完整中文词）"""
        if len(text) <= max_len:
            return text

        # 尝试在 max_len 处截断，但保持中文词完整
        truncated = text[:max_len]
        # 找到最后一个完整词的位置
        match = re.search(r'[,，。；;、\s]+[^\s]*$', truncated)
        if match:
            return truncated[:match.start()].rstrip()
        return truncated


def describe_trend(
    current_rate: float,
    previous_rate: float | None = None,
    api_key: str | None = None,
) -> str:
    """
    快捷函数：生成趋势描述

    Args:
        current_rate: 当前周期幽灵率
        previous_rate: 上周期幽灵率（可选）
        api_key: LLM API 密钥（可选）

    Returns:
        趋势描述字符串
    """
    describer = TrendDescriber(api_key=api_key)
    return describer.describe_trend(current_rate, previous_rate)


if __name__ == "__main__":
    # 测试
    print("TrendDescriber 测试")
    print()

    # 测试1：无历史数据
    print("1. 无历史数据：")
    desc = describe_trend(0.15)
    print(f"   {desc}")
    print()

    # 测试2：有历史数据（上升）
    print("2. 有历史数据（上升）：")
    desc = describe_trend(current_rate=0.18, previous_rate=0.10)
    print(f"   {desc}")
    print()

    # 测试3：有历史数据（下降）
    print("3. 有历史数据（下降）：")
    desc = describe_trend(current_rate=0.06, previous_rate=0.12)
    print(f"   {desc}")
    print()

    # 测试4：有历史数据（持平）
    print("4. 有历史数据（持平）：")
    desc = describe_trend(current_rate=0.105, previous_rate=0.10)
    print(f"   {desc}")
    print()

    print("测试完成")
