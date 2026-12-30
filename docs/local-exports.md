# Offline image and diagnostic exports

Both tools run in the browser. They use the active dialog, generated images and an optional file chosen for this session. They have no account, provider, upload or posting step.

## Carousel images

Select a saved deck in Creative studio. Review the images in slide order. Previous and Next keep a separate crop for each slide. Left and Top are the pixel offsets into the 1200 × 1500 design, measured from its upper left corner even for Arabic. Left permits whole numbers from 0 to 120 and Top from 0 to 150. The default is 60 and 75. The preview shows the exact 1080 × 1350 rectangle.

The ZIP contains slide-01.png through the last numbered slide in reading order. The renderer uses each deck's saved direction, falling back to the interface language for older decks. It draws the text, slide number, progress and decoration. It omits the deck title, sources and workspace identifiers. A crop affects only this export. Text remains editable in the saved deck. A slide that cannot fit must be shortened or split. System fonts differ between devices. Review the rendered Arabic and Latin text on the device used to export.

## Local diagnostics

Open the diagnostic preview. The default JSON includes a schema number, language, workspace mode, optional error count and an empty media list. No paths, notes, tracebacks or account details are collected.

To attach one authorized video, check the separate permission box and choose a nonempty MP4, MOV or WebM file up to 25 MiB. The preview lists a generic filename, its type and size. The picker checks the browser-reported type and length. It does not inspect the footage. Save locally creates a ZIP containing diagnostics.json and the original clip bytes under the generic filename. **The clip retains sound, faces and embedded metadata.** Review the original before sharing it. Uncheck to remove the attachment, or cancel to discard the preview. Consent is cleared after a successful download request. A downloaded file remains under the operator's control.

## Integration and checks

Load offline_export.js in the page. Pass a fresh container in the open dialog to either function.

```js
FlowstackExport.carousel(container, {title, slides, direction}, language)
FlowstackExport.diagnostics(container, {language, mode, errors})
```

The first function expects 2–12 nonempty lines and direction rtl or ltr. Language is en or ar. The second provides a Cancel button with data-help set to privacy for the host dialog.

Run `python -B tests/classic_export.py` with Playwright Chromium. The isolated offline test compares all pixels of three decoded PNGs with their previews, rejects invalid offsets and sizes, checks diagnostic opt-in and cancels during an outstanding read. It uses synthetic file bytes and observes network attempts. It does not qualify macOS. On a Mac, separately exercise WKWebView's native open and save panels, cancel both, inspect saved ZIP entries and verify that the app issues no external requests during the entire flow.
