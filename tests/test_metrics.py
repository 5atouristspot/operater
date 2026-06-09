# -*- coding: utf-8 -*-
import app as app_module
from app import (
    STATE,
    cpu_percent,
    load_values,
    memory_percent,
    rates,
    read_cpu_times,
    read_disk_totals,
    read_net_totals,
    read_processes,
)


def test_read_cpu_times(mock_read_file):
    total, idle = read_cpu_times()
    assert total == 3500.0
    assert idle == 2000.0


def test_cpu_percent_first_sample_is_zero(mock_read_file):
    assert cpu_percent() == 0.0


def test_cpu_percent_computes_usage(mock_read_file):
    cpu_percent()
    STATE['last_cpu'] = (1000.0, 500.0)
    usage = cpu_percent()
    assert 0.0 < usage <= 100.0


def test_memory_percent(mock_read_file):
    assert memory_percent() == 60.0


def test_read_disk_totals_skips_virtual_devices(mock_read_file):
    reads, writes = read_disk_totals()
    assert reads == 100 * 512.0
    assert writes == 200 * 512.0


def test_read_net_totals_skips_loopback(mock_read_file):
    inbound, outbound = read_net_totals()
    assert inbound == 1000.0
    assert outbound == 2000.0


def test_rates_first_sample_returns_zeros(mock_read_file):
    assert rates(10.0) == (0.0, 0.0, 0.0, 0.0)


def test_rates_computes_deltas(mock_read_file, monkeypatch):
    monkeypatch.setattr(app_module, 'read_disk_totals', lambda: (0.0, 0.0))
    monkeypatch.setattr(app_module, 'read_net_totals', lambda: (0.0, 0.0))
    rates(1.0)
    monkeypatch.setattr(app_module, 'read_disk_totals', lambda: (1048576.0, 2097152.0))
    monkeypatch.setattr(app_module, 'read_net_totals', lambda: (125000.0, 250000.0))
    disk_read, disk_write, net_in, net_out = rates(3.0)
    assert disk_read == 0.5
    assert disk_write == 1.0
    assert net_in == 0.5
    assert net_out == 1.0


def test_load_values(mock_read_file, monkeypatch):
    monkeypatch.setattr(app_module.os, 'sysconf', lambda name: 4 if name == 'SC_NPROCESSORS_ONLN' else 100)
    load1, cores = load_values()
    assert load1 == 1.5
    assert cores == 4


def test_read_processes_builds_rows(mock_read_file, mock_proc_list):
    rows = read_processes(100.0)
    assert len(rows) == 2
    assert rows[0]['cpu'] == 0.0
    STATE['last_proc'] = {'1': 100.0, '2': 300.0}
    STATE['last_proc_time'] = 90.0
    rows = read_processes(100.0)
    cpus = {row['pid']: row['cpu'] for row in rows}
    assert cpus['1'] > 0.0
    assert cpus['2'] > cpus['1']
