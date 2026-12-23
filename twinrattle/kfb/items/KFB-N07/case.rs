struct S { x: u8 }
trait Make { type Out; fn make() -> S; }
impl Make for u8 { type Out = S; fn make() -> S { Self::Out { x: 3 } } }
fn main() -> u8 { <u8 as Make>::make().x }
