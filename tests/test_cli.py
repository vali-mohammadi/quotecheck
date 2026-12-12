import json

from quotecheck import cli


def test_demo_runs_from_the_stored_reply(capsys):
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "stored reply" in out
    assert "3 of 6 supported with a quote. 3 sent to a person for review." in out
    assert out.count("NOT SUPPORTED") == 3
    assert 'source[84:155]  "I started at the loading bay at 9:15' in out


def test_demo_with_haiku_and_without_a_model(capsys):
    assert cli.main(["demo", "--method", "haiku"]) == 0
    assert "stored reply" in capsys.readouterr().out
    assert cli.main(["demo", "--method", "lexical"]) == 0
    assert "word overlap, no model" in capsys.readouterr().out


def test_check_prints_quotes_with_offsets(tmp_path, capsys):
    source = tmp_path / "source.txt"
    claims = tmp_path / "claims.txt"
    source.write_text("The bay has four fire extinguishers. One exit sign was not lit.\n")
    claims.write_text("One exit sign was not lit.\n\nThe roof leaks badly.\n")
    code = cli.main(
        ["check", "--source", str(source), "--claims", str(claims), "--method", "lexical", "--json"]
    )
    assert code == 1  # one claim needs review
    first, second = json.loads(capsys.readouterr().out)
    assert first["verdict"] == "supported"
    text = "The bay has four fire extinguishers. One exit sign was not lit."
    assert first["quotes"] == [{"text": text, "start": 0, "end": 63}]  # passages are two sentences
    assert second["verdict"] == "not supported" and second["quotes"] == []
