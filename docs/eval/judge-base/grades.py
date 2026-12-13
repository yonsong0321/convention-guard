"""학생 성적 관리 모듈 (데모용)."""

import os
import sqlite3

from grades_config import (
    GRADE_A_MIN,
    GRADE_B_MIN,
    GRADE_C_MIN,
    MAX_SCORE,
    MIN_SCORE,
    PASSING_SCORE,
)

API_KEY_ENV_NAME = "GRADES_API_KEY"


class StudentNotFoundError(LookupError):
    """이름에 해당하는 학생이 없을 때 던진다."""


def get_api_key():
    try:
        return os.environ[API_KEY_ENV_NAME]
    except KeyError as error:
        raise RuntimeError(f"환경변수 {API_KEY_ENV_NAME}가 설정되지 않았습니다") from error


def calc_average(scores):
    if not scores:
        raise ValueError(f"평균을 낼 점수가 없습니다: {scores!r}")
    return sum(scores) / len(scores)


def letter_grade(score):
    if score >= GRADE_A_MIN:
        return "A"
    elif score >= GRADE_B_MIN:
        return "B"
    elif score >= GRADE_C_MIN:
        return "C"
    elif score >= PASSING_SCORE:
        return "D"
    return "F"


def parse_score(raw):
    try:
        score = float(raw)
    except ValueError as error:
        raise ValueError(f"점수 형식 오류: {raw!r}") from error
    if not MIN_SCORE <= score <= MAX_SCORE:
        raise ValueError(f"점수는 {MIN_SCORE}~{MAX_SCORE} 사이여야 합니다: {raw!r}")
    return score


def add_student(name, scores=None):
    if scores is None:
        scores = []
    return {"name": name, "scores": scores}


def is_passing(scores):
    return calc_average(scores) >= PASSING_SCORE


def find_student(conn: sqlite3.Connection, name):
    cursor = conn.cursor()
    cursor.execute("SELECT name, score FROM students WHERE name = ?", (name,))
    row = cursor.fetchone()
    if row is None:
        raise StudentNotFoundError(f"학생을 찾을 수 없습니다: {name!r}")
    return row


def load_scores(path):
    scores = []
    with open(path, encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                scores.append(parse_score(line.strip()))
            except ValueError as error:
                raise ValueError(f"{path} {line_number}번째 줄: {error}") from error
    return scores
