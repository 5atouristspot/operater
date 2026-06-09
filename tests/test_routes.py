# -*- coding: utf-8 -*-


def test_login_get_renders_form(client):
    response = client.get('/')
    assert response.status_code == 200
    assert b'operater login' in response.data


def test_login_post_valid_credentials(client):
    response = client.post('/', data={'username': 'jzh', 'password': 'jzh'}, follow_redirects=False)
    assert response.status_code == 302
    assert '/main' in response.headers.get('Location', '')


def test_login_post_invalid_credentials(client):
    response = client.post('/', data={'username': 'bad', 'password': 'bad'})
    assert response.status_code == 200
    assert b'Invalid username or password' in response.data


def test_main_requires_login(client):
    response = client.get('/main')
    assert response.status_code == 302
    assert response.headers.get('Location', '').endswith('/')


def test_main_ok_when_logged_in(logged_in_client):
    response = logged_in_client.get('/main')
    assert response.status_code == 200
    assert b'operater monitoring' in response.data


def test_metrics_unauthorized(client):
    response = client.get('/metrics')
    assert response.status_code == 401
    assert response.get_json()['error'] == 'unauthorized'


def test_metrics_payload(logged_in_client, mock_read_file, mock_proc_list):
    response = logged_in_client.get('/metrics')
    assert response.status_code == 200
    data = response.get_json()
    assert data['host'] == '192.168.57.136'
    assert 'cpu_percent' in data
    assert 'ram_percent' in data
    assert 'top_cpu' in data
    assert 'top_ram' in data
    assert isinstance(data['top_cpu'], list)
