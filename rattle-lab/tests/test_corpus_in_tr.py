import json

from rattle_lab import cli, corpus


def test_set_in_tr_writes_only_that_field(tmp_path, monkeypatch):
    rows = [{"id": "ce:a@0", "build_status": "proved"}, {"id": "ce:b@1", "build_status": "refused", "in_tr": True}, {"id": "ce:c@2"}]
    saved = {}
    monkeypatch.setattr(corpus, "load", lambda v: rows)
    monkeypatch.setattr(corpus, "save", lambda v, r: saved.update(rows=r))
    f = tmp_path / "in.jsonl"
    f.write_text("".join(json.dumps(x) + "\n" for x in ({"id": "ce:a@0", "in_tr": True}, {"id": "ce:b@1", "in_tr": False})))
    assert cli.main(["corpus", "set-in-tr", "--file", str(f)]) == 0
    assert saved["rows"] == [{"id": "ce:a@0", "build_status": "proved", "in_tr": True},
                             {"id": "ce:b@1", "build_status": "refused", "in_tr": False}, {"id": "ce:c@2"}]
