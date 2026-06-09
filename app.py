# -*- coding: utf-8 -*-
import os
import time

from flask import Flask, jsonify, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = 'operater-secret-key'

STATE = {
    'last_time': None,
    'last_cpu': None,
    'last_disk': None,
    'last_net': None,
    'last_proc': {},
}

CLK_TCK = os.sysconf(os.sysconf_names.get('SC_CLK_TCK', 'SC_CLK_TCK'))
PAGE_SIZE = os.sysconf(os.sysconf_names.get('SC_PAGE_SIZE', 'SC_PAGE_SIZE'))


def safe_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def read_file(path):
    try:
        with open(path, 'r') as handle:
            return handle.read()
    except Exception:
        return ''


def read_cpu_times():
    for line in read_file('/proc/stat').splitlines():
        if line.startswith('cpu '):
            parts = [safe_float(x) for x in line.split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts)
            return total, idle
    return 0.0, 0.0


def cpu_percent():
    current = read_cpu_times()
    previous = STATE.get('last_cpu')
    STATE['last_cpu'] = current
    if not previous:
        return 0.0
    total_delta = current[0] - previous[0]
    idle_delta = current[1] - previous[1]
    if total_delta <= 0:
        return 0.0
    return max(0.0, min(100.0, (1.0 - idle_delta / total_delta) * 100.0))


def memory_percent():
    values = {}
    for line in read_file('/proc/meminfo').splitlines():
        parts = line.replace(':', '').split()
        if len(parts) >= 2:
            values[parts[0]] = safe_float(parts[1])
    total = values.get('MemTotal', 0.0)
    available = values.get('MemAvailable')
    if available is None:
        available = values.get('MemFree', 0.0) + values.get('Buffers', 0.0) + values.get('Cached', 0.0)
    if total <= 0:
        return 0.0
    return max(0.0, min(100.0, (total - available) * 100.0 / total))


def read_disk_totals():
    reads = 0.0
    writes = 0.0
    for line in read_file('/proc/diskstats').splitlines():
        parts = line.split()
        if len(parts) < 14:
            continue
        name = parts[2]
        if name.startswith('loop') or name.startswith('ram') or name.startswith('sr'):
            continue
        reads += safe_float(parts[5]) * 512.0
        writes += safe_float(parts[9]) * 512.0
    return reads, writes


def read_net_totals():
    inbound = 0.0
    outbound = 0.0
    for line in read_file('/proc/net/dev').splitlines()[2:]:
        if ':' not in line:
            continue
        iface, data = line.split(':', 1)
        iface = iface.strip()
        if iface == 'lo':
            continue
        parts = data.split()
        if len(parts) >= 16:
            inbound += safe_float(parts[0])
            outbound += safe_float(parts[8])
    return inbound, outbound


def rates(now):
    disk = read_disk_totals()
    net = read_net_totals()
    last_time = STATE.get('last_time')
    last_disk = STATE.get('last_disk')
    last_net = STATE.get('last_net')
    STATE['last_time'] = now
    STATE['last_disk'] = disk
    STATE['last_net'] = net
    if not last_time or not last_disk or not last_net:
        return 0.0, 0.0, 0.0, 0.0
    elapsed = max(0.1, now - last_time)
    disk_read = max(0.0, (disk[0] - last_disk[0]) / elapsed / 1024.0 / 1024.0)
    disk_write = max(0.0, (disk[1] - last_disk[1]) / elapsed / 1024.0 / 1024.0)
    net_in = max(0.0, (net[0] - last_net[0]) * 8.0 / elapsed / 1000.0 / 1000.0)
    net_out = max(0.0, (net[1] - last_net[1]) * 8.0 / elapsed / 1000.0 / 1000.0)
    return disk_read, disk_write, net_in, net_out


def load_values():
    parts = read_file('/proc/loadavg').split()
    load1 = safe_float(parts[0]) if parts else 0.0
    cores = 1
    try:
        cores = max(1, os.sysconf('SC_NPROCESSORS_ONLN'))
    except Exception:
        pass
    return load1, cores


def process_name(pid):
    name = ''
    status = read_file('/proc/%s/status' % pid)
    for line in status.splitlines():
        if line.startswith('Name:'):
            name = line.split(None, 1)[1]
            break
    cmdline = read_file('/proc/%s/cmdline' % pid).replace('\x00', ' ').strip()
    return (cmdline or name or ('pid-%s' % pid))[:28]


def read_processes(now):
    current = {}
    rows = []
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        stat = read_file('/proc/%s/stat' % pid)
        if not stat or ')' not in stat:
            continue
        try:
            after = stat.rsplit(')', 1)[1].split()
            utime = safe_float(after[11])
            stime = safe_float(after[12])
            rss_pages = safe_float(after[21])
            total_ticks = utime + stime
            rss_mb = rss_pages * PAGE_SIZE / 1024.0 / 1024.0
            current[pid] = total_ticks
            rows.append({'pid': pid, 'name': process_name(pid), 'ticks': total_ticks, 'rss_mb': rss_mb})
        except Exception:
            continue
    previous = STATE.get('last_proc') or {}
    elapsed = max(0.1, now - (STATE.get('last_proc_time') or now))
    cores = load_values()[1]
    for row in rows:
        old = previous.get(row['pid'], row['ticks'])
        row['cpu'] = max(0.0, (row['ticks'] - old) * 100.0 / CLK_TCK / elapsed / cores)
    STATE['last_proc'] = current
    STATE['last_proc_time'] = now
    return rows


def top_rows(rows, key, limit=6):
    ranked = sorted(rows, key=lambda item: item.get(key, 0.0), reverse=True)[:limit]
    return [{'name': item['name'], 'value': round(item.get(key, 0.0), 2)} for item in ranked]


@app.route('/', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if username == 'jzh' and password == 'jzh':
            session['logged_in'] = True
            return redirect(url_for('main'))
        error = 'Invalid username or password'
    return render_template('login.html', error=error)


@app.route('/main')
def main():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('main.html')


@app.route('/metrics')
def metrics():
    if not session.get('logged_in'):
        return jsonify({'error': 'unauthorized'}), 401
    now = time.time()
    disk_read, disk_write, net_in, net_out = rates(now)
    load1, cores = load_values()
    proc_rows = read_processes(now)
    cpu = cpu_percent()
    ram = memory_percent()
    payload = {
        'host': '192.168.57.136',
        'disk_read_mib': round(disk_read, 2),
        'disk_write_mib': round(disk_write, 2),
        'cpu_percent': round(cpu, 2),
        'ram_percent': round(ram, 2),
        'net_in_mbit': round(net_in, 2),
        'net_out_mbit': round(net_out, 2),
        'disk_io_pressure': round(min(100.0, max(disk_read, disk_write) * 3.0), 2),
        'cpu_pressure': round(cpu, 2),
        'memory_pressure': round(max(0.0, ram - 80.0) * 5.0, 2),
        'load_1m': round(load1, 2),
        'load_threads': round(load1, 2),
        'cpu_max': max(100.0, float(cores) * 100.0),
        'top_cpu': top_rows(proc_rows, 'cpu'),
        'top_ram': top_rows(proc_rows, 'rss_mb'),
    }
    return jsonify(payload)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=9000, debug=False, use_reloader=False)
