from unittest.mock import Mock,patch
import storage as s

app=Mock()
w=app.w
tray=s.ConsoleTray(app)
tray.prepare=Mock()
tray.shell=Mock(return_value=True)
w.state.return_value='zoomed'
tray.poll()
w.state.return_value='iconic'
tray.poll()
assert tray.hidden
w.withdraw.assert_called_once()
app.stop.assert_not_called()
w.state.return_value='withdrawn'
tray.taskbar=50000
tray.callproc=Mock(return_value=0)
tray.dispatch(0,tray.taskbar,0,0)
tray.poll()
assert tray.hidden and tray.shell.call_count==2
w.state.return_value='zoomed'
tray.dispatch(0,s.TRAY_EVENT,1,0x202)
tray.poll()
assert not tray.hidden
w.deiconify.assert_called_once()
assert ('zoomed',) in [c.args for c in w.state.call_args_list]
tray.shell.return_value=False
tray.minimize()
assert not tray.hidden
w.withdraw.assert_called_once()
tray.shell.return_value=True
tray.minimize()
tray.dispatch(0,s.TRAY_OPEN,0,0)
tray.poll()
assert not tray.hidden
tray.minimize()
tray.shell.return_value=False
tray.dispatch(0,tray.taskbar,0,0)
tray.poll()
assert not tray.hidden
tray.shell.return_value=True
tray.minimize()
with patch.object(s,'user_function',side_effect=lambda name,*args:Mock(return_value=2 if name=='TrackPopupMenu' else 1)):
    tray.dispatch(0,s.TRAY_EVENT,1,0x205)
    tray.poll()
app.stop.assert_called_once()
tray.close()
tray.shell.assert_called_with(2)
print('Tray minimize, restore, restart, fallback, reopen and exit passed')
