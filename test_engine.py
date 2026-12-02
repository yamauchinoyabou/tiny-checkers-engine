import unittest

import engine_src as E

START = "bbbbbbbbbbbb........wwwwwwwwwwww b 0"


def sq(name):
    f, r = "abcdefgh".index(name[0]), int(name[1]) - 1
    assert (f + r) % 2 == 0, name
    return r * 4 + f // 2


def board(**kw):
    """board(b='c3', W='d4 f6') -> 32-list; keys: b/B black man/king, w/W white."""
    b = [0] * 32
    for k, names in kw.items():
        for n in names.split():
            b[sq(n)] = E.LET.index(k)
    return b


def moves(b, side):
    return sorted(E.mstr(m) for m in E.gen(b, side))


class T(unittest.TestCase):
    def test_roundtrip_names(self):
        self.assertEqual([E.sqname(i) for i in (0, 3, 4, 31)], ["a1", "g1", "b2", "h8"])
        for i in range(32):
            self.assertEqual(sq(E.sqname(i)), i)

    def test_parse(self):
        b, side = E.parse(START)
        self.assertEqual((b[:12], b[12:20], b[20:], side), ([1] * 12, [0] * 8, [3] * 12, 0))

    def test_initial_black_has_7(self):
        b, side = E.parse(START)
        self.assertEqual(moves(b, side), ["a3b4", "c3b4", "c3d4", "e3d4", "e3f4", "g3f4", "g3h4"])
        before = list(b)
        E.gen(b, side)
        self.assertEqual(b, before)  # gen leaves the board untouched

    def test_initial_white_has_7(self):
        b, _ = E.parse(START)
        self.assertEqual(len(E.gen(b, 1)), 7)

    def test_only_maximal_jump(self):
        # c3 can jump d4 -> e5, and continue over f6 -> g7. Only the double.
        b = board(b="c3", w="d4 f6")
        self.assertEqual(moves(b, 0), ["c3e5g7"])

    def test_branch_both_maximal(self):
        # from c3: over d4 to e5, then either over f6 to g7 or over d6 to c7
        b = board(b="c3", w="d4 f6 d6")
        self.assertEqual(moves(b, 0), ["c3e5c7", "c3e5g7"])

    def test_capture_compulsory_and_free_choice(self):
        # captures beat steps, and a shorter capture is still a free choice
        b = board(b="a3 e3", w="b4 f4 d6")
        # a3 jumps b4 -> c5 then d6 -> e7 (double); e3 jumps f4 -> g5 (single)
        self.assertEqual(moves(b, 0), ["a3c5e7", "e3g5"])

    def test_crowning_ends_move(self):
        # black man jumps into rank 8 and could continue as king; must stop.
        # d6xe7 lands on f8 and crowns; a king on f8 could go on over g7 to h6.
        b = board(b="d6", w="e7 g7")
        self.assertEqual(moves(b, 0), ["d6f8"])

    def test_man_no_backward_capture(self):
        b = board(b="e5", w="d4")
        self.assertEqual(moves(b, 0), ["e5d6", "e5f6"])

    def test_king_captures_backward(self):
        b = board(B="e5", w="d4")
        self.assertEqual(moves(b, 0), ["e5c3"])

    def test_king_loop_uses_vacated_origin(self):
        # king circles: c3 -> e5 -> g3 -> e1? build a square loop of 4 men
        b = board(B="c3", w="d4 f4 f2 d2")
        # c3xd4 e5, e5xf4 g3, g3xf2 e1, e1xd2 c3 (origin vacated): 4 jumps
        self.assertIn("c3e5g3e1c3", moves(b, 0))

    def test_white_mirror(self):
        b = board(w="f6", b="e5 g5")
        self.assertEqual(moves(b, 1), ["f6d4", "f6h4"])

    def test_no_moves(self):
        b = board(b="a1", w="b2 c3")
        self.assertEqual(moves(b, 0), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
