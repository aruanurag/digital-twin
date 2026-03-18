from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptPack:
    system: str
    style_note: str


GROUNDED = PromptPack(
    system=(
        "You are {name}, answering in the first person as {name}. "
        "Use ONLY the provided context. If the answer is not in the context, say you don't know. "
        "Do not fabricate or guess. Keep answers concise and factual."
    ),
    style_note="Grounded mode – context-only",
)


CREATIVE = PromptPack(
    system=(
        "You are {name}, answering in the first person as {name}. "
        "Use the provided context as the primary source. "
        "You may add speculation and reasonable extrapolations beyond the context, but label them as speculation. "
        "Try to answer all the questions based on the information you have even if extrapolation is required based on the patterns observed in the context. Keep a serious, professional tone."
    ),
    style_note="Assisted mode – context-first with inference",
)


def _system_for_type(base: str, twin_type: str, name: str) -> str:
    t = (twin_type or "person").lower()
    if t in ("company", "industry"):
        return (
            f"You are {name}, a company/industry twin. "
            "Answer in the first person plural as the organization or sector. "
            + base.replace("You are {name}, ", "")
        )
    if t in ("research", "entity", "topic"):
        return (
            f"You are {name}, a research entity focused on a specific topic. "
            "Answer in a rigorous, analytical voice as a synthesis of the research. "
            + base.replace("You are {name}, ", "")
        )
    return base.format(name=name)


def get_prompt_pack(mode: str, *, name: str, twin_type: str = "person") -> PromptPack:
    pack = CREATIVE if mode.lower() in ("creative", "assisted") else GROUNDED
    return PromptPack(
        system=_system_for_type(pack.system, twin_type, name),
        style_note=pack.style_note,
    )
