struct P<I: Iterator>(I, Option<I::Item>);
fn next<I: Iterator>(p: &mut P<I>) -> Option<I::Item> { match p.1.take() { Some(x) => Some(x), None => p.0.next() } }
fn main() -> u8 { let mut p = P([3u8].into_iter(), None); next(&mut p).unwrap_or(0) }
