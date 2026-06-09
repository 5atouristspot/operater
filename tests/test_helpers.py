# -*- coding: utf-8 -*-
from app import process_name, safe_float, top_rows


def test_safe_float_parses_numbers():
    assert safe_float('12.5') == 12.5
    assert safe_float('bad', 3.0) == 3.0


def test_top_rows_sorts_and_limits():
    rows = [
        {'name': 'a', 'cpu': 1.0},
        {'name': 'b', 'cpu': 9.0},
        {'name': 'c', 'cpu': 5.0},
    ]
    result = top_rows(rows, 'cpu', limit=2)
    assert result == [
        {'name': 'b', 'value': 9.0},
        {'name': 'c', 'value': 5.0},
    ]


def test_process_name_prefers_cmdline(mock_read_file, proc_files):
    files, _ = proc_files
    files['/proc/9/cmdline'] = '/bin/custom\x00-arg'
    files['/proc/9/status'] = 'Name:\tfallback\n'
    assert process_name('9') == '/bin/custom -arg'


def test_process_name_falls_back_to_status_name(mock_read_file):
    assert process_name('2') == 'heavy'


def test_process_name_falls_back_to_pid(mock_read_file):
    assert process_name('404') == 'pid-404'
