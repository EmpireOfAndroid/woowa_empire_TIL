import io
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from unittest.mock import patch

import leaderboard
from leaderboard import load_days, render, replace_board, rested_last_week, score

TODAY = date(2026, 1, 10)


def ago(*numbers):
    return {TODAY - timedelta(days=n) for n in numbers}


class LeaderboardTest(unittest.TestCase):
    def test_load_days_warns_about_uncounted_commits(self):
        outputs = [
            "aaaaaaa1\tchohs4164\nbbbbbbb2\t\nccccccc3\tstranger\n",
            # 2026-01-09 15:30 UTC = 한국 시간 1월 10일
            "aaaaaaa1 1767972600\nbbbbbbb2 1767972600\nccccccc3 1767972600\n",
        ]
        printed = io.StringIO()
        with patch.object(leaderboard, "run", side_effect=outputs), redirect_stdout(printed):
            days = load_days("o/r")
        self.assertEqual(days["chohs4164"], {TODAY})
        self.assertEqual(sum(map(len, days.values())), 1)
        warnings = printed.getvalue().splitlines()
        self.assertEqual(len(warnings), 2)
        self.assertIn("bbbbbbb: 커밋 이메일", warnings[0])
        self.assertIn("ccccccc: stranger", warnings[1])

    def test_score(self):
        self.assertEqual(score(set(), TODAY), (0, 0, 0))
        self.assertEqual(score(ago(0, 1, 2), TODAY), (3, 3, 3))
        self.assertEqual(score(ago(1, 2), TODAY), (2, 2, 2))  # 오늘은 아직 안 씀
        self.assertEqual(score(ago(2, 3), TODAY), (2, 0, 2))  # 연속 끊김
        self.assertEqual(score(ago(6, 7), TODAY), (1, 0, 2))  # 7일 경계
        self.assertEqual(score(ago(-1), TODAY), (0, 0, 0))  # 미래 날짜 제외

    def test_rank(self):
        board = render({"none": set(), "tie1": ago(0), "first": ago(0, 1), "tie2": ago(0)}, TODAY, "o/r")
        self.assertLess(board.index("<b>first"), board.index("<b>tie1"))
        self.assertLess(board.index("<b>tie2"), board.index("<b>none"))
        self.assertEqual(board.count("🥈 2위"), 2)
        self.assertEqual(board.count("도전 대기 중"), 1)

    def test_rested_last_week(self):
        monday = date(2027, 1, 4)  # 지난주는 첫 판정 주(12/28~1/3)
        last = {date(2026, 12, 28), date(2026, 12, 30), date(2027, 1, 3)}
        self.assertFalse(rested_last_week("a", last, monday))  # 월, 일 포함 3일
        two = last - {date(2027, 1, 3)}
        self.assertTrue(rested_last_week("a", two, monday))
        self.assertTrue(rested_last_week("a", two | {date(2026, 12, 27), monday}, monday))  # 다른 주는 안 셈
        caught_up = two | {date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6)}
        self.assertFalse(rested_last_week("a", caught_up, date(2027, 1, 6)))  # 이번 주 달성
        self.assertFalse(rested_last_week("a", set(), date(2027, 1, 3)))  # 판정 시작 전
        with patch.object(leaderboard, "EXEMPT", {("a", date(2026, 12, 28))}):
            self.assertFalse(rested_last_week("a", set(), monday))
            self.assertTrue(rested_last_week("b", set(), monday))

    def test_replace_keeps_surroundings(self):
        readme = "위\n<!-- leaderboard:start -->\n옛것\n<!-- leaderboard:end -->\n아래"
        self.assertEqual(replace_board(readme, "새것"), readme.replace("옛것", "새것"))


if __name__ == "__main__":
    unittest.main()
