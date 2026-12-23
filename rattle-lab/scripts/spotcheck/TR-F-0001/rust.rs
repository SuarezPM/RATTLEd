use std::cmp::Ordering;
#[derive(PartialEq, Eq)]
struct Rev(u8);
impl PartialOrd for Rev { fn partial_cmp(&self, o: &Rev) -> Option<Ordering> { self.0.partial_cmp(&o.0) } }
impl Ord for Rev { fn cmp(&self, o: &Rev) -> Ordering { o.0.cmp(&self.0) } }
#[derive(PartialEq, Eq, PartialOrd, Ord)]
struct Same(Rev);
#[derive(PartialEq, Eq, PartialOrd)]
#[derive(Ord)]
struct Split(Rev);
#[derive(PartialEq, Eq, PartialOrd)]
struct Hand(Rev);
impl Ord for Hand { fn cmp(&self, o: &Hand) -> Ordering { self.0.cmp(&o.0) } }
fn main() -> u8 { let mut n = 0u8; if Same(Rev(1)) < Same(Rev(2)) { n += 1; } if Split(Rev(1)) < Split(Rev(2)) { n += 2; } if Hand(Rev(1)) < Hand(Rev(2)) { n += 4; } n }
