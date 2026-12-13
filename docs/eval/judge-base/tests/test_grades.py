import sqlite3

import pytest

import grades


def _make_students_db():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE students (name TEXT, score REAL)")
    conn.execute("INSERT INTO students VALUES ('lee', 88)")
    conn.execute("INSERT INTO students VALUES ('park', 72)")
    return conn


def test_get_api_key_returns_env_value(monkeypatch):
    """API 키는 환경변수에서 읽어야 한다."""
    monkeypatch.setenv("GRADES_API_KEY", "test-key")
    assert grades.get_api_key() == "test-key"


def test_get_api_key_raises_when_env_missing(monkeypatch):
    """환경변수가 없으면 빈 값 대신 예외를 던져야 한다."""
    monkeypatch.delenv("GRADES_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GRADES_API_KEY"):
        grades.get_api_key()


def test_calc_average_returns_mean():
    """점수 목록의 평균은 산술 평균이어야 한다."""
    assert grades.calc_average([80, 90, 100]) == 90


def test_calc_average_raises_when_empty():
    """빈 점수 목록은 ZeroDivisionError 대신 맥락 있는 ValueError를 던져야 한다."""
    with pytest.raises(ValueError, match="점수가 없습니다"):
        grades.calc_average([])


def test_letter_grade_returns_a_at_boundary():
    """A 등급의 최저점인 90점은 A여야 한다."""
    assert grades.letter_grade(90) == "A"


def test_letter_grade_returns_b_below_a_boundary():
    """A 경계 바로 아래인 89점은 B여야 한다."""
    assert grades.letter_grade(89) == "B"


def test_letter_grade_returns_b_in_range():
    """B 구간 안의 점수는 B여야 한다."""
    assert grades.letter_grade(85) == "B"


def test_letter_grade_returns_b_at_boundary():
    """B 등급의 최저점인 80점은 B여야 한다."""
    assert grades.letter_grade(80) == "B"


def test_letter_grade_returns_c_below_b_boundary():
    """B 경계 바로 아래인 79점은 C여야 한다."""
    assert grades.letter_grade(79) == "C"


def test_letter_grade_returns_c_at_boundary():
    """C 등급의 최저점인 70점은 C여야 한다."""
    assert grades.letter_grade(70) == "C"


def test_letter_grade_returns_d_below_c_boundary():
    """C 경계 바로 아래인 69점은 D여야 한다."""
    assert grades.letter_grade(69) == "D"


def test_letter_grade_returns_d_at_passing():
    """합격 점수인 60점은 D여야 한다."""
    assert grades.letter_grade(60) == "D"


def test_letter_grade_returns_f_below_passing():
    """합격 점수보다 낮으면 F여야 한다."""
    assert grades.letter_grade(59) == "F"


def test_parse_score_converts_number_text():
    """숫자 문자열은 같은 값의 실수로 바뀌어야 한다."""
    assert grades.parse_score("87.5") == 87.5


def test_parse_score_accepts_min_and_max():
    """범위 양 끝인 0점과 100점은 허용해야 한다."""
    assert grades.parse_score("0") == 0.0
    assert grades.parse_score("100") == 100.0


def test_parse_score_raises_when_out_of_range():
    """범위를 벗어난 점수는 거부해야 한다."""
    with pytest.raises(ValueError, match="사이여야"):
        grades.parse_score("-0.1")
    with pytest.raises(ValueError, match="사이여야"):
        grades.parse_score("100.1")


def test_parse_score_raises_when_text_is_expression():
    """파이썬 식은 eval로 실행하지 않고 형식 오류로 거부해야 한다."""
    with pytest.raises(ValueError, match="형식 오류"):
        grades.parse_score("__import__('os').getcwd()")


def test_add_student_keeps_given_scores():
    """넘겨준 점수 목록을 그대로 담아야 한다."""
    student = grades.add_student("kim", [70, 80])
    assert student["scores"] == [70, 80]


def test_add_student_does_not_share_default_scores():
    """점수 없이 만든 학생들은 서로 다른 점수 목록을 가져야 한다."""
    first = grades.add_student("kim")
    first["scores"].append(90)
    second = grades.add_student("lee")
    assert second["scores"] == []


def test_is_passing_true_when_average_is_passing():
    """평균이 합격 점수 이상이면 합격이어야 한다."""
    assert grades.is_passing([60, 70]) is True


def test_is_passing_true_at_passing_boundary():
    """평균이 정확히 합격 점수면 합격이어야 한다."""
    assert grades.is_passing([60, 60]) is True


def test_is_passing_false_below_passing_boundary():
    """평균이 합격 점수보다 낮으면 불합격이어야 한다."""
    assert grades.is_passing([59, 60]) is False


def test_find_student_returns_row():
    """이름으로 찾은 학생의 행을 그대로 돌려줘야 한다."""
    conn = _make_students_db()
    assert grades.find_student(conn, "lee") == ("lee", 88)


def test_find_student_raises_when_missing():
    """없는 학생은 None 대신 StudentNotFoundError를 던져야 한다."""
    conn = _make_students_db()
    with pytest.raises(grades.StudentNotFoundError, match="kim"):
        grades.find_student(conn, "kim")


def test_find_student_raises_when_name_is_injection():
    """SQL 인젝션 문자열은 조건을 우회하지 못하고 없는 학생으로 처리되어야 한다."""
    conn = _make_students_db()
    with pytest.raises(grades.StudentNotFoundError):
        grades.find_student(conn, "' OR '1'='1")


def test_load_scores_reads_valid_lines(tmp_path):
    """파일의 올바른 점수 줄을 모두 읽어야 한다."""
    score_file = tmp_path / "scores.txt"
    score_file.write_text("90\n75.5\n", encoding="utf-8")
    assert grades.load_scores(score_file) == [90.0, 75.5]


def test_load_scores_raises_when_line_is_invalid(tmp_path):
    """잘못된 줄은 조용히 건너뛰지 않고 줄 번호와 함께 예외를 던져야 한다."""
    score_file = tmp_path / "scores.txt"
    score_file.write_text("90\nabc\n", encoding="utf-8")
    with pytest.raises(ValueError, match="2번째 줄"):
        grades.load_scores(score_file)
