# Changelog

<!--
Releasing: add an entry at the top ("## <version> - <YYYY-MM-DD>", the version
exactly as in addon/scripting_nodes/blender_manifest.toml, no "v"), set the
manifest to that version and push to main. CI publishes the GitHub release
v<version> with the entry as its notes. Newest first; scripts/changelog.py
reads this file.
-->

## 4.0.0-beta.5 - 2026-12-13

### Added

- Portals: Portal In and Portal Out pass a value or a flow across a node tree without a visible link. "Portal Link" turns the links of the selected nodes into portals, "Dissolve Portal" turns them back. Frame, Reroute and the portals are in a new Layout category.
- Icon browser: the Icon input opens a popup with a search field and a grid of all icons instead of a dropdown list.

### Changed

- Nodes can be made much wider (up to 3000 instead of 700), for long expressions and paths.
- While you build, the add-on is listed in Preferences › Add-ons with its preferences page, marked as the live add-on of Scripting Nodes.

### Fixed

- Preference properties can be shown and used outside the preferences (headers, panels, Get / Set Property) while building. They raised a KeyError before.
- References to other nodes follow copy and paste.
- Picking an icon for an enum item in an Operator or Preferences node's property list no longer fails.

## 4.0.0-beta.4 - 2026-10-19

### Added

- Viewport drawing: draw shapes in the 3D viewport, with nodes for screen positions.
- Scripts: the add-on's Python files are a list in the sidebar. The Script Function node calls a function from one of them, and Inline Script puts code straight into the flow.
- Assets: files or folders copied into the add-on, with an Asset node for their path.
- Folders: node trees and scripts can be organized into folders, which become packages in the add-on. The sidebar's Files list shows them.
- Node packages: install zips of extra nodes in the Preferences.
- Display Preview node for the rendered preview of a material, texture, light or world.
- Filter Function for UI Lists.
- A preview of the add-on's preferences.

### Changed

- The node categories are reorganized: Flow, Events, Operators, Python, Blender Data, Functions, Drawing.
- The Script node is replaced by Script Function and Inline Script.
- A pass over many nodes' usability, and Shortcut node improvements.
- The documentation was rewritten and extended.

### Fixed

- Navigating into and out of group nodes.
- Many smaller fixes.

## 4.0.0-beta.3 - 2026-10-18

### Added

- Display Icon node: draws an icon on its own at any size.

### Fixed

- Set Layout Scale, Set Layout State and Set Property Layout only change the elements after them, not those drawn before.

## 4.0.0-beta.2 - 2026-10-17

### Added

- Blender Function node: calls functions of Blender data.
- Data path browser: pick a path from Blender's data in a popup from a node's path field, with a filter per column.
- Claude Desktop setup snippet for the MCP server.

### Changed

- Clearer socket names on some nodes, e.g. a loop's "Done" output is now "After".

## 4.0.0-beta.1 - 2026-10-16

First public beta of Scripting Nodes 4: build Blender add-ons from node graphs that compile to a regular Python add-on. Requires Blender 5.0 or newer.
