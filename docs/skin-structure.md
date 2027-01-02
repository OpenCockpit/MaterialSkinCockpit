# Skin structure

How the sources in `src/skin/default/` are put together. They are Mosaic files (`.yml`), which `ymlcompile` of SkinMosaic turns
into the `skin.xml` of the release; the language (frames, `center`, `origin: "screen"`, tables, `$screen_center`) is described in the
SkinMosaic wiki, page "Mosaic Compiler". Files that are not found here come from `Common/src/skin/default`; a file of the same name
here replaces the one of Common.

## Layers

```
skin.yml                            lists the screens (and the files with the colors, fonts, sizes, defaults)
 └ screen_X.yml                     one screen: its name and title, a frame and the body it hands in as content
    ├ screenpart_ScreenLarge        a frame: a window of a size class and the rectangle of its body
    │  └ screenpart_Window          the window
    │     ├ screenpart_WindowBase   the canvas: the outer panel and the surface of the body
    │     ├ screenpart_WindowHeader the title, the clock, the logo
    │     └ screenpart_WindowFooter the key bar
    └ screenpart_XBody              the content, placed by the frame
       └ screenpart_SplitBody       only a body of two parts: screenpart_XBodyLeft and screenpart_XBodyRight
```

* **Frames** of Common: `screenpart_ScreenSmall`, `ScreenMedium`, `ScreenLarge`, `ScreenFull`, `ScreenWizard`. Frames of this skin:
  `ScreenTransparent` (see below), `ConfigScreen` (a list of settings with its description, footnote and pager), and `ScreenLargeConfig`
  and `ScreenSmallConfig` (the normal frame and the marker of the keyboard help, for a list of settings with a body of its own). The sizes
  come from `frames.yml` (`window_medium_width`, `window_medium_body_x`, `window_medium_body_width`, ...).
* A frame centers its window (`position: "center"`), and everything else in the screen is positioned
  **relative to the window**. The offset of a window is never written into a screen; the lint
  (`tools/lint_frame_offsets.py`) fails if one is.
* Things that really belong to the screen, not the frame, say `origin: "screen"`.
* **Parts** (`screenpart_*`) sit at their own origin: the top-left of their content is 0,0 and
  the includer's `position` carries the offset. A part that is given a `size` can use
  `$width`/`$height`; other attributes on the include become variables (`clock_font`, ...).
  **A body (`screenpart_*Body*`) declares its size as a parameter** (`- param: {name: "size"}`, which gives `$size`, `$width` and
  `$height`); the compiler warns about an attribute the body does not declare. What a body lays out starts at 0,0 of that box and covers it.
  A body that a frame places gets the whole body rectangle of the frame: the frame (`screenpart_Screen*`) has no margin and the
  screen file none to hand in. A body whose content is not meant to fill the rectangle (a margin, a block that floats in the window)
  is a table of one row and one column with the `position` and the size it needs (`position: "16,121"`, `width: "$width-16"`,
  `height: "$height-121"`), or a table with that `position` and size that holds the layout itself. `$width`/`$height` are the whole
  rectangle also inside such a table; the elements in its cells take the size of their cell (`100%`, `100%-77`).
  A body is designed so that no small adjustment is needed: a text is vertically centred (`valign: "center"`) in a row as high as
  the line it needs, so the space between two lines is the height of a row (or the `spacing` of the table), never an offset of a few
  pixels (a single digit `position`, a `100%-4`) on the element. An element that is smaller than its cell (an icon, a label of a fixed
  height) is placed by the `halign` / `valign` of the cell (`left`/`center`/`right`, `top`/`center`/`bottom`), not by a `position`.
  A part used by several screens is named for what it is (`screenpart_ConfigScreen`, `screenpart_MenuListBody`, `screenpart_ButtonSetupBody`),
  the one of a single screen for the screen. Two screens with the same content share one body; there is no copy of it for each.
* **Every screen has the same structure**: the screen file (`screen_<name>.yml`) only includes - the frame and the content,
  never another screen file - and the content is in a `screenpart_*Body*` part with a table, also if that has one row and one column. Elements a screen
  shows besides the body of its frame are in `screenpart_<name>OverlayBody`. Exceptions: the menus built by an applet
  (`screenpart_Menu`), the message boxes, whose window gets its size from an applet (`screenpart_MessageBoxPopup`), and the screens without
  content (`PVRState`, `RadioInfoBar`, `SubtitleDisplay`).
* **Every screen has a file of its own** (`screen_<name>.yml`), also the ones that differ only in name, title and body: it
  includes the shared frame and hands the body in as `content`. So `yml2svg` can draw each of them.
* **Which name a screen is asked for by** is not always the one of its class: look for `skinName` in enigma2 and in the plugins, and also
  in the files this plugin puts in the place of enigma2's (`src/Screens`, `src/Components`). `PowerTimerEditList`, for one, is only asked
  for by `src/Screens/PowerTimerEdit.py`; enigma2's own class asks for `TimerEditList`.
* **The frame "transparent"** (`screenpart_ScreenTransparent` / `screenpart_WindowTransparent`, sizes `window_transparent_*` in
  `card_globals.yml`) is the Full frame without a surface, for a screen over the live picture: the window is as large as the screen,
  draws no canvas, and its header (title, clock) and footer (key bar) sit directly on the fades of the picture
  (`screenpart_CardsFade`), at the margins of the card screens (`cards_*`). `topbar=` names another header than
  `screenpart_CardsTopBar` (the channel selection has only the clock, `screenpart_CardsTopBarClock`). The body is handed in as `content=` like with the
  other frames; what the screen shows besides it is in a `screenpart_<name>OverlayBody` at the origin of the screen. The channel
  selection as cards (`ChannelSelectionCards`) and the main menu as cards (`MenuHorizontal_mainmenu`) are its screens.
* Positions that follow the screen size use `$screen_width`, `$screen_height` and
  `$screen_center`; in a cell of a table `100%`, `$cwidth` and `$cheight` are the size of the cell.

## Checks

* `tools/lint_frame_offsets.py` - no pasted frame offsets.
* `tools/unused_sources.py` - source files nothing reaches from `skin.yml` (`--delete` removes them).
* `tools/skinlint.py` - the rules that keep the screens uniform; the exceptions, with the reason, are in `tools/skinlint.allow`.
* A refactor is verified by compiling before and after (`ymlcompile`) and comparing the
  result; it should be identical.

## Selection, menu icons and fonts

* **The selected entry of a list is the inverse selection of Google TV:** a light grey
  (`md_inverse_surface`) with dark blue text (`md_inverse_on_surface`), in `windowstyle_0.yml` and, for the lists
  of the plugins, `$backgroundColorSelected` / `$foregroundColorSelected`. Its corners are `$radius_item` (12).
  A list that sets its own selected colours (`*Selected` attributes, `color_sel`) must use the `md_inverse_*`
  roles too: a light accent such as `md_primary` is hardly visible on the grey. The grid EPG is the exception: in its
  "Graphics" mode, the default, a cell is a stretched tile (`epg/SelectedEvent.png` and the others in `epg/`), and the
  `Entry*Color*` attributes of the skin only apply to its "Text" mode; `tools/gen_icons.py` draws the tiles of the
  focused cell in the colour of the selection (the text colour still comes from the attribute).
* **Settings screens (a list of options to change) all use the Large frame.** A screen that is just the list
  with its description and footnote includes only `screenpart_ConfigScreen` (its file has a name,
  and a title where it has one). One with more content of its own (a status text, an info panel) has its own
  body in `screenpart_ScreenLargeConfig`, with the description, the footnote and the pager in the rows
  `screenpart_ConfigScreenBody` has for them. Popups, wizards and the lists of managed items (users, mounts) are not settings screens and keep
  their own size.
* **Menu icons** are Material Symbols, generated by `tools/gen_menu_icons.py` (the table of which
  symbol draws which file is in the script). Each comes twice: `<name>.svg`, outlined, and
  `<name>_selected.svg`, filled and in the dark colour of the pill. `screenpart_Menu` swaps in the
  filled one for the selected row (it is not named in `menuicons.yml`; it is found next to the
  outlined one). Brand icons (`e2_emby_menu.png`, ...) have no filled variant and stay as they are.
* **The menus as a grid:** `screenpart_MenuGridBody` (screen `MenuHorizontal`, a `ScreenLarge` like the plugin
  list): 3 rows of 7 tiles (238 x 190, as in the plugin list), the description of the selected entry and the pager under them. `Screens/Menu.py` uses it
  for the main menu and every sub menu when the setting *Menu style* (System > User interface, stored in
  `config.usage.menu_style`) is *Horizontal*. With *Standard* the list (`Menu`, `screenpart_Menu`) is
  used for all of them: enigma2 asks for `menu_<id>` first, and this skin has none of its own. The plugin sets it to *Horizontal* when the skin is selected and puts it back to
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

* `screenpart_Menu` builds its frame in a Python applet, with coordinates in the code.
