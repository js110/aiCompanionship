"""One catalogue for chat, preview and speech synthesis."""

from typing import Literal

Dialect = Literal[
    "mandarin", "cantonese", "sichuan", "dongbei", "minnan", "wu", "henan", "shaanxi", "shandong", "tianjin",
    "beijing", "changsha", "hubei", "kejia", "nanchang", "nanjing", "shanghai", "taiwan", "tangshan",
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
    "beijing": ("北京话", "今儿过得怎么样？咱俩坐下聊会儿。"),
    "changsha": ("长沙话", "你今朝过得何解咯？莫急，慢慢跟我讲。"),
    "hubei": ("湖北话", "你今天过得么样？慢慢说，我听着咧。"),
    "kejia": ("客家话", "你今晡日过得仰般？慢慢讲，𠊎在听。"),
    "nanchang": ("南昌话", "你今仔日过得啷样？慢慢讲，我听着。"),
    "nanjing": ("南京话", "今个过得怎么样啊？不着急，慢慢讲。"),
    "shanghai": ("上海话", "侬今朝过得哪能呀？慢慢讲，阿拉听牢。"),
    "taiwan": ("台湾话", "你今仔日過甲按怎？慢慢講，我佇遮聽。"),
    "tangshan": ("唐山话", "今儿个过得咋样啊？慢慢唠，我听着呢。"),
}


def dialect_prompt(dialect: Dialect) -> str:
    label, example = DIALECTS[dialect]
    return (
        f"请用自然的{label}口语回答，尽量采用当地的常用字、词汇和句式，"
        f"不附普通话翻译或拼音。语感示例「{example}」，不要机械复述。"
    )
