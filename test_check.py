import pytest

from check import LIMIT, too_big, untested


def test_size_counts_added_and_removed_lines():
    assert not too_big([(str(LIMIT - 1), "1", "run.py")])
    assert too_big([(str(LIMIT), "1", "run.py")])


def test_size_adds_up_every_file():
    assert too_big([(str(LIMIT), "0", "run.py"), ("1", "0", "README.md")])


def test_size_ignores_tests_and_images():
    assert not too_big([(str(LIMIT + 1), "0", "harness/test_run.py"), ("-", "-", "logo.png")])


@pytest.mark.parametrize("path", ["harness/players.py", "src/players.cpp", "src/players.h"])
def test_new_code_needs_its_own_test_file(path):
    assert untested([path], {"test_run"})
    assert not untested([path], {"test_run", "test_players"})


@pytest.mark.parametrize("path", ["README.md", "ruff.toml", "harness/test_players.py"])
def test_other_new_files_do_not(path):
    assert not untested([path], set())
