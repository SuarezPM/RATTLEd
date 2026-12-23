from twinrattle import sources


def test_filters():
    assert sources.reasons("fn main() -> u8 { 0 }") == []
    assert "no-main" in sources.reasons("pub fn f() {}")
    assert "io-beyond-stdout" in sources.reasons("fn main() -> u8 { let f = File::open(\"x\"); 0 }")
    assert "ffi" in sources.reasons('extern "C" { fn puts(); }\nfn main() -> u8 { 0 }')


def test_counts_reported():
    r = sources.scan()
    assert r["reference/tests/programs"]["files"] >= 100 and r["reference/tests/programs"]["kept"] > 50
    assert all(v["files"] == v["kept"] + sum(1 for _ in []) or v["files"] >= v["kept"] for v in r.values())
