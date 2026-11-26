// The A2UI engine behind the chat's surfaces.
//
// This is a JS import, so it is one object per QML engine: the catalog is
// parsed once (~20 ms), not once per message. The renderer is QML (A2uiNode),
// but the protocol half — message validation, data binding, template
// expansion, actions — is the real @a2ui/web_core, vendored in
// vendor/a2ui/a2ui.js. See docs/agent/a2ui.md for why it is vendored and how it is
// rebuilt.
//
// Nothing here draws. These are the reads the QML nodes make, so the adapter
// stays a view: `type`, `read`, `child`, `children`, `write`, `dispatch`.

.pragma library

// The bundle is attached by A2uiSurface (its QML `import`), because a plain
// .js cannot import another script in Qt's engine. `.pragma library` makes this
// file one instance per engine, so the catalog is parsed once, not per row.
var _core = null
var DEFAULT_VERSION = "1.0"

var _catalog = null
var _document = null

function attach(core) {
  _core = core
}

function attached() {
  return _core !== null
}

function core() {
  if (_core === null) throw new Error("A2UI core not attached")
  return _core
}

function document() {
  if (_document === null) _document = core().catalog
  return _document
}

function catalogId() {
  return String(document().catalogId || "")
}

// One Catalog for the process. Building it validates the document against the
// protocol, which is the check that would catch a corrupted vendored bundle.
function catalog() {
  if (_catalog === null) _catalog = core().Catalog.fromJson(document())
  return _catalog
}

function errorText(error) {
  if (!error) return ""
  var name = error.name ? String(error.name).replace(/^_/, "") : "error"
  var message = error.message ? String(error.message) : String(error)
  return name + ": " + message
}

// The daemon forwards the agent's envelopes verbatim. Two tolerances: a
// missing `version` is the only one we accept (models drop it constantly), and
// a surface that is updated without being created gets the create the spec
// requires, under the id the update already uses.
function normalize(envelopes) {
  var out = []
  var created = {}
  var wanted = ""
  for (var i = 0; i < envelopes.length; i++) {
    var message = envelopes[i]
    if (!message || typeof message !== "object") continue
    if (!message.version) message.version = DEFAULT_VERSION
    if (message.createSurface && message.createSurface.surfaceId) {
      created[String(message.createSurface.surfaceId)] = true
      if (!message.createSurface.catalogId) message.createSurface.catalogId = catalogId()
    }
    if (message.updateComponents && message.updateComponents.surfaceId) {
      wanted = String(message.updateComponents.surfaceId)
    }
    out.push(message)
  }
  for (var id in created) {
    if (created.hasOwnProperty(id)) return out
  }
  if (wanted !== "") {
    out.unshift({
      version: DEFAULT_VERSION,
      createSurface: { surfaceId: wanted, catalogId: catalogId(), dataModel: {} },
    })
  }
  return out
}

// Build a surface from one message's `ui` array.
//
// Returns { root, surface, processor, error } — `error` is a display string,
// never thrown, so one bad surface cannot take the chat panel with it.
function build(envelopes, onAction) {
  var result = { rootId: "", surface: null, processor: null, error: "" }
  if (!envelopes || envelopes.length === 0) {
    result.error = "empty ui payload"
    return result
  }
  try {
    // Re-read the payload as plain JSON before validating it. A surface that
    // arrives through a QML `var` property (the chat's ListView model, a
    // delegate's modelData) can be a QVariantList/Map rather than a JS array,
    // and the validator's array checks then see an object. One round trip is
    // far cheaper than one broken surface.
    var plain = JSON.parse(JSON.stringify(envelopes))
    var Core = core()
    var processor = new Core.MessageProcessor(
      [catalog()],
      function (action) { if (onAction) onAction(action) },
      { version: "v1.0" },
    )
    var messages = normalize(plain)
    // A surface id is unique for the renderer's lifetime, and the daemon may
    // replay the same message into a fresh panel; give each render its own.
    var suffix = "-" + Math.floor(Math.random() * 1e9).toString(36)
    for (var i = 0; i < messages.length; i++) {
      var message = messages[i]
      if (message.createSurface && message.createSurface.surfaceId) {
        message.createSurface.surfaceId = String(message.createSurface.surfaceId) + suffix
      }
      if (message.updateComponents && message.updateComponents.surfaceId) {
        message.updateComponents.surfaceId = String(message.updateComponents.surfaceId) + suffix
      }
      if (message.updateDataModel && message.updateDataModel.surfaceId) {
        message.updateDataModel.surfaceId = String(message.updateDataModel.surfaceId) + suffix
      }
      if (message.deleteSurface && message.deleteSurface.surfaceId) {
        message.deleteSurface.surfaceId = String(message.deleteSurface.surfaceId) + suffix
      }
    }
    processor.processMessages(messages)
    var surfaceId = String(messages[0].createSurface.surfaceId)
    var surface = processor.model.getSurface(surfaceId)
    if (!surface) {
      result.error = "no surface after " + messages.length + " message(s)"
      return result
    }
    var resolver = new Core.NodeResolver(surface)
    var root = core().getValue(resolver.rootNode)
    if (!root) {
      result.error = "no root component"
      return result
    }
    _serial++
    result.rootId = remember(root, "a2ui" + _serial)
    result.surface = surface
    result.processor = processor
    result.resolver = resolver
  } catch (error) {
    result.error = errorText(error)
  }
  return result
}

// ---------------------------------------------------------------- node reads
//
// Everything is addressed by node *id*, never by handing a node object around.
// A node kept in a QML `var` property is marshalled by value when another
// component (an inline `Component`, a `Loader` delegate) reads it, and its
// `props` signal does not survive that copy: reads silently return empty and a
// Button loses its child. Ids are strings, so they cross those boundaries
// intact; the objects stay here, in one map.

var _nodes = {}
var _prefixOf = {}
var _serial = 0

// Component ids are only unique inside one surface, and a transcript can hold
// several surfaces ("root" in each). Every build gets its own prefix, which is
// what crosses into QML.
function remember(node, prefix) {
  if (!node || !node.instanceId) return ""
  var key = prefix + "/" + node.instanceId
  _nodes[key] = node
  _prefixOf[key] = prefix
  var kids = childrenOf(node)
  for (var i = 0; i < kids.length; i++) remember(kids[i], prefix)
  var only = childOf(node)
  if (only) remember(only, prefix)
  return key
}

function keyOf(owner, prefix) {
  return prefix + "/" + owner.instanceId
}

function node(id) {
  return id && _nodes[id] ? _nodes[id] : null
}

function props(node) {
  if (!node || !node.props) return {}
  return core().getValue(node.props) || {}
}

// A resolved dynamic value is a ResolvedBinding (it carries `value`); a literal
// is the value itself, and a child is a node (it carries `instanceId`).
function unwrap(value) {
  if (!value || typeof value !== "object" || value.instanceId) return value
  if (core().ResolvedBinding && value instanceof core().ResolvedBinding) return value.value
  if (typeof value.value !== "undefined" &&
      (typeof value.set !== "undefined" || typeof value.path !== "undefined")) {
    return value.value
  }
  return value
}

function read(id, key, fallback) {
  var value = unwrap(props(node(id))[key])
  if (value === undefined || value === null || value === "") {
    return fallback === undefined ? "" : fallback
  }
  return value
}

function has(id, key) {
  var value = unwrap(props(node(id))[key])
  return value !== undefined && value !== null && value !== ""
}

function type(id) {
  var value = node(id)
  if (!value) return ""
  return String(value.type || "")
}

function state(id) {
  var value = node(id)
  if (!value) return "pending"
  return String(value.state || "resolved")
}

function childrenOf(owner) {
  var value = props(owner).children
  if (!value) return []
  if (Array.isArray(value)) return value
  return [value]
}

function childOf(owner) {
  var value = props(owner).child
  if (!value) return null
  if (Array.isArray(value)) return value.length > 0 ? value[0] : null
  return value
}

function children(id) {
  var out = []
  var owner = node(id)
  var prefix = _prefixOf[id] || ""
  var kids = childrenOf(owner)
  for (var i = 0; i < kids.length; i++) {
    if (kids[i] && kids[i].instanceId) out.push(keyOf(kids[i], prefix))
  }
  return out
}

function child(id) {
  var only = childOf(node(id))
  return only && only.instanceId ? keyOf(only, _prefixOf[id] || "") : ""
}

// Write a value back into the surface's data model. Only a WritableBinding
// (a `@path` field) can be written; literals stay read-only, which is the
// library protecting us from inventing state the agent does not own.
function write(id, key, value) {
  var binding = props(node(id))[key]
  if (!binding || typeof binding !== "object") return false
  try {
    if (core().isWritable(binding)) {
      binding.set(value)
      return true
    }
  } catch (error) {
    return false
  }
  return false
}

function dispatch(id) {
  var action = props(node(id)).action
  if (typeof action !== "function") return false
  try {
    action()
    return true
  } catch (error) {
    return false
  }
}
