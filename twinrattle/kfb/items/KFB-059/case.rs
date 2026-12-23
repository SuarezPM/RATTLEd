trait Via { type T; }
impl<X> Via for X { type T = X; }
trait Get { type V; fn get(self) -> Self::V; }
impl<'a> Get for &'a String { type V = <&'a str as Via>::T; fn get(self) -> &'a str { self.as_str() } }
fn main() -> u8 { let r; { let s = String::from("abc"); r = (&s).get(); } r.len() as u8 }
