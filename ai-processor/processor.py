import anthropic


_TOOL_NAME = "assess_article"
_TOOL_SCHEMA = {
    "name": _TOOL_NAME,
    "description": "Return structured assessment of an article",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "key_insights": {"type": "array", "items": {"type": "string"}},
            "tags": {"type": "array", "items": {"type": "string"}},
            "career_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "life_fit_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "curiosity_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "output_type": {"type": "string", "enum": ["thinking_vault", "projects"]},
            "reasoning": {"type": "string"},
        },
        "required": [
            "summary", "key_insights", "tags",
            "career_score", "life_fit_score", "curiosity_score",
            "output_type", "reasoning",
        ],
    },
}


def build_prompt(config, title, url, full_content):
    career = config["dimensions"]["career_path"]["description"]
    life_fit = config["dimensions"]["life_fit"]["description"]
    curiosity = config["dimensions"]["curiosity"]["description"]
    content_excerpt = (full_content or "")[:4000]
    return (
        f"You are a personal knowledge curator for a {career} engineer\n"
        f"interested in {life_fit} and ideas that {curiosity}.\n\n"
        f"Analyse this article and return a structured assessment:\n\n"
        f"Title: {title}\n"
        f"Source: {url}\n"
        f"Content:\n{content_excerpt}\n\n"
        f"Score each dimension 1-5 where 5 = highly relevant:\n"
        f"- career_path: {career}\n"
        f"- life_fit: {life_fit}\n"
        f"- curiosity: {curiosity}\n\n"
        f'Also determine output_type:\n'
        f'- "thinking_vault": conceptual insight, mental model, reference knowledge\n'
        f'- "projects": actionable, something to build or implement'
    )


def call_claude(config, title, url, full_content):
    client = anthropic.Anthropic(api_key=config["anthropic_api_key"])
    prompt = build_prompt(config, title, url, full_content)
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        tools=[_TOOL_SCHEMA],
        tool_choice={"type": "tool", "name": _TOOL_NAME},
        messages=[{"role": "user", "content": prompt}],
    )
    for block in response.content:
        if block.type == "tool_use":
            return block.input
    raise ValueError("No tool_use block in Claude response")


def route(config, output_type, total_score):
    high_min = config["thresholds"]["high_min"]
    medium_min = config["thresholds"]["medium_min"]
    if total_score >= high_min:
        return output_type
    if total_score >= medium_min:
        return "medium"
    return "ignore"
