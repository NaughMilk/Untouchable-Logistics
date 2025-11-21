from app import app
client = app.test_client()
with client.session_transaction() as sess:
    sess['user']={'name':'owner','role':'owner'}
resp = client.get('/owner/dashboard')
print('status', resp.status_code)
print(resp.data[:200])
