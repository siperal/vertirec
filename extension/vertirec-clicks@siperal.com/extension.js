// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Siperal
// VertiRec Click Effects
//
// On Wayland, ordinary applications can neither see global mouse clicks nor
// draw above other windows, so VertiRec delegates that job to this tiny
// extension. It does nothing until VertiRec calls Start() over D-Bus, and it
// stops on its own when VertiRec calls Stop() or exits/crashes.
//
// Ripples are drawn on the GNOME Shell stage, so the screen cast captures them.

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Own a dedicated bus name so a sandboxed (Flatpak) VertiRec can reach this
// object without needing access to all of org.gnome.Shell.
const BUS_NAME = 'com.siperal.VertiRec.Clicks';
const OBJECT_PATH = '/com/siperal/VertiRec/Clicks';
const IFACE = `
<node>
  <interface name="com.siperal.VertiRec.Clicks">
    <method name="Start"/>
    <method name="Stop"/>
    <method name="Ping">
      <arg type="u" direction="out" name="version"/>
    </method>
  </interface>
</node>`;

const VERSION = 1;
const POLL_MS = 10;
const RIPPLE_SIZE = 64;
const DOT_SIZE = 22;

// [mask, rgb]: left = amber, middle = green, right = blue
const BUTTONS = [
    [Clutter.ModifierType.BUTTON1_MASK, '255, 190, 0'],
    [Clutter.ModifierType.BUTTON2_MASK, '87, 227, 137'],
    [Clutter.ModifierType.BUTTON3_MASK, '53, 132, 228'],
];

export default class VertiRecClicksExtension extends Extension {
    enable() {
        this._pollId = 0;
        this._ownerSub = 0;
        this._lastMods = 0;
        this._dots = new Map();   // mask -> dot actor while the button is held
        this._actors = new Set();
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, OBJECT_PATH);
        this._nameId = Gio.bus_own_name_on_connection(
            Gio.DBus.session, BUS_NAME, Gio.BusNameOwnerFlags.NONE, null, null);
    }

    disable() {
        this._stop();
        if (this._nameId) {
            Gio.bus_unown_name(this._nameId);
            this._nameId = 0;
        }
        this._dbus?.unexport();
        this._dbus = null;
        this._actors = null;
        this._dots = null;
    }

    // ---- D-Bus methods -------------------------------------------------
    StartAsync(_params, invocation) {
        this._watchCaller(invocation.get_sender());
        this._start();
        invocation.return_value(null);
    }

    Stop() {
        this._stop();
    }

    Ping() {
        return VERSION;
    }

    // ---- implementation ------------------------------------------------
    _watchCaller(sender) {
        this._unwatchCaller();
        if (!sender)
            return;
        // Stop automatically if VertiRec disappears from the bus.
        this._ownerSub = Gio.DBus.session.signal_subscribe(
            'org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged',
            '/org/freedesktop/DBus', sender, Gio.DBusSignalFlags.NONE,
            (_c, _s, _p, _i, _sig, params) => {
                const [, , newOwner] = params.deepUnpack();
                if (!newOwner)
                    this._stop();
            });
    }

    _unwatchCaller() {
        if (this._ownerSub) {
            Gio.DBus.session.signal_unsubscribe(this._ownerSub);
            this._ownerSub = 0;
        }
    }

    _start() {
        if (this._pollId)
            return;
        [, , this._lastMods] = global.get_pointer();
        // Button presses delivered to application windows are not emitted on
        // the stage, so poll the pointer state instead. This only runs between
        // Start() and Stop(), i.e. while VertiRec is recording.
        this._pollId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, POLL_MS, () => {
            this._poll();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _stop() {
        this._unwatchCaller();
        if (this._pollId) {
            GLib.source_remove(this._pollId);
            this._pollId = 0;
        }
        for (const actor of [...this._actors])
            actor.destroy();
        this._actors.clear();
        this._dots.clear();
    }

    _poll() {
        const [x, y, mods] = global.get_pointer();
        for (const [mask, rgb] of BUTTONS) {
            const down = (mods & mask) !== 0;
            const wasDown = (this._lastMods & mask) !== 0;
            if (down && !wasDown) {
                this._ripple(x, y, rgb);
                this._dots.set(mask, this._dot(x, y, rgb));
            } else if (down) {
                this._dots.get(mask)?.set_position(x - DOT_SIZE / 2, y - DOT_SIZE / 2);
            } else if (wasDown) {
                this._releaseDot(mask);
            }
        }
        this._lastMods = mods;
    }

    _addActor(size, x, y, style) {
        const actor = new St.Widget({
            style,
            width: size,
            height: size,
            x: x - size / 2,
            y: y - size / 2,
            reactive: false,
            can_focus: false,
        });
        actor.set_pivot_point(0.5, 0.5);
        const group = Main.layoutManager.uiGroup;
        group.add_child(actor);
        group.set_child_above_sibling(actor, null);
        this._actors.add(actor);
        actor.connect('destroy', () => this._actors.delete(actor));
        return actor;
    }

    _ripple(x, y, rgb) {
        const actor = this._addActor(RIPPLE_SIZE, x, y,
            `border-radius: ${RIPPLE_SIZE / 2}px;` +
            `border: 3px solid rgba(${rgb}, 0.95);` +
            `background-color: rgba(${rgb}, 0.28);`);
        actor.set_scale(0.25, 0.25);
        actor.ease({
            scale_x: 1.15,
            scale_y: 1.15,
            opacity: 0,
            duration: 550,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            onComplete: () => actor.destroy(),
        });
    }

    _dot(x, y, rgb) {
        return this._addActor(DOT_SIZE, x, y,
            `border-radius: ${DOT_SIZE / 2}px;` +
            `background-color: rgba(${rgb}, 0.55);` +
            'border: 2px solid rgba(255, 255, 255, 0.85);');
    }

    _releaseDot(mask) {
        const dot = this._dots.get(mask);
        this._dots.delete(mask);
        dot?.ease({
            opacity: 0,
            scale_x: 0.4,
            scale_y: 0.4,
            duration: 180,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => dot.destroy(),
        });
    }
}
