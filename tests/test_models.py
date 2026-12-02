import json
from pathlib import Path

from kvai.models import EditPlan, Removal, StyleDNA, Word


def test_models_roundtrip():
    plan = EditPlan(style="s", bo=[Removal(cau=2, ly_do="lap")])
    assert EditPlan.model_validate_json(plan.model_dump_json()) == plan


def test_fixtures_validate():
    fixture_dir = Path(__file__).parent / "fixtures"
    dna = StyleDNA.model_validate_json((fixture_dir / "dna_min.json").read_text(encoding="utf-8"))
    words = [Word.model_validate(item) for item in json.loads((fixture_dir / "vali.json").read_text(encoding="utf-8"))]
    assert dna.style == "s"
    assert [word.id for word in words] == list(range(len(words)))
    assert all(a.start < a.end and (i == 0 or words[i - 1].start < a.start) for i, a in enumerate(words))


def test_old_style_dna_json_still_loads():
    dna = StyleDNA.model_validate_json(Path("tests/fixtures/dna_min.json").read_text(encoding="utf-8"))
    assert dna.broll_shot_len is None and dna.text_style is None
