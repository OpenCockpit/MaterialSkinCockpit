# Skin structure

How the sources in `src/skin/default/` are put together. The compiler features used here
(frames, `center`, `origin="screen"`, screen families, `$screen_center`) are described in the
SkinForge wiki, page "XML+ compiler".

## Layers

```
skin.yml                      lists the screens (and families of screens)
 └ screen_X.ymlinc            one screen: a frame, plus what is inside it
    └ screenpart_Window_*     a frame: a window size class (Small, Medium, Wide, Large, Full)
       └ screenpart_WindowChrome   background, title bar, clock, logo, key bar
          └ screenpart_WindowBase  the two background panels and the key bar
```

* **Frames** (`screenpart_Window_*.ymlinc`, root `frame: "true"`) are the size classes. Their
  size comes from `frames.ymlinc` (`window_medium_width`, ...); the content area of a class
  (`window_medium_content_x`, `..._content_width`, pager and list heights) is defined there too.
* A screen places its frame with `position: "center"` and positions everything else
  **relative to the frame**. A frame offset is never written into a screen; the lint
  (`tools/lint_frame_offsets.py`) fails if one is.
* Things that really belong to the screen, not the frame, say `origin: "screen"`.
* **Parts** (`screenpart_*`) sit at their own origin: the top-left of their content is 0,0 and
  the includer's `position` carries the offset. A part that is given a `size` can use
  `$width`/`$height`; other attributes on the include become variables (`clock_font`, ...).
  **A body (`screenpart_*Body*`) declares `width` and `height` as parameters, in one line** (`- param: {name: "size"}`) and is
  included with `position`, `width` and `height` instead of `size`: the compiler puts `$width`/`$height` back afterwards and
  warns about an attribute the body does not declare. What a body lays out starts at 0,0 of that box and covers it.
  A body that a frame places gets the whole body rectangle of the frame: the frame (`screenpart_Screen*`) has no margin and the
  screen file none to hand in. A body whose content is not meant to fill the rectangle (a margin, a block that floats in the window)
  is a table of one row and one column with the `position` and the size it needs (`position: "16,121"`, `width: "$width-16"`,
  `height: "$height-121"`), or a table with that `position` and size that holds the layout itself. `$width`/`$height` are the whole
  rectangle also inside such a table; the elements in its cells take the size of their cell (`100%`, `100%-77`).
  A body is designed so that no small adjustment is needed: a text is vertically centred (`valign: "center"`) in a row as high as
  the line it needs, so the space between two lines is the height of a row (or the `spacing` of the table), never an offset of a few
  pixels (a single digit `position`, a `100%-4`) on the element. An element that is smaller than its cell (an icon, a label of a fixed
  height) is placed by the `halign` / `valign` of the cell (`left`/`center`/`right`, `top`/`center`/`bottom`), not by a `position`.
  A part has no "template" kind: a part used by several screens (a window skeleton such as `screenpart_ConfigScreen`,
  the key bar `screenpart_ButtonsBar`) is named for what it is, and the content of one screen's frame is a *Body* (with `width`/`height`, see below).
* **Every screen has the same structure**: the screen file (`screen_<name>.yml`) only includes - the frame and the content
  - and the content is in a `screenpart_*Body*` part with a table, also if that has one row and one column. Elements a screen
  shows besides the body of its frame are in `screenpart_<name>OverlayBody`. Exceptions: the menus built by an applet
  (`screenpart_Menu`) and the screens without content (`PVRState`, `RadioInfoBar`, `SubtitleDisplay`) have no body.
* **Every screen has a file of its own** (`screen_<name>.yml`), also the ones that differ only in name, title and body: it
  includes the shared frame and hands the body in as `content`. So `yml2svg` can draw each of them (a member of a `screenfamily`
  in `skin.yml` has no file to draw).
* **The frame "transparent"** (`screenpart_ScreenTransparent` / `screenpart_WindowTransparent`, sizes `window_transparent_*` in
  `card_globals.yml`) is the Full frame without a surface, for a screen over the live picture: the window is as large as the screen,
  draws no canvas, and its header (title, clock) and footer (key bar) sit directly on the fades of the picture
  (`screenpart_CardsFade`), at the margins of the card screens (`cards_*`). The body is handed in as `content=` like with the
  other frames; what the screen shows besides it is in a `screenpart_<name>OverlayBody` at the origin of the screen. The channel
  selection as cards (`ChannelSelectionCards`) and the main menu as cards (`MenuHorizontal_mainmenu`) are its screens.
* Positions that follow the screen size use `$screen_width`, `$screen_height` and
  `$screen_center`, not `e`, `c` or `center`.

## Checks

* `tools/lint_frame_offsets.py` - no pasted frame offsets.
* `tools/unused_sources.py` - source files nothing reaches from `skin.yml` (`--delete` removes them).
* A refactor is verified by compiling before and after (`xmlinc.py`) and comparing the
  result; it should be identical.

## Selection, menu icons and fonts

* **The selected entry of a list is the inverse selection of Google TV:** a light grey
  (`md_inverse_surface`) with dark blue text (`md_inverse_on_surface`), in `windowstyle_0.ymlinc` and, for the lists
  of the plugins, `$backgroundColorSelected` / `$foregroundColorSelected`. Its corners are `$radius_item` (12).
  A list that sets its own selected colours (`*Selected` attributes, `color_sel`) must use the `md_inverse_*`
  roles too: a light accent such as `md_primary` is hardly visible on the grey. The grid EPG is the exception: in its
  "Graphics" mode, the default, a cell is a stretched tile (`epg/SelectedEvent.png` and the others in `epg/`), and the
  `Entry*Color*` attributes of the skin only apply to its "Text" mode; `tools/gen_icons.py` draws the tiles of the
  focused cell in the colour of the selection (the text colour still comes from the attribute).
* **Settings screens (a list of options to change) all use the Large frame.** A screen that is just the list
  with its description and footnote is a child of the `screenpart_ConfigScreen` family in `skin.yml` (a name,
  and a title where it has one). One with more content of its own (a status text, an info panel) has its own
  screen and body in `$window_large_*`, and places its extras where `screenpart_ConfigScreen` has the description
  (`20,600`). Popups, wizards and the lists of managed items (users, mounts) are not settings screens and keep
  their own size.
* **Menu icons** are Material Symbols, generated by `tools/gen_menu_icons.py` (the table of which
  symbol draws which file is in the script). Each comes twice: `<name>.svg`, outlined, and
  `<name>_selected.svg`, filled and in the dark colour of the pill. `screenpart_Menu` swaps in the
  filled one for the selected row (it is not named in `menuicons.ymlinc`; it is found next to the
  outlined one). Brand icons (`e2_emby_menu.png`, ...) have no filled variant and stay as they are.
* **The menus as a grid:** `screenpart_MenuGridBody` (screen `MenuHorizontal`, a `ScreenLarge` like the plugin
  list): 3 rows of 7 tiles (238 x 190, as in the plugin list), the description of the selected entry and the pager under them. `Screens/Menu.py` uses it
  for the main menu and every sub menu when the setting *Menu style* (System > User interface, stored in
  `config.usage.menu_style`) is *Horizontal*. With *Standard* the lists (`Menu`, `menu_<id>`, `screenpart_Menu`) are
  used as before. The plugin sets it to *Horizontal* when the skin is selected and puts it back to
  what it was when another skin is selected (`syncMenuStyle` in `plugin.py`; the value before is kept in `menu_style_before`); a choice made
  in between is left alone. If the plugin is removed while the skin is active, the setting is put back when enigma2 ends
  (`autoStart` with reason 1 writes the settings once more: the prerm cannot, enigma2 writes the file from memory when it ends). enigma2 only offers the setting when the skin has a `MenuHorizontal` screen. The tiles load their icons at
  96 px from `menuicons` in an applet (the menu hands in 48 px ones, `MenuIconSize`, which the list needs). The selected
  tile is the inverse pill of the lists with the filled dark blue icon (`<name>_selected.svg`): the applet puts a build
  function on the content of the tiles that swaps it in for the tile that is selected at the moment it is painted, as
  `screenpart_Menu` does for its list. An icon without a `_selected` variant (the brand PNGs) stays as it is.
* **Fonts:** Roboto Regular for the text, Roboto Medium for the `*_emphasized` styles (Material uses 500
  there, not 700). Both are in `fonts/`.

## Known exceptions

* `screenpart_WlanStatusPanel`: the `Statustext` label is off-screen to the left, so the part
  does not start at its origin.
* `screenpart_Menu` builds its frame in a Python applet, with coordinates in the code.
* `screenpart_RcPanel`: hidden arrows at -100,-100.
