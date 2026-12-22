"""README의 순위표를 'TIL을 기록한 날 수' 기준으로 갱신한다."""
import os
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

MEMBERS = ["cbnuleehyunwoo", "chohs4164", "eungyeong12", "first-woosun"]
WEEKLY_GOAL = 3
FIRST_WEEK = date(2026, 12, 28)  # 이 주부터 목표 달성을 판정한다.
# 쉬기로 미리 말한 주나 새 구성원의 합류 전 주: (아이디, 그 주 월요일)
EXEMPT = set()  # 예: {("chohs4164", date(2027, 1, 4))}
KST = timezone(timedelta(hours=9))
START, END = "<!-- leaderboard:start -->", "<!-- leaderboard:end -->"


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, encoding="utf-8").stdout


def load_days(repo):
    # 커밋 이메일만으로는 GitHub 아이디를 알 수 없어 API로 연결한다.
    logins = dict(
        line.split("\t")
        for line in run(
            "gh", "api", "--paginate", f"repos/{repo}/commits?per_page=100",
            "--jq", '.[] | [.sha, .author.login // ""] | @tsv',
        ).splitlines()
    )
    days = {member: set() for member in MEMBERS}
    log = run(
        "git", "log", "--full-history", "--no-merges", "--diff-filter=AM", "--format=%H %at",
        "--", "*.md", ":(exclude)README.md", ":(exclude)TEMPLATE.md",
    )
    for line in log.splitlines():
        sha, timestamp = line.split()
        login = logins.get(sha)
        if login in days:
            days[login].add(datetime.fromtimestamp(int(timestamp), KST).date())
        else:
            reason = f"{login}이 MEMBERS에 없습니다" if login else "커밋 이메일이 GitHub 계정에 연결되지 않았습니다"
            print(f"::warning title=집계에서 빠진 기록::{sha[:7]}: {reason}")
    return days


def score(days, today):
    """(최근 7일 기록일, 연속 기록일, 누적 기록일)"""
    days = {day for day in days if day <= today}
    recent = sum(day > today - timedelta(days=7) for day in days)
    # 오늘 아직 안 썼어도 어제까지 이어졌으면 연속으로 본다.
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return recent, streak, len(days)


def week_count(days, monday, today):
    return sum(monday <= day < monday + timedelta(days=7) and day <= today for day in days)


def rested_last_week(member, days, today):
    """지난주 목표에 못 미쳤고, 이번 주 목표도 아직 못 채웠는지"""
    monday = today - timedelta(days=today.weekday())
    last_monday = monday - timedelta(days=7)
    return (
        last_monday >= FIRST_WEEK
        and (member, last_monday) not in EXEMPT
        and week_count(days, last_monday, today) < WEEKLY_GOAL
        and week_count(days, monday, today) < WEEKLY_GOAL
    )


def render(days, today, repo):
    scores = {member: score(days[member], today) for member in days}
    monday = today - timedelta(days=today.weekday())
    cells = []
    for member in sorted(scores, key=lambda m: scores[m], reverse=True):
        recent, streak, total = scores[member]
        rank = 1 + sum(other > scores[member] for other in scores.values())
        title = {1: "🥇 1위", 2: "🥈 2위", 3: "🥉 3위"}.get(rank, f"{rank}위") if recent else "도전 대기 중"
        this_week = week_count(days[member], monday, today)
        done = " ✅" if this_week >= WEEKLY_GOAL else ""
        rested = "<br>\n      😴 지난주 쉬었음" if rested_last_week(member, days[member], today) else ""
        cells.append(f"""    <td align="center" valign="top" width="25%">
      <b>{title}</b><br><br>
      <a href="https://github.com/{member}"><img src="https://github.com/{member}.png?size=160" width="100" alt="{member} 프로필 사진"></a><br>
      <b>{member}</b><br><br>
      이번 주 <b>{this_week}/{WEEKLY_GOAL}일</b>{done}<br>
      최근 7일 <b>{recent}/7일</b><br>
      🔥 연속 <b>{streak}일</b><br>
      누적 <b>{total}일</b><br>
      <a href="https://github.com/{repo}/commits/main/?author={member}">기록 보기</a>{rested}
    </td>""")
    return "<table>\n  <tr>\n" + "\n".join(cells) + "\n  </tr>\n</table>"


def replace_board(readme, board):
    before, rest = readme.split(START)
    _, after = rest.split(END)
    return f"{before}{START}\n{board}\n{END}{after}"


if __name__ == "__main__":
    repo = os.environ["GITHUB_REPOSITORY"]
    path = Path("README.md")
    board = render(load_days(repo), datetime.now(KST).date(), repo)
    path.write_text(replace_board(path.read_text(encoding="utf-8"), board), encoding="utf-8")
