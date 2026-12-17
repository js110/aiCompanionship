"""One catalogue for chat, preview and speech synthesis."""

from typing import Literal

Dialect = Literal[
    "mandarin", "cantonese", "sichuan", "dongbei", "minnan", "wu", "henan", "shaanxi", "shandong", "tianjin"
]
DIALECTS = {
    "mandarin": ("普通话", "今天过得怎么样？慢慢说，我在听。"),
    "cantonese": ("粤语", "你今日過成點呀？慢慢講，我喺度聽緊。"),
    "sichuan": ("四川话", "你今天过得咋样嘛？慢慢摆，我听起的。"),
    "dongbei": ("东北话", "今儿过得咋样啊？跟我唠唠呗。"),
    "minnan": ("闽南话", "你今仔日過甲按怎？慢慢仔講，我咧聽。"),
    "wu": ("吴语", "侬今朝过得哪能？慢慢讲，我听牢。"),
    "henan": ("河南话", "今儿过得咋样？慢慢说，俺听着哩。"),
    "shaanxi": ("陕西话", "今儿过得咋样？慢慢说，额听着哩。"),
    "shandong": ("山东话", "今儿过得咋样？慢慢说，俺听着呢。"),
    "tianjin": ("天津话", "今儿过得嘛样啊？慢慢说，我听着呢。"),
}


def dialect_prompt(dialect: Dialect) -> str:
    label, example = DIALECTS[dialect]
    return (
        f"请用自然的{label}口语回答，尽量采用当地的常用字、词汇和句式，"
        f"不附普通话翻译或拼音。语感示例「{example}」，不要机械复述。"
    )
