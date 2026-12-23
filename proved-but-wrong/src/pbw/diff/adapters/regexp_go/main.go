// The reference of PB-T032: Go's regexp with Longest(), on the case format of coilregex's cli (tests/differential.py).
// Each byte becomes the rune with its number, so that Go's runes are coilregex's bytes, and offsets count runes.
package main

import (
	"bufio"
	"encoding/binary"
	"io"
	"os"
	"regexp"
	"unicode/utf8"
)

func latin1(b []byte) string {
	r := make([]rune, len(b))
	for i, c := range b {
		r[i] = rune(c)
	}
	return string(r)
}

func main() {
	in, err := io.ReadAll(os.Stdin)
	if err != nil {
		panic(err)
	}
	out := bufio.NewWriter(os.Stdout)
	defer out.Flush()
	next := func() string {
		n := binary.LittleEndian.Uint32(in)
		s := latin1(in[4 : 4+n])
		in = in[4+n:]
		return s
	}
	for len(in) > 0 {
		p, t := next(), next()
		re, err := regexp.Compile(p)
		if err != nil {
			out.WriteByte(0)
			continue
		}
		re.Longest()
		whole := byte(0)
		if regexp.MustCompile(`\A(?:` + p + `)\z`).MatchString(t) {
			whole = 2
		}
		if at := re.FindStringIndex(t); at != nil {
			out.WriteByte(5 + whole)
			for _, i := range at {
				binary.Write(out, binary.LittleEndian, uint32(utf8.RuneCountInString(t[:i])))
			}
		} else {
			out.WriteByte(1 + whole)
		}
	}
}
