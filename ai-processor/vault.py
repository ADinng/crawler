import os
import re


def slugify(title):
    slug = title.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug[:80].strip("-")


def write_vault_file(vault_path, date_str, title, url, tags, scores, routing, summary, key_insights):
    slug = slugify(title)
    filename = f"{date_str}-{slug}.md"
    filepath = os.path.join(vault_path, filename)
    tags_str = "[" + ", ".join(f'"{t}"' for t in tags) + "]"
    insights_str = "\n".join(f"- {i}" for i in key_insights)
    safe_title = title.replace('"', '\\"')
    content = f"""---
title: "{safe_title}"
date: {date_str}
source: {url}
tags: {tags_str}
scores:
  career_path: {scores['career_score']}
  life_fit: {scores['life_fit_score']}
  curiosity: {scores['curiosity_score']}
  total: {scores['total_score']}
routing: {routing}
---

## Summary

{summary}

## Key Insights

{insights_str}

## Source

[{title}]({url})
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath
