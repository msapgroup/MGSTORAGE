import tempfile,storage as s
from pathlib import Path
from unittest.mock import Mock
with tempfile.TemporaryDirectory() as d:
 s.HOME=Path(d);s.LEGACY=s.HOME/'profile';s.LEGACY.mkdir()
 s.TOKEN=s.HOME/'github.bin';s.CFG=s.HOME/'settings.json'
 s.protect=lambda b,e:b[::-1]
 s.SERVICE=True
 s.api=Mock(return_value={'login':'example'})
 s.store=Mock()
 assert s.token_state()=='missing'
 (s.LEGACY/'github.bin').write_bytes(b'nekot')
 (s.HOME/'ready').touch()
 assert s.can_recover()
 s.recover_token()
 assert s.token_state()=='saved' and s.disconnected()
 s.resume_github()
 s.restore_settings(dict(days=7))
 assert s.TOKEN.read_bytes()==b'nekot' and s.disconnected()
 s.TOKEN.unlink()
 (s.HOME/'github.forgotten').touch()
 assert not s.can_recover()
 print('Profile recovery, reconnect, restore and forget passed')
