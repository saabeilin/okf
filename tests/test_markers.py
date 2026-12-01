from __future__ import annotations

from okf_common import okf_markers, top_level_keys


def test_no_frontmatter_gives_none():
    assert top_level_keys("# Title\n") is None
    assert top_level_keys(None) is None


def test_nested_keys_are_not_top_level():
    text = "---\nname: x\ndescription: d\nmetadata:\n  type: feedback\n---\nbody\n"
    assert top_level_keys(text) == {"name", "description", "metadata"}


def test_unparseable_yaml_still_yields_keys():
    text = "---\ntype: [unclosed\ntitle: T\n---\n"
    assert top_level_keys(text) == {"type", "title"}


def test_reserved_names_are_markers():
    assert okf_markers("index.md", None, None) == ["reserved file name index.md"]
    assert okf_markers("log.md", {"a"}, {"a"}) == ["reserved file name log.md"]


def test_added_okf_version_is_marker():
    assert okf_markers("a.md", {"name"}, {"name", "okf_version"}) == ["okf_version key"]


def test_existing_okf_version_is_not_marker():
    assert okf_markers("a.md", {"okf_version"}, {"okf_version"}) == []


def test_new_type_with_title_or_description_is_marker():
    assert okf_markers("a.md", None, {"type", "title"}) == ["new type + title/description keys"]
    assert okf_markers("a.md", {"name"}, {"name", "type", "description"}) == [
        "new type + title/description keys"]


def test_type_alone_is_not_marker():
    assert okf_markers("a.md", None, {"type"}) == []


def test_preexisting_description_does_not_count_as_added():
    assert okf_markers("SKILL.md", {"name", "description"},
                       {"name", "description", "type"}) == []


def test_preexisting_type_never_triggers():
    assert okf_markers("a.md", {"type"}, {"type", "title", "description"}) == []


def test_memory_file_with_nested_type_is_not_marker():
    text = "---\nname: x\ndescription: d\nmetadata:\n  type: user\n---\n"
    assert okf_markers("x.md", None, top_level_keys(text)) == []
