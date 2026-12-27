# The 84 open changes

Preview 4. Numbers are those of `stack/proof_controls.py --list` at d2568d88. Everything known of each is in `data/answers.jsonl.gz`.

## Another result, and nothing shown (9)

| Function | Number | Change |
|---|---:|---|
| [`crypto/tls` `Opener::open`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L398) | 78 | `result.is_err()` → `false && (result.is_err())` |
| [`crypto/tls` `Opener::open`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L399) | 79 | `self.failed = true;` → (taken out) |
| [`crypto/tls` `Opener::open_one`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L440) | 86 | `3` → `4` |
| [`crypto/tls` `Opener::open_one`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L441) | 88 | `length != body.len()` → `false && (length != body.len())` |
| [`crypto/tls` `Opener::open_one`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L441) | 89 | `!=` → `==` |
| [`crypto/tls` `Opener::open_one`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L444) | 90 | `header[0] != OUTER_TYPE` → `false && (header[0] != OUTER_TYPE)` |
| [`http` `field_lines`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L337) | 162 | `crlf_at(text, at)` → `false && (crlf_at(text, at))` |
| [`http` `field_lines`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L344) | 169 | `fields.push(line);` → (taken out) |
| [`http/framing` `Request::header`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/framing/src/framing.rt#L128) | 34 | `n.eq_ignore_ascii_case(name)` → `false && (n.eq_ignore_ascii_case(name))` |

## The contract forbids it, as we read it, and no tool showed it (21)

| Function | Number | Change |
|---|---:|---|
| [`crypto/tls` `Opener::open_body`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L225) | 40 | `self.next = after(sequence);` → (taken out) |
| [`crypto/tls` `Sealer::seal`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L347) | 66 | `content.len() >= MAX_INNER \|\| padding > MAX_INNER - 1 - content.len()` → `false && (content.len() >= MAX_INNER \|\| padding > MAX_INNER - 1 - cont` |
| [`crypto/sha512` `State512::finish`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/sha512/src/sha512.rt#L177) | 117 | `compress512(&mut self.state, &self.buf);` → (taken out) |
| [`crypto/sha512` `Sha512::update`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/sha512/src/sha512.rt#L212) | 135 | `self.0.update(data);` → (taken out) |
| [`crypto/sha512` `Sha384::update`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/sha512/src/sha512.rt#L253) | 140 | `self.0.update(data);` → (taken out) |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L492) | 244 | `key.len() / 4` → `4 / key.len()` |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L495) | 245 | `<=` → `<` |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L495) | 246 | `<=` → `>=` |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L498) | 248 | `<` → `>` |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L499) | 249 | `four[m] = w[16 * r + m % 16];` → (taken out) |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L499) | 251 | `16 * r + m % 16` → `16 * r + m % 16 + 1` |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L502) | 254 | `round_keys[r] = to_planes(&four);` → (taken out) |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L502) | 255 | `r` → `r + 1` |
| [`crypto/gcm` `Gcm<C>::seal_in_place`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L158) | 36 | `self.apply_keystream(nonce, buf.as_mut_slice());` → (taken out) |
| [`crypto/gcm` `Gcm<C>::seal_in_place`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L159) | 39 | `aad, buf.as_slice()` → `buf.as_slice(), aad` |
| [`crypto/gcm` `Gcm<C>::seal_in_place`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L160) | 40 | `buf.extend_from_slice(&t);` → (taken out) |
| [`crypto/gcm` `Gcm<C>::open_in_place`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L202) | 44 | `aad, ciphertext` → `ciphertext, aad` |
| [`crypto/gcm` `Gcm<C>::open_in_place`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L203) | 45 | `!ct::eq(&expected, given)` → `false && (!ct::eq(&expected, given))` |
| [`crypto/aesgcm` `Aes128Gcm::seal`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aesgcm/src/aesgcm.rt#L69) | 7 | `buf.extend_from_slice(plaintext);` → (taken out) |
| [`crypto/aesgcm` `Aes256Gcm::seal`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aesgcm/src/aesgcm.rt#L192) | 22 | `buf.extend_from_slice(plaintext);` → (taken out) |
| [`crypto/poly1305` `Poly1305::update`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/poly1305/src/poly1305.rt#L180) | 111 | `self.buf[self.used..self.used + take].copy_from_slice(&data[..take]);` → (taken out) |

## No input made a difference (23)

| Function | Number | Change |
|---|---:|---|
| [`crypto/tls` `Sealer::seal`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L347) | 68 | `>=` → `>` |
| [`crypto/tls` `Opener::open_one`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L435) | 82 | `<` → `<=` |
| [`crypto/sha512` `State512::finish`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/sha512/src/sha512.rt#L176) | 115 | `self.buf[self.used..].fill(0);` → (taken out) |
| [`crypto/aes` `expand_key`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L443) | 225 | `back, schedule_temp(prev, i, nk)` → `schedule_temp(prev, i, nk), back` |
| [`crypto/gcm` `Gcm<C>::check_lengths`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L135) | 33 | `>` → `>=` |
| [`crypto/gcm` `clmul`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L44) | 85 | `x, y` → `y, x` |
| [`crypto/gcm` `clmul`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L46) | 87 | `reverse_bits(x), reverse_bits(y)` → `reverse_bits(y), reverse_bits(x)` |
| [`crypto/gcm` `mul`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L55) | 89 | `x[0], y[0]` → `y[0], x[0]` |
| [`crypto/gcm` `mul`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L56) | 92 | `x[1], y[1]` → `y[1], x[1]` |
| [`crypto/gcm` `mul`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L57) | 95 | `x[0] ^ x[1], y[0] ^ y[1]` → `y[0] ^ y[1], x[0] ^ x[1]` |
| [`crypto/gcm` `GHash::update_block`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L121) | 130 | `[self.y[0] ^ b[0], self.y[1] ^ b[1]], self.h` → `self.h, [self.y[0] ^ b[0], self.y[1] ^ b[1]]` |
| [`crypto/gcm` `GHash::update_padded`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L134) | 138 | `>=` → `>` |
| [`crypto/poly1305` `freeze`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/poly1305/src/poly1305.rt#L97) | 76 | `carry(&mut h);` → (taken out) |
| [`crypto/poly1305` `freeze`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/poly1305/src/poly1305.rt#L98) | 77 | `carry(&mut h);` → (taken out) |
| [`crypto/poly1305` `Poly1305::block`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/poly1305/src/poly1305.rt#L166) | 104 | `&a, &self.r` → `&self.r, &a` |
| [`crypto/mont` `sub_raw`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/mont/src/mont.rt#L61) | 22 | `b[0], 0` → `0, b[0]` |
| [`crypto/mont` `sub_raw`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/mont/src/mont.rt#L62) | 26 | `b[1], c` → `c, b[1]` |
| [`crypto/mont` `sub_raw`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/mont/src/mont.rt#L63) | 30 | `b[2], c` → `c, b[2]` |
| [`crypto/mont` `sub_raw`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/mont/src/mont.rt#L64) | 34 | `b[3], c` → `c, b[3]` |
| [`http` `field_lines`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L340) | 167 | `>=` → `>` |
| [`http` `host_rule`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L431) | 234 | `major, minor` → `minor, major` |
| [`http` `read`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L688) | 369 | `text.len() - start, limit` → `limit, text.len() - start` |
| [`http` `read`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L689) | 378 | `major, minor` → `minor, major` |

## It never ends, as we read it, and no tool showed it (31)

| Function | Number | Change |
|---|---:|---|
| [`crypto` `pad`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/src/sha256.rt#L48) | 3 | `out.len() % block_len` → `block_len % out.len()` |
| [`crypto` `pad`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/src/sha256.rt#L49) | 6 | `out.push(0);` → (taken out) |
| [`crypto/tls` `last_nonzero`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/tls/src/record.rt#L249) | 47 | `at -= 1;` → (taken out) |
| [`crypto/aes` `shift_rows`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L182) | 41 | `i += 1;` → (taken out) |
| [`crypto/aes` `to_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L212) | 57 | `r += 1;` → (taken out) |
| [`crypto/aes` `to_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L218) | 64 | `b += 1;` → (taken out) |
| [`crypto/aes` `to_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L220) | 65 | `k += 1;` → (taken out) |
| [`crypto/aes` `from_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L237) | 75 | `b += 1;` → (taken out) |
| [`crypto/aes` `from_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L243) | 81 | `r += 1;` → (taken out) |
| [`crypto/aes` `from_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L245) | 82 | `k += 1;` → (taken out) |
| [`crypto/aes` `add_round_key`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L329) | 123 | `i += 1;` → (taken out) |
| [`crypto/aes` `cipher_planes`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L347) | 136 | `round += 1;` → (taken out) |
| [`crypto/aes` `expand_key`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L437) | 206 | `j += 1;` → (taken out) |
| [`crypto/aes` `expand_key`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L448) | 240 | `i += 1;` → (taken out) |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L500) | 253 | `m += 1;` → (taken out) |
| [`crypto/aes` `Aes::new`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L503) | 256 | `r += 1;` → (taken out) |
| [`crypto/aes` `Aes::encrypt_block`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L532) | 267 | `i += 1;` → (taken out) |
| [`crypto/aes` `Aes::encrypt_block`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/aes/src/aes.rt#L539) | 273 | `j += 1;` → (taken out) |
| [`crypto/gcm` `Gcm<C>::apply_keystream`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L100) | 15 | `k += 1;` → (taken out) |
| [`crypto/gcm` `Gcm<C>::apply_keystream`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L103) | 17 | `i += 64;` → (taken out) |
| [`crypto/gcm` `Gcm<C>::tag`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/gcm.rt#L121) | 27 | `j += 1;` → (taken out) |
| [`crypto/gcm` `GHash::update_padded`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/crypto/gcm/src/ghash.rt#L138) | 143 | `i += 16;` → (taken out) |
| [`http` `find_end`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L618) | 332 | `rest = &rest[4..];` → (taken out) |
| [`http` `find_end`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/src/head.rt#L624) | 338 | `rest = &rest[1..];` → (taken out) |
| [`http/chunked` `Decoder::feed`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/chunked/src/chunked.rt#L132) | 16 | `n == left` → `false && (n == left)` |
| [`http/chunked` `Decoder::feed`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/chunked/src/chunked.rt#L132) | 18 | `==` → `!=` |
| [`http/framing` `split_into`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/framing/src/framing.rt#L51) | 14 | `rest = &rest[i + 1..];` → (taken out) |
| [`http/framing` `split_into`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/framing/src/framing.rt#L54) | 17 | `i += 1;` → (taken out) |
| [`http/framing` `trim_item`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/framing/src/framing.rt#L65) | 20 | `item = rest;` → (taken out) |
| [`http/framing` `trim_item`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/framing/src/framing.rt#L68) | 21 | `item = rest;` → (taken out) |
| [`http/framing` `first_chunked`](https://github.com/rattle-foundation/rattle/blob/v0.1.0-preview.4/stack/http/framing/src/framing.rt#L115) | 32 | `i += 1;` → (taken out) |
