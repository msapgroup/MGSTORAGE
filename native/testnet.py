import storage as s
import socket,ssl,io
from unittest.mock import patch,MagicMock
from urllib.error import URLError,HTTPError
with patch.object(s.request,'build_opener') as builder:
 op=builder.return_value
 for x,msg in [(socket.gaierror(),'DNS'),(ssl.SSLCertVerificationError(),'certificate'),(TimeoutError(),'timed out'),(OSError('407 private'),'Proxy'),(ConnectionRefusedError(10061,'private'),'10061')]:
    op.open.side_effect=URLError(x)
    try:s.api('example/app','secret');assert False
    except ValueError as e:assert msg in str(e) and 'private' not in str(e) and 'secret' not in str(e)
 for code in [401,403,404,429]:
    op.open.side_effect=HTTPError('u',code,'test',{},None)
    try:s.api('example/app','secret');assert False
    except ValueError as e:assert str(code) in str(e)
 op.open.side_effect=[io.BytesIO(b'{"current_user_url":"url"}')]
 assert 'OK' in s.run({},'probe')
 assert not op.open.call_args.args[0].has_header('Authorization')
 op.open.side_effect=[HTTPError('u',302,'found',{'Location':'https://example.org/data?sig=secret'},None),io.BytesIO(b'zip')]
 assert s.api('example/app','secret',True).read()==b'zip'
 assert not op.open.call_args.args[0].has_header('Authorization')
print('Network cases passed')
