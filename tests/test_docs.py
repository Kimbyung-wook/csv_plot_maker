"""Documentation checks (docs/WORKFLOW.md section 5): links/anchors,
repo paths quoted in docs, the README file list, CHANGELOG format, and the
version number kept in several places.

These fail when code and docs drift apart, so a plain `uv run pytest -q`
is the whole pre-commit gate.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from csv_plot_maker._version import __version__, VERSION_HISTORY

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "csv_plot_maker"

# Docs checked here. CLAUDE.md is git-ignored, and docs/WORKFLOW.md is a
# general guide whose examples ("예:") come from another project, so its
# paths/links are not this repository's.
DOCS = ["README.md", "DESIGN.md", "howtouse.md", "CHANGELOG.md"]
VERSIONED_DOCS = ["README.md", "DESIGN.md", "howtouse.md"]

CHANGELOG_AREAS = {"GUI", "그래프", "데이터", "모델", "빌드", "테스트", "문서", "저장소"}
SEP = " — "


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _strip_code_blocks(text: str) -> str:
    return re.sub(r"^```.*?^```", "", text, flags=re.MULTILINE | re.DOTALL)


def _slug(heading: str) -> str:
    """GitHub-style heading anchor."""
    text = re.sub(r"[`*_]", "", heading.strip()).lower()  # inline markup
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _anchors(name: str) -> set[str]:
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    for line in _strip_code_blocks(_read(name)).splitlines():
        match = re.match(r"#{1,6}\s+(.*)", line)
        if not match:
            continue
        slug = _slug(match.group(1))
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchors.add(slug if count == 0 else f"{slug}-{count}")
    return anchors


def _anchor_exists(doc: str, anchor: str) -> bool:
    return anchor in _anchors(doc)


# --- links / anchors -------------------------------------------------------

def _links(name: str) -> list[tuple[int, str]]:
    found = []
    text = _strip_code_blocks(_read(name))
    for number, line in enumerate(text.splitlines(), 1):
        for target in re.findall(r"\]\(([^)\s]+)\)", line):
            if not re.match(r"[a-z]+://|mailto:", target):
                found.append((number, target))
    return found


@pytest.mark.parametrize("doc", DOCS)
def test_links_and_anchors_resolve(doc):
    broken = []
    for line, target in _links(doc):
        path_part, _, anchor = target.partition("#")
        target_doc = (ROOT / doc).parent / path_part if path_part else ROOT / doc
        if not target_doc.exists():
            broken.append(f"{doc}:{line} {target} (파일 없음)")
            continue
        if anchor and target_doc.suffix == ".md":
            if not _anchor_exists(str(target_doc.relative_to(ROOT)), anchor):
                broken.append(f"{doc}:{line} {target} (앵커 없음)")
    assert not broken, "깨진 링크:\n" + "\n".join(broken)


# --- repo paths quoted in docs ---------------------------------------------

_PATH_EXTENSIONS = (".py", ".md", ".toml", ".spec", ".txt", ".lock", ".png")


def _quoted_paths(name: str) -> list[str]:
    paths = []
    for quoted in re.findall(r"`([^`\n]+)`", _strip_code_blocks(_read(name))):
        if " " in quoted.replace("CSV Plot Maker", "") or "\\" in quoted or "<" in quoted:
            continue  # commands, Windows output paths, placeholders
        if quoted in _PATH_EXTENSIONS:
            continue  # an extension mentioned on its own, e.g. `.spec`
        if quoted.endswith(_PATH_EXTENSIONS) or quoted.startswith((".python-version", "src/", "tests/", "docs/", "scripts/")):
            paths.append(quoted)
    return paths


@pytest.mark.parametrize("doc", DOCS)
def test_quoted_repo_paths_exist(doc):
    missing = []
    for path in _quoted_paths(doc):
        if "/" in path or (ROOT / path).exists():
            if not (ROOT / path).exists():
                missing.append(path)
        elif not any(ROOT.glob(f"src/**/{path}")) and not any(ROOT.glob(f"tests/**/{path}")):
            missing.append(path)
    assert not missing, f"{doc}에 적힌 경로가 저장소에 없음: {missing}"


# --- README project structure lists every module ---------------------------

def test_readme_structure_lists_every_module():
    text = _read("README.md")
    block = text.split("## 프로젝트 구조", 1)[1].split("```", 2)[1]
    names = {re.split(r"\s+#", line.strip(), maxsplit=1)[0].strip() for line in block.splitlines()}
    missing = []
    for package in sorted(p for p in PACKAGE.iterdir() if (p / "__init__.py").exists()):
        if f"{package.name}/" not in names:
            missing.append(f"{package.name}/")
            continue
        modules = sorted(m.name for m in package.glob("*.py") if m.name != "__init__.py")
        listed = [m for m in modules if m in names]
        # A package is either listed as a folder only, or file by file -- then all of them.
        if listed:
            missing += [f"{package.name}/{m}" for m in modules if m not in names]
    for module in sorted(PACKAGE.glob("*.py")):
        if module.name != "__init__.py" and module.name not in names:
            missing.append(module.name)
    assert not missing, f"README 프로젝트 구조에 빠진 항목: {missing}"


# --- CHANGELOG ----------------------------------------------------------------

def _changelog_sections() -> dict[str, str]:
    sections: dict[str, str] = {}
    current = None
    for line in _read("CHANGELOG.md").splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = ""
        elif current is not None:
            sections[current] += line + "\n"
    return sections


def _unreleased_entries() -> list[str]:
    body = _changelog_sections()["미출시"]
    return [line for line in body.splitlines() if line.startswith("- ")]


def test_changelog_unreleased_entries_follow_the_format():
    problems = []
    for entry in _unreleased_entries():
        parts = entry[2:].split(SEP)
        match = re.match(r"\[([^\]]+)\] \S", parts[0]) if parts else None
        if len(parts) != 3 or not match:
            problems.append(f"양식 오류: {entry}")
            continue
        if match.group(1) not in CHANGELOG_AREAS:
            problems.append(f"모르는 영역 [{match.group(1)}]: {entry}")
        if not parts[1].startswith("문서 영향: "):
            problems.append(f"'문서 영향:' 칸 없음: {entry}")
        else:
            targets = parts[1][len("문서 영향: "):]
            if targets != "없음":
                for target in targets.split(", "):
                    path, _, anchor = target.partition("#")
                    if not (ROOT / path).exists():
                        problems.append(f"문서 영향 경로 없음 ({target}): {entry}")
                    elif anchor and not _anchor_exists(path, anchor):
                        problems.append(f"문서 영향 앵커 없음 ({target}): {entry}")
        if parts[2] not in ("반영: ☐", "반영: ☑"):
            problems.append(f"'반영: ☐/☑' 칸 오류: {entry}")
    assert not problems, "\n".join(problems)


def test_changelog_has_no_unreflected_entries():
    pending = [entry for entry in _unreleased_entries() if entry.endswith("☐")]
    assert not pending, "문서에 아직 반영하지 않은(☐) 변경:\n" + "\n".join(pending)


def test_changelog_versions_match_version_history():
    sections = _changelog_sections()
    versions = [title for title in sections if title.startswith("v")]
    assert versions, "CHANGELOG.md에 버전 절이 없음"
    assert len(versions) == len(VERSION_HISTORY)
    for title, (version, date, bullets) in zip(versions, VERSION_HISTORY):
        assert title.startswith(f"v{version} ") and date in title, (title, version, date)
        listed = [line[2:] for line in sections[title].splitlines() if line.startswith("- ")]
        assert listed == bullets, f"CHANGELOG {title} 내용이 VERSION_HISTORY와 다름"


# --- version kept in several places ------------------------------------------

def test_version_is_the_same_everywhere():
    newest_version, newest_date, _ = VERSION_HISTORY[0]
    assert newest_version == __version__

    pyproject = tomllib.loads(_read("pyproject.toml"))
    assert pyproject["project"]["version"] == __version__

    lock = tomllib.loads(_read("uv.lock"))
    own = [p for p in lock["package"] if p["name"] == pyproject["project"]["name"]]
    assert own and own[0]["version"] == __version__, "uv lock 필요"

    line = f"**현재 버전: v{__version__}** ({newest_date})"
    for doc in VERSIONED_DOCS:
        assert line in _read(doc), f"{doc} 상단 버전 줄이 {line}이 아님"
