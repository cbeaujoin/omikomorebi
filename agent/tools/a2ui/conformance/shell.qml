// The conformance test for the vendored A2UI core, run inside QML.
//
// The point is not the protocol (upstream tests that) but the join: that the
// bundle still parses in Qt's engine, that a surface resolves, that a `@path`
// field is live, that a template expands, that an action reaches the daemon,
// and that a malformed component is rejected instead of drawn.
//
// Run by agent/tools/a2ui/conformance.js, which prints the result.
import QtQuick
import Quickshell
// This file is copied to the temp config root by conformance.js, so these are
// root-relative on purpose: the mirror keeps A2uiEngine's own ../../../ import
// of the bundle valid.
import "vendor/a2ui/a2ui.js" as Core
import "qml/plugins/cards/A2uiEngine.js" as Engine
import "qml/plugins/cards"

ShellRoot {
  Item {
    id: root
    property var failures: []
    property int step: 0
    property var actionSeen: null

    function check(name, condition, detail) {
      if (!condition) root.failures.push(name + (detail ? " — " + detail : ""))
    }

    function catalogs() {
      return Engine.catalogId() === "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"
    }

    function resolvedSurface() {
      var envelopes = [
        { version: "1.0", createSurface: {
            surfaceId: "conformance",
            catalogId: Engine.catalogId(),
            dataModel: { title: "Omi", items: ["alpha", "beta"], note: "" } } },
        { version: "1.0", updateComponents: { surfaceId: "conformance", components: [
            { id: "root", component: "Column", children: ["card"] },
            { id: "card", component: "Card", child: "inner" },
            { id: "inner", component: "Column", children: ["t", "list", "field", "bt", "btn"] },
            { id: "t", component: "Text", text: { "@path": "/title" } },
            { id: "list", component: "List", children: { componentId: "row", path: "/items" } },
            { id: "row", component: "Text", text: { "@path": "" } },
            { id: "field", component: "TextField", label: "Note", value: { "@path": "/note" } },
            { id: "bt", component: "Text", text: "Go" },
            { id: "btn", component: "Button", child: "bt", variant: "primary",
              action: { event: { name: "go",
                                 context: { note: { "@path": "/note" } } } } }] } },
      ]
      var built = Engine.build(envelopes, function (action) { root.actionSeen = action })
      root.check("surface builds", built.error === "" && String(built.rootId || "") !== "", built.error)
      if (String(built.rootId || "") === "") return

      root.check("catalog id", root.catalogs())
      root.check("root is a Column", Engine.type(built.rootId) === "Column", Engine.type(built.rootId))

      var card = Engine.children(built.rootId)
      root.check("one top-level card", card.length === 1, String(card.length))
      if (card.length !== 1) return
      root.check("Card resolves", Engine.type(card[0]) === "Card", Engine.type(card[0]))
      var inner = Engine.child(card[0])
      root.check("Card has its child", inner !== "")
      if (inner === "") return
      var kids = Engine.children(inner)
      root.check("three-part column", kids.length === 5, String(kids.length))

      // `@path` binding: the resolved Text reads the data model.
      root.check("bound text", String(Engine.read(kids[0], "text")) === "Omi",
                 String(Engine.read(kids[0], "text")))

      // ChildList template: one node per array item, each with its own scope.
      var list = kids[1]
      var rows = Engine.children(list)
      root.check("template rows", rows.length === 2, String(rows.length))
      if (rows.length === 2) {
        root.check("row 0", String(Engine.read(rows[0], "text")) === "alpha",
                   String(Engine.read(rows[0], "text")))
        root.check("row 1", String(Engine.read(rows[1], "text")) === "beta",
                   String(Engine.read(rows[1], "text")))
      }

      // Two-way binding: the field writes back into the surface's data model.
      var field = kids[2]
      root.check("field empty", String(Engine.read(field, "value")) === "",
                 String(Engine.read(field, "value")))
      root.check("field writes", Engine.write(field, "value", "hello") === true)
      root.check("field reads back", String(Engine.read(field, "value")) === "hello",
                 String(Engine.read(field, "value")))

      // Actions: the Button's closure reaches the handler with its context.
      root.check("button dispatches", Engine.dispatch(kids[4]) === true)
      root.check("action name", root.actionSeen && root.actionSeen.name === "go",
                 JSON.stringify(root.actionSeen))
      root.check("action carries data",
                 root.actionSeen && root.actionSeen.context &&
                 root.actionSeen.context.note === "hello",
                 JSON.stringify(root.actionSeen && root.actionSeen.context))
    }

    function rejectedSurface() {
      var wrong = [
        { version: "1.0", createSurface: { surfaceId: "bad", catalogId: Engine.catalogId() } },
        { version: "1.0", updateComponents: { surfaceId: "bad", components: [
            { id: "root", component: "Button", label: "not a button" }] } },
      ]
      var built = Engine.build(wrong, null)
      root.check("bad component rejected", String(built.rootId || "") === "" && built.error !== "",
                 built.error)
      root.check("error names the component", built.error.indexOf("Button") >= 0, built.error)
    }

    // Component ids are only unique per surface; two answers in one transcript
    // both have a "root". Each build gets its own id space, or the second
    // surface silently reads the first one's nodes.
    function twoSurfaces() {
      function one(surfaceId, title) {
        return [
          { version: "1.0", createSurface: { surfaceId: surfaceId,
              catalogId: Engine.catalogId(), dataModel: { title: title } } },
          { version: "1.0", updateComponents: { surfaceId: surfaceId, components: [
              { id: "root", component: "Text", text: { "@path": "/title" } }] } },
        ]
      }
      var first = Engine.build(one("one", "first"), null)
      var second = Engine.build(one("two", "second"), null)
      root.check("two surfaces build", first.rootId !== "" && second.rootId !== "", first.error)
      root.check("ids are namespaced", first.rootId !== second.rootId)
      root.check("first keeps its text", String(Engine.read(first.rootId, "text")) === "first",
                 String(Engine.read(first.rootId, "text")))
      root.check("second keeps its text", String(Engine.read(second.rootId, "text")) === "second",
                 String(Engine.read(second.rootId, "text")))
    }

    function emptySurface() {
      var built = Engine.build([], null)
      root.check("empty payload refused", String(built.rootId || "") === "" && built.error !== "",
                 built.error)
    }

    // A real A2UI surface, drawn by the real adapter. The engine checks above
    // prove the protocol; this proves the QML compiles, builds its tree and
    // gives it a height — the class of bug a JS-only test cannot see.
    A2uiSurface {
      id: rendered
      width: 380
      height: implicitHeight
      envelopes: [
        { version: "1.0", createSurface: {
            surfaceId: "render",
            catalogId: "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json",
            dataModel: { title: "Omi", items: ["alpha", "beta"] } } },
        { version: "1.0", updateComponents: { surfaceId: "render", components: [
            { id: "root", component: "Column", children: ["t", "div", "list", "bt", "btn"] },
            { id: "t", component: "Text", text: { "@path": "/title" } },
            { id: "div", component: "Divider" },
            { id: "list", component: "List", children: { componentId: "row", path: "/items" } },
            { id: "row", component: "Text", text: { "@path": "" } },
            { id: "bt", component: "Text", text: "Go" },
            { id: "btn", component: "Button", child: "bt",
              action: { event: { name: "go" } } }] } },
      ]
    }

    Component.onCompleted: {
      try {
        Engine.attach(Core.A2UI)
        root.emptySurface()
        root.resolvedSurface()
        root.rejectedSurface()
        root.twoSurfaces()
      } catch (error) {
        root.failures.push("threw " + (error && error.message ? error.message : String(error)))
      }
      // One event-loop turn for the surface to build and lay out.
      renderTimer.start()
    }

    Timer {
      id: renderTimer
      interval: 1500
      onTriggered: {
        root.check("surface renders", rendered.ok === true, rendered.failure)
        root.check("surface has height", rendered.height > 60, String(rendered.height))

        // The stack positions its children by hand (they arrive through
        // Loaders, so their heights are real a turn after creation): assert the
        // order, because a stale position is exactly the failure this catches.
        var layout = rendered.children[0]
        var node = layout.children[0]
        var loader = node.children[0]
        var stack = loader ? loader.item : null
        root.check("stack exists", stack !== null)
        if (stack) {
          var previousBottom = -1
          var ordered = true
          for (var i = 0; i < stack.children.length; i++) {
            var child = stack.children[i]
            if (child.height <= 0) continue
            if (child.y < previousBottom) ordered = false
            previousBottom = child.y + child.height
          }
          root.check("children do not overlap", ordered)
          root.check("stack grew with its children", stack.height > 60, String(stack.height))

          // A control must be able to reach the surface: without `host` the
          // click is dropped silently (the bug this test exists for).
          var button = stack.children.length > 4 ? stack.children[4].item : null
          root.check("button exists", button !== null)
          if (button) {
            root.check("button has its surface", button.host !== null)
            var dispatched = button.host ? button.host.dispatch(button.nodeId) : false
            root.check("button dispatches", dispatched === true, "id=" + button.nodeId)
          }
        }
        if (root.failures.length > 0) {
          console.log("CONFORMANCE FAIL " + JSON.stringify(root.failures))
          Qt.exit(1)
          return
        }
        console.log("CONFORMANCE OK")
        Qt.exit(0)
      }
    }
  }
}
