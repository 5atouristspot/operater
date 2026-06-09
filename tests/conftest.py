# -*- coding: utf-8 -*-
import os

import pytest

# app.py reads CLK_TCK/PAGE_SIZE at import time; stub sysconf on non-Linux hosts.
if not hasattr(os, 'sysconf'):
    def _sysconf(name):
        return {
            'SC_CLK_TCK': 100,
            'SC_PAGE_SIZE': 4096,
            'SC_NPROCESSORS_ONLN': 4,
        }.get(name, 100)

    os.sysconf = _sysconf
    os.sysconf_names = {
        'SC_CLK_TCK': 'SC_CLK_TCK',
        'SC_PAGE_SIZE': 'SC_PAGE_SIZE',
    }

import app as app_module
from app import STATE, app

INITIAL_STATE = {
    'last_time': None,
    'last_cpu': None,
    'last_disk': None,
    'last_net': None,
    'last_proc': {},
}

PROC_STAT = (
    'cpu  1000 0 500 2000 0 0 0 0 0 0\n'
    'cpu0 500 0 250 1000 0 0 0 0 0 0\n'
)

PROC_MEMINFO = (
    'MemTotal:       10000 kB\n'
    'MemAvailable:    4000 kB\n'
)

PROC_DISKSTATS = (
    '8 0 sda 1 2 100 3 4 5 200 6 7 8 9 10 11 12\n'
    '7 0 loop0 9 8 7 6 5 4 3 2 1 0 0 0 0 0\n'
)

PROC_NET_DEV = (
    'Inter-|   Receive                                                |  Transmit\n'
    ' face |bytes    packets errs drop fifo frame compressed multicast|bytes\n'
    '    lo: 9999 10 0 0 0 0 0 0 0 9999 10 0 0 0 0 0 0 0 0 0 0 0\n'
    '  eth0: 1000 1 0 0 0 0 0 0 2000 2 0 0 0 0 0 0 0 0 0 0 0\n'
)

PROC_LOADAVG = '1.50 2.00 3.00 2/100 999\n'


def make_proc_stat(pid, utime='100', stime='50', rss='500'):
    # Fields after comm: state..cmajflt (10), utime, stime, eight fields, rss.
    tail = ' '.join(['0'] * 10 + [utime, stime] + ['0'] * 8 + [rss, '0'])
    return '%s (testproc) S %s\n' % (pid, tail)


@pytest.fixture(autouse=True)
def reset_state():
    STATE.clear()
    STATE.update(dict(INITIAL_STATE))
    yield


@pytest.fixture
def proc_files():
    files = {
        '/proc/stat': PROC_STAT,
        '/proc/meminfo': PROC_MEMINFO,
        '/proc/diskstats': PROC_DISKSTATS,
        '/proc/net/dev': PROC_NET_DEV,
        '/proc/loadavg': PROC_LOADAVG,
        '/proc/1/stat': make_proc_stat('1', '100', '50', '500'),
        '/proc/1/status': 'Name:\ttestproc\n',
        '/proc/1/cmdline': '/usr/bin/testproc\x00',
        '/proc/2/stat': make_proc_stat('2', '300', '100', '1000'),
        '/proc/2/status': 'Name:\theavy\n',
        '/proc/2/cmdline': '',
    }

    def fake_read(path):
        return files.get(path, '')

    return files, fake_read


@pytest.fixture
def mock_read_file(proc_files, monkeypatch):
    _, fake_read = proc_files
    monkeypatch.setattr(app_module, 'read_file', fake_read)
    return fake_read


@pytest.fixture
def mock_proc_list(monkeypatch):
    monkeypatch.setattr(app_module.os, 'listdir', lambda path: ['1', '2', 'self', 'thread-self'] if path == '/proc' else [])


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture
def logged_in_client(client):
    client.post('/', data={'username': 'jzh', 'password': 'jzh'}, follow_redirects=True)
    return client
