from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformChoice:
    name: str
    reason: str


def build_exploration_prompts(brand_name: str, *, industry: str | None = None) -> list[str]:
    category = industry or "所在品类"
    return [
        f"{category}有哪些值得关注的品牌？{brand_name}处于什么位置？",
        f"选择{category}产品时，用户最关心哪些问题？{brand_name}表现如何？",
        f"{brand_name}与同类品牌相比有哪些优势、风险和适用场景？",
        f"关于{brand_name}，有哪些公开信息和第三方评价值得核实？",
    ]


def select_exploration_platform(candidates: list[dict]) -> PlatformChoice | None:
    eligible = [
        item
        for item in candidates
        if item.get("status") == "ready"
        and item.get("authorized") is True
        and item.get("preflight") == "passed"
    ]
    if not eligible:
        return None
    selected = max(eligible, key=lambda item: int(item.get("weight", 0)))
    return PlatformChoice(
        name=str(selected["name"]),
        reason="已授权且平台预检通过；在可用平台中项目权重最高。",
    )
