import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
const X = `<node><interface name="uphabits.Probe">
<method name="State"><arg type="s" direction="out"/></method>
<method name="Click"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="ActivateOther"><arg type="s" direction="in"/></method>
<method name="HideOverview"/><method name="ShowOverview"/><method name="Key"><arg type="u" direction="in"/></method>
<method name="Shot"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
</interface></node>`;
export default class {
  enable() {
    this._d = Gio.DBusExportedObject.wrapJSObject(X, this);
    this._d.export(Gio.DBus.session, '/probe');
    this._n = Gio.bus_own_name(Gio.BusType.SESSION, 'uphabits.Probe', 0, null, null, null);
    this._p = global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
  }
  disable() { this._d.unexport(); Gio.bus_unown_name(this._n); this._p = null; }
  ShowOverview() { Main.overview.show(); }
  Key(sym) { const t = GLib.get_monotonic_time();
    this._k ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
    this._k.notify_keyval(t, sym, Clutter.KeyState.PRESSED); this._k.notify_keyval(t + 20000, sym, Clutter.KeyState.RELEASED); }
  HideOverview() { Main.overview.hide(); }
  State() {
    const w = global.get_window_actors().map(a => a.meta_window);
    return JSON.stringify({overview: Main.overview.visible, focus: global.display.focus_window?.title ?? null, monitor: global.display.focus_window?.get_monitor() ?? null,
      bottom_to_top: w.map(x => `${x.title}|or=${x.is_override_redirect()}|above=${x.is_above()}|fs=${x.is_fullscreen()}|mon=${x.get_monitor()}|attn=${x.demands_attention}|ut=${x.get_user_time()}`)});
  }
  Click(x, y) {
    const t = GLib.get_monotonic_time();
    this._p.notify_absolute_motion(t, x, y);
    // The window under the pointer is only known after the move is handled.
    for (const [delay, state] of [[80, Clutter.ButtonState.PRESSED], [140, Clutter.ButtonState.RELEASED]])
      GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
        this._p.notify_button(GLib.get_monotonic_time(), 1, state);
        return GLib.SOURCE_REMOVE;
      });
  }
  ActivateOther(title) {
    for (const a of global.get_window_actors()) if (a.meta_window.title === title) Main.activateWindow(a.meta_window);
  }
  ShotAsync([path], inv) {
    const s = Gio.File.new_for_path(path).replace(null, false, 0, null);
    new Shell.Screenshot().screenshot(false, s, (o, r) => {
      let ok = false; try { o.screenshot_finish(r); ok = true; } catch (e) { logError(e); }
      s.close(null); inv.return_value(new GLib.Variant('(b)', [ok]));
    });
  }
}
