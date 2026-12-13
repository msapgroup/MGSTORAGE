import tempfile,storage as s
from pathlib import Path
from unittest.mock import patch
def mock_dpapi(data,encrypt,*,user_only):
    assert user_only
    return bytes(x^91 for x in data)
with tempfile.TemporaryDirectory() as d,patch.object(s,'LEGACY',Path(d)/'profile'),patch.object(s,'protect',mock_dpapi):
    a=s.account('test password')
    assert not s.saved_login(a)
    s.remember_login('test password',a)
    assert b'test password' not in s.login_file().read_bytes()
    assert s.saved_login(a)=='test password'
    assert not s.saved_login(s.account('changed password'))
    assert not s.login_file().exists()
    s.remember_login('test password',a)
    assert not s.saved_login(dict(a,deadline=1))
    s.login_file().write_bytes(b'corrupt')
    assert not s.saved_login(a)
    s.remember_login('test password',a)
    s.forget_login()
    assert not s.saved_login(a)
    print('Remember, clear, expired, corrupt and changed password checks passed')
