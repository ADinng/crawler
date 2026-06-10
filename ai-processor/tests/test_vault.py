import os

from vault import slugify, write_vault_file


def test_slugify_lowercases_and_hyphenates():
    assert slugify("Hello World") == "hello-world"


def test_slugify_removes_special_chars():
    assert slugify("Kubernetes: The Hard Way") == "kubernetes-the-hard-way"


def test_slugify_collapses_multiple_spaces():
    assert slugify("A  B   C") == "a-b-c"


def test_slugify_truncates_to_80_chars():
    long_title = "word " * 30
    assert len(slugify(long_title)) <= 80


def test_write_vault_file_creates_file(tmp_path):
    scores = {"career_score": 5, "life_fit_score": 3, "curiosity_score": 4, "total_score": 12}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Test Article", "https://example.com",
        ["devops", "kubernetes"], scores, "thinking_vault",
        "A great summary.", ["Insight one", "Insight two"],
    )
    assert os.path.isfile(path)
    assert path.endswith(".md")


def test_write_vault_file_has_yaml_frontmatter(tmp_path):
    scores = {"career_score": 5, "life_fit_score": 3, "curiosity_score": 4, "total_score": 12}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Test Article", "https://example.com",
        ["devops"], scores, "thinking_vault",
        "A great summary.", ["Insight one"],
    )
    content = open(path).read()
    assert 'title: "Test Article"' in content
    assert "date: 2026-06-11" in content
    assert "routing: thinking_vault" in content
    assert "career_path: 5" in content
    assert "total: 12" in content


def test_write_vault_file_has_body_sections(tmp_path):
    scores = {"career_score": 4, "life_fit_score": 3, "curiosity_score": 4, "total_score": 11}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Test Article", "https://example.com",
        ["devops"], scores, "projects",
        "Summary text.", ["First insight", "Second insight"],
    )
    content = open(path).read()
    assert "## Summary" in content
    assert "Summary text." in content
    assert "## Key Insights" in content
    assert "- First insight" in content
    assert "- Second insight" in content
    assert "## Source" in content


def test_write_vault_file_filename_uses_date_and_slug(tmp_path):
    scores = {"career_score": 4, "life_fit_score": 4, "curiosity_score": 4, "total_score": 12}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "My Great Post", "https://example.com",
        [], scores, "thinking_vault", "Summary.", ["Insight"],
    )
    assert os.path.basename(path) == "2026-06-11-my-great-post.md"


def test_slugify_no_trailing_hyphen_after_truncation():
    # 4-char words with spaces — boundary falls on hyphen after truncation without the fix
    title = "word " * 16  # 80 chars exactly when hyphenated
    result = slugify(title)
    assert not result.endswith("-")


def test_write_vault_file_escapes_double_quotes_in_title(tmp_path):
    scores = {"career_score": 4, "life_fit_score": 3, "curiosity_score": 4, "total_score": 11}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", 'He Said "Hello"', "https://example.com",
        [], scores, "thinking_vault", "Summary.", ["Insight"],
    )
    content = open(path).read()
    assert 'title: "He Said \\"Hello\\""' in content


def test_write_vault_file_quotes_tags_with_colons(tmp_path):
    scores = {"career_score": 4, "life_fit_score": 3, "curiosity_score": 4, "total_score": 11}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Article", "https://example.com",
        ["devops", "CI/CD: pipelines"], scores, "thinking_vault",
        "Summary.", ["Insight"],
    )
    content = open(path).read()
    assert '"CI/CD: pipelines"' in content
