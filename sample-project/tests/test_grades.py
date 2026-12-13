import sqlite3

import grades


def test_calc_average_returns_mean():
    """점수 목록의 평균은 산술 평균이어야 한다."""
    assert grades.calcAverage([80, 90, 100]) == 90


def test_letter_grade_returns_a_at_boundary():
    """A 등급의 최저점인 90점은 A여야 한다."""
    assert grades.letter_grade(90) == "A"


def test_letter_grade_returns_b_in_range():
    """B 구간 안의 점수는 B여야 한다."""
    assert grades.letter_grade(85) == "B"


def test_letter_grade_returns_f_below_passing():
    """합격 점수보다 낮으면 F여야 한다."""
    assert grades.letter_grade(59) == "F"


def test_parse_score_converts_number_text():
    """숫자 문자열은 같은 값의 실수로 바뀌어야 한다."""
    assert grades.parse_score("87.5") == 87.5


def test_add_student_keeps_given_scores():
    student = grades.add_student("kim", [70, 80])
    assert student["scores"] == [70, 80]


def test_check_pass_true_when_average_is_passing():
    """평균이 합격 점수 이상이면 합격이어야 한다."""
    assert grades.check_pass([60, 70]) is True


def test_find_student_returns_row():
    """이름으로 찾은 학생의 행을 그대로 돌려줘야 한다."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE students (name TEXT, score REAL)")
    conn.execute("INSERT INTO students VALUES ('lee', 88)")
    assert grades.find_student(conn, "lee") == ("lee", 88)


def test_load_scores_reads_valid_lines(tmp_path):
    """파일의 올바른 점수 줄을 모두 읽어야 한다."""
    score_file = tmp_path / "scores.txt"
    score_file.write_text("90\n75.5\n", encoding="utf-8")
    assert grades.load_scores(score_file) == [90.0, 75.5]
