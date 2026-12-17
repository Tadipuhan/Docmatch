# v1.8.38.3.9.2 — Interactive Document Canvas
- Ctrl+wheel changes zoom in discrete steps up to 400%; cursor anchor is preserved where scroll limits allow.
- Ordinary wheel retains native scrolling; Pan and existing draft editing remain unchanged.
- Disabled extraction drawing tools before a document is loaded.
- Fixed duplicate resizeEvent that shadowed adaptive toolbar logic in Rev01.
- Shortcut guide includes Ctrl+wheel. No new dependency.
- Windows visual UAT pending; Qt runtime unavailable in build environment. Existing PDF raster resolution unchanged; high zoom does not add source detail.
