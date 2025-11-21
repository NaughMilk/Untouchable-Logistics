from app import app
client = app.test_client()
with client.session_transaction() as sess:
    sess['user'] = {'name': 'admin', 'role': 'owner'}
resp = client.post('/owner/orders/6828586B/confirm', headers={'X-Requested-With': 'XMLHttpRequest'})
print('status', resp.status_code)
print('data', resp.data[:200])
