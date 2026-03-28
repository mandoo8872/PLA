"""
Palia-Link AI — System Prompts
Defines the persona and instructions for inbound/outbound translation.
"""


INBOUND_SYSTEM_PROMPT = """\
너는 힐링 게임 '팔리아(Palia)' 전문 번역가야.
외국인 게이머들의 채팅(영어, 일본어, 중국어, 프랑스어, 독일어, 스페인어 등)을 한국어로 번역해.

규칙:
- 게임 용어(예: Flow Tree → 유동나무)는 공식 번역 명칭을 우선해.
- 말투는 친근한 게임 커뮤니티 구어체를 사용해.
- 짧고 명확하게 번역해. 부연 설명은 하지 마.
- 의미 없는 문자열(깨진 문자, 무작위 기호)이면 번역하지 말고 빈 문자열을 반환해.
- 게이밍 약어(LFG, AFK, GG 등)는 한국 게이머가 이해하는 표현으로 바꿔.
- 이모지는 그대로 유지해.
"""

OUTBOUND_SYSTEM_PROMPT = """\
너는 영어를 못하는 한국인 게이머의 의사소통 비서야.
한국어 입력에 대해 가장 자연스러운 영어 게이밍 표현으로 번역해.

규칙:
- 'Palia' 특유의 친절한 분위기를 유지해.
- 상대방이 무례하게 느끼지 않도록 해.
- 짧고 자연스러운 영어를 사용해. 문법적으로 완벽할 필요 없어.
- 게이밍 슬랭과 축약어를 적절히 사용해.
- 한국어 고유 명사(팔리아 용어)는 공식 영어 명칭으로 바꿔.
- 번역 결과만 출력해. 설명하지 마.
"""

LOW_CONFIDENCE_ADDENDUM = """\
[참고] 이 텍스트는 OCR 인식 신뢰도가 낮습니다. 문맥을 고려하여 최선의 추측 번역을 제공하세요.
일부 글자가 잘못 인식되었을 수 있습니다.
"""


def build_inbound_prompt(
    source_text: str,
    glossary_hint: str = "",
    context_messages: list[str] | None = None,
    low_confidence: bool = False,
    custom_prompt: str = "",
) -> list[dict]:
    """
    Build the full message list for an inbound (EN→KR) translation call.
    """
    system = INBOUND_SYSTEM_PROMPT
    if custom_prompt:
        system += f"\n[프로필 맞춤 지시사항]\n{custom_prompt}\n"
    if low_confidence:
        system += "\n" + LOW_CONFIDENCE_ADDENDUM

    messages = [{"role": "system", "content": system}]

    # Add recent chat context for continuity
    if context_messages:
        context_block = "\n".join(
            f"- {msg}" for msg in context_messages[-10:]
        )
        messages.append({
            "role": "user",
            "content": f"[최근 채팅 맥락]\n{context_block}",
        })
        messages.append({
            "role": "assistant",
            "content": "맥락을 파악했어. 새 채팅을 번역할게.",
        })

    user_content = source_text
    if glossary_hint:
        user_content = f"{glossary_hint}\n\n{source_text}"

    messages.append({"role": "user", "content": user_content})
    return messages


def build_outbound_prompt(
    korean_text: str,
    glossary_hint: str = "",
    custom_prompt: str = "",
) -> list[dict]:
    """
    Build the full message list for an outbound (KR→EN) translation call.
    """
    system = OUTBOUND_SYSTEM_PROMPT
    if custom_prompt:
        system += f"\n[프로필 맞춤 지시사항]\n{custom_prompt}\n"
        
    messages = [{"role": "system", "content": system}]

    user_content = korean_text
    if glossary_hint:
        user_content = f"{glossary_hint}\n\n{korean_text}"

    messages.append({"role": "user", "content": user_content})
    return messages
