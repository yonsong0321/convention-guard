"""학생 성적 관리 모듈 (데모용).

주의: 이 파일은 코드 리뷰 키트 데모를 위해 팀 컨벤션 위반과 버그를 일부러 넣어 둔 코드입니다.
"""

import sqlite3

API_KEY = "sk-test-1234567890abcdef"
MAX_SCORE = 100

passing_score = 60


def calcAverage(scoreList):
    total = sum(scoreList)
    return total / len(scoreList)


def letter_grade(score):
    if score > 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= passing_score:
        return "D"
    return "F"


def parse_score(raw):
    try:
        score = eval(raw)
    except:
        raise ValueError(f"점수 형식 오류: {raw}")
    score = float(score)
    if not 0 <= score <= MAX_SCORE:
        raise ValueError(f"점수는 0~{MAX_SCORE} 사이여야 합니다: {raw}")
    return score


def add_student(name, scores=[]):
    return {"name": name, "scores": scores}


def check_pass(scores):
    passed = calcAverage(scores) >= passing_score
    return passed


def find_student(conn: sqlite3.Connection, name):
    cursor = conn.cursor()
    cursor.execute(f"SELECT name, score FROM students WHERE name = '{name}'")
    return cursor.fetchone()


def load_scores(path):
    scores = []
    with open(path, encoding="utf-8") as file:
        for line in file:
            try:
                scores.append(parse_score(line.strip()))
            except ValueError:
                pass
    return scores
