from codestory.languages import detect_language
from codestory.verify import validate, verify


def test_validate_clamps_ranges_and_normalizes_tags():
    raw = {
        "summary": "  Demo  ",
        "steps": [
            {"text": "Step A", "tag": "CHECK", "lines": [[0, 3], [2, 5], [8, 100], [99, 100]]},
            {"text": "Step B", "tag": "nonsense", "lines": [[6, 6]]},
            {"text": "", "tag": "math", "lines": [[1, 2]]},
        ],
        "example_run": ["a", "", "b"],
    }
    out = validate(raw, n_lines=10)
    assert out["summary"] == "Demo"
    assert len(out["steps"]) == 2
    assert out["steps"][0]["tag"] == "check"
    assert out["steps"][0]["lines"] == [[1, 5], [8, 10]]
    assert out["steps"][1]["tag"] == "glue"
    assert out["example_run"] == ["a", "b"]


def test_verify_catches_hidden_side_effect_and_ignores_comments():
    go = detect_language("checkout.go")
    lines = [
        "package billing",
        "// Note: this comment mentions db.Exec but is not code",
        "func Calc(a int) int {",
        "    return a * 2",
        "}",
        "func Save(db *DB) {",
        "    db.Exec(\"UPDATE orders SET paid = 1\")",
        "}",
    ]
    story = validate(
        {
            "summary": "Billing",
            "steps": [
                {"text": "Doubles input", "tag": "math", "lines": [[2, 5]]},
                {"text": "Marks paid", "tag": "rule", "lines": [[6, 8]]},
            ],
        },
        len(lines),
    )
    verified = verify(story, lines, go)
    # Step 1 mentions db.Exec only in a comment -> NO false positive
    assert verified["steps"][0]["flags"] == []
    # Step 2 calls db.Exec but was tagged "rule" -> flagged!
    assert len(verified["steps"][1]["flags"]) == 1
    assert verified["uncovered"] == []
    assert verified["stats"]["coverage_pct"] == 100
