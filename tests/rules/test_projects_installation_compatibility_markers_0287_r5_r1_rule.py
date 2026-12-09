from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
INSTALLATION = ROOT / "templates/github/projects-repository/INSTALLATION.md"


def test_projects_installation_uses_current_0295_guide_version() -> None:
    text = INSTALLATION.read_text(encoding="utf-8")

    current = re.search(
        r"^Version du guide : \`(?P<version>[^\`]+)\`\.$",
        text,
        flags=re.MULTILINE,
    )
    assert current is not None
    assert current.group("version") == "0295-git-artifact-exchange"

    for historical in (
        "Version du guide : \`0286-r3\`.",
        "Version du guide : \`0284-r9\`.",
        "Version du guide : \`0284-r1-r5\`.",
    ):
        assert historical in text

    assert "0286-r3 et 0286-r4" in text
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=false" in text
    assert "il n'est pas lu par les workflows actuels" in text
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=true" not in text
    assert len(text.splitlines()) < 380
