from twinrattle.gens import linear


def test_deterministic_and_consumes_every_linear_value():
    a, b = linear.generate(7), linear.generate(7)
    assert a == b and a != linear.generate(8)
    import re
    lets = re.findall(r"let (v\d+) = L", a)
    for v in lets:  # each linear variable is used (moved) exactly once after its `let`
        assert len(re.findall(rf"\b{v}\b", a)) in (2, 3), v  # 3: consumed in both branches of an if
