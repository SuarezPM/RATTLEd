fn first<I: Iterator<Item: Copy>>(mut i: I) -> Option<I::Item> { i.next() }
fn main() -> u8 { match first([5u8, 6].into_iter()) { Some(x) => x, None => 0 } }
