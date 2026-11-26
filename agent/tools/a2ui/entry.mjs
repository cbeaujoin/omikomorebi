// The slice of @a2ui/web_core this renderer needs.
//
// Not the package root: its index also exports the v0.8 / v0.9 adapters and the
// RPC layer, which the chat never touches. The subpath exports below are the
// protocol/state half of the library; the renderers (Lit, React, …) are the
// half that needs a DOM, and this plugin replaces them with QML.
export * from "@a2ui/web_core/catalog";
export * from "@a2ui/web_core/state";
export * from "@a2ui/web_core/processing";
export * from "@a2ui/web_core/resolution";
export * from "@a2ui/web_core/validation";
export * from "@a2ui/web_core/expressions";
export * from "@a2ui/web_core/reactivity";

// The published v1.0 basic catalog document, generated into ./generated/ from
// the pinned package by build.js. The agent composes against this document; the
// QML adapter draws the subset it knows and shows a placeholder for the rest.
export { catalog } from "./generated/catalog.js";
