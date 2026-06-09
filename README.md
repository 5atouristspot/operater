# operater

Flask monitoring dashboard demo with an Nginx reverse proxy.

## Login

- Username: `jzh`
- Password: `jzh`

## Run Flask directly

```bash
cd /project/operater
pip install -r requirements.txt
python app.py
```

The Flask app listens on `127.0.0.1:9000` by default. Use the Nginx config in
`nginx/operater.conf` to expose the app on port `80`.

## Nginx route

```text
client -> http://SERVER_IP:80 -> nginx -> http://127.0.0.1:9000
```
