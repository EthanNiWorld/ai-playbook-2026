"""百炼上查不到的型号 → 固定答复口径。

这是问答站自己的行为（任何型号只要百炼官方价格来源里没有，都按这个口径回），
不是某个厂商的知识，所以放在应用层、不写进 knowledge/ 下的厂商文档。
判定由 price_verifier.verify_price_for 给出（unlisted + sources_ok），这里只管措辞。
"""

# 有转售 / 替代渠道的型号：key 为小写型号，value 是接在「目前还未上架百炼」
# 后面的那半句。只登记已向用户确认过的事实；没登记的型号只回「未上架 + 联系我的义父」。
RESALE_NOTES = {
    "glm-5.4": "目前是转手 `ZHIPU/GLM-5.4`（百炼转售条目），无折扣",
}


def unlisted_reply(model: str) -> str:
    """单个未上架型号的答复原句。"""
    text = f"{model} 目前还未上架百炼"
    note = RESALE_NOTES.get((model or "").strip().lower())
    if note:
        text += f"，{note}"
    return text + "；如有需要，可以联系我的义父。"
