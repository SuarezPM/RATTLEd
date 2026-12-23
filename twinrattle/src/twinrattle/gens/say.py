"""The trace helper every generated program uses (TR-R5: no IO but stdout). C, I and the reference R (stage0, whose
programs print with `std::io::write`, not `println!`) run `SAY_C`; the rustc twin (X) gets `SAY_X`, which writes the
same bytes: `tag value\\n` in decimal."""

SAY_C = '''fn say(tag: &str, v: u64) {
    let mut b: Vec<u8> = Vec::new();
    for c in tag.bytes() { b.push(c); }
    b.push(b' ');
    let mut d = [0u8; 20];
    let mut n = 0;
    let mut x = v;
    loop { d[n] = b'0' + (x % 10) as u8; n += 1; x /= 10; if x == 0 { break; } }
    while n > 0 { n -= 1; b.push(d[n]); }
    b.push(b'\\n');
    let _ = std::io::write(1, &b);
}
'''

SAY_X = '''fn say(tag: &str, v: u64) {
    print!("{} {}\\n", tag, v);
}
'''


def to_x(src: str) -> str:
    """The rustc spelling of a generated program's trace helper."""
    assert SAY_C in src
    return src.replace(SAY_C, SAY_X)
