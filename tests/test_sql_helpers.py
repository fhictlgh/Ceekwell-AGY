from ceekwell.ui.inputs import (
    apply_reset_to_initial,
    apply_revert_to_last,
    apply_uppercase_keywords,
    uppercase_sql_keywords,
)


def test_uppercase_keywords_preserves_whitespace_identifiers_strings_and_comments():
    raw = "select  student_id, 'select from' -- from comment\n  from results where course = 'DB'"
    formatted = uppercase_sql_keywords(raw)
    assert formatted == (
        "SELECT  student_id, 'select from' -- from comment\n  FROM results WHERE course = 'DB'"
    )


def test_helper_callbacks_update_state_dict():
    state = {"next_sql": "select * from results"}
    apply_uppercase_keywords(state, "next_sql")
    assert state["next_sql"] == "SELECT * FROM results"

    apply_reset_to_initial(state, "next_sql", "SELECT studentno FROM results")
    assert state["next_sql"] == "SELECT studentno FROM results"

    apply_revert_to_last(state, "next_sql", "SELECT studentno, course FROM results")
    assert state["next_sql"] == "SELECT studentno, course FROM results"
