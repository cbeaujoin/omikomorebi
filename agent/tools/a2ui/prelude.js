// What Qt's JavaScript engine does not give @a2ui/web_core.
//
// This runs before the generated body, is written by hand, and is the file to
// revisit when a Qt upgrade changes what V4 supports (the conformance test in
// tests/a2ui/ catches the reverse: a gap this file fails to cover).
//
// Observed on Qt 6.12 / quickshell 0.3.2:
//   * there is no `globalThis` at all (the library and its dependencies use it
//     for `crypto`, timers and one CommonJS shim);
//   * `Array.prototype.flatMap` / `flat` are missing (zod's error formatting);
//   * `Object.hasOwn`, `Object.fromEntries`, `Object.entries`, `Object.values`
//     are missing (catalog loading and the integrity checker);
//   * `String.prototype.matchAll` is missing (safe-regex checking).
//
// Everything here is standard-library plumbing; none of it changes A2UI's
// behaviour, and the bundle's own code stays untouched so `mise run agent:a2ui:build
// --verify` can reproduce it byte for byte.

var __G = typeof globalThis !== "undefined" ? globalThis : this;

if (!Array.prototype.flatMap) {
  Array.prototype.flatMap = function (callback, thisArg) {
    var out = [];
    for (var i = 0; i < this.length; i++) {
      var value = callback.call(thisArg, this[i], i, this);
      if (Array.isArray(value)) {
        for (var j = 0; j < value.length; j++) out.push(value[j]);
      } else {
        out.push(value);
      }
    }
    return out;
  };
}

if (!Array.prototype.flat) {
  Array.prototype.flat = function (depth) {
    var levels = depth === undefined ? 1 : depth;
    var out = [];
    for (var i = 0; i < this.length; i++) {
      var value = this[i];
      if (Array.isArray(value) && levels > 0) {
        var inner = value.flat(levels - 1);
        for (var j = 0; j < inner.length; j++) out.push(inner[j]);
      } else {
        out.push(value);
      }
    }
    return out;
  };
}

if (!Object.hasOwn) {
  Object.hasOwn = function (object, key) {
    return Object.prototype.hasOwnProperty.call(object, key);
  };
}

if (!Object.fromEntries) {
  Object.fromEntries = function (entries) {
    var out = {};
    for (var i = 0; i < entries.length; i++) out[entries[i][0]] = entries[i][1];
    return out;
  };
}

if (!Object.entries) {
  Object.entries = function (object) {
    var out = [];
    for (var key in object) {
      if (Object.prototype.hasOwnProperty.call(object, key)) out.push([key, object[key]]);
    }
    return out;
  };
}

if (!Object.values) {
  Object.values = function (object) {
    var out = [];
    for (var key in object) {
      if (Object.prototype.hasOwnProperty.call(object, key)) out.push(object[key]);
    }
    return out;
  };
}

if (!String.prototype.matchAll) {
  String.prototype.matchAll = function (pattern) {
    var flags = pattern.flags || "";
    var global = new RegExp(pattern.source, flags.indexOf("g") >= 0 ? flags : flags + "g");
    var out = [];
    var match;
    while ((match = global.exec(this)) !== null) {
      out.push(match);
      if (match[0] === "") global.lastIndex++;
    }
    return out;
  };
}
