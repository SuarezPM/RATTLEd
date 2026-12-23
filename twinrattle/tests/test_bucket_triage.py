from twinrattle import bucket, triage

A = "unsafe fn planted() {}\nfn main() -> u8 { let a = 5u8; g(\"x\", size_of_val(&planted)) }\n"


def test_names_numbers_and_spaces_dont_make_a_new_bucket():
    b = A.replace("planted", "other").replace("5u8", "77u8").replace("let a", "let  zz").replace('"x"', '"yy"') + "// a comment\n"
    s = bucket.signature("TR-D6", ("status",), A)
    assert s == bucket.signature("TR-D6", ("status",), b)
    assert len({s, bucket.signature("TR-D1", ("status",), A), bucket.signature("TR-D6", ("signal",), A), bucket.signature("TR-D6", ("status",), A.replace("size_of_val", "align_of_val")),
                bucket.signature("TR-D6", ("status",), A.replace("5u8", "5u16"))}) == 5


def test_the_shortest_program_stands_for_a_bucket():
    c = lambda i, src: {"case_id": i, "class": "TR-D6", "fields": ["status"], "src": src}
    (b,) = bucket.buckets([c("1", A.replace("planted", "longer_name")), c("2", A)]).values()
    assert b["members"] == ["1", "2"] and b["representative"]["case_id"] == "2"


def test_who():
    s = lambda n, out="": {"status": n, "stdout_excerpt": out}
    no, ill, abort = {"refused": "x"}, {"signal": 4, "stdout_excerpt": ""}, {"signal": 6, "stdout_excerpt": ""}
    t = triage.attribute
    assert (t(s(1), s(2), None), t(s(1), s(1), None)) == ("compiler", "manual")
    assert (t(s(1), s(1), s(2)), t(s(1), s(2), s(2)), t(s(1), s(2), s(3)), t(s(1), s(1), no)) == ("reference", "compiler", "both", "reference")
    assert t(ill, abort, {**ill, "stdout_excerpt": "lost"}) == "reference" and t(ill, s(101), s(0)) == "reference"
    assert t(no, s(5), s(8)) == "reference" and t(s(1), no, None) == "manual" and t(s(1, "a"), s(1, "b"), None) == "compiler"


def test_the_document_is_found_by_its_code_words():
    assert triage.known("fn f() -> bool { std::mem::needs_drop::<u8>() && std::any::type_name::<u8>().is_empty() }")[0][1:3] == ("REF", 68)
