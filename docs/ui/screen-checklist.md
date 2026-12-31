# Screen checklist

Every frame of the "Flows" page (id `vHPPx`) in `docs/ui/hoopshelf.pen`, with the route and state that shows it in the app. Tick a frame off after comparing the running app with a screenshot of the frame taken through the pencil MCP (`Export([id], "png", …)` or `TakeScreenshot`). Compare spacing, type and color; the standing rulings in the ledger win where a frame disagrees with them (previews are never cropped, and others).

Seed data: the e2e fixture `seedLibrary` (five patterns, ids 1 to 5) with the preferred format EXP. Widths: phone 390, tablet 834, laptop 1440.

## 1 · Empty library (first run) `XqrhA`

- [x] `SmpyK` Empty: Laptop · `/` with no patterns, laptop
- [x] `DHd1C` Empty: Tablet · `/` with no patterns, tablet
- [x] `LSny6` Empty: Phone · `/` with no patterns, phone

## 2 · Upload a ZIP on the laptop `Rwoi5`

- [ ] `c7mSXe` Upload 1: Dragging a ZIP over the window · `/`, laptop, a ZIP dragged over the window (not compared in 11.1: a drag cannot be captured headless; compared in Task 5.6)
- [ ] `fpsR5` Upload 2: Progress while browsing · `/`, laptop, an upload running (corner panel) (not compared in 11.1: the running state is too short to capture; compared in Task 5.6)
- [x] `yTSB5` Upload 3: Ready to review · `/`, laptop, an upload finished (corner panel)
- [x] `sbtQ7` Upload 3b: Ready, AI still working · `/`, laptop, an upload finished while its AI suggestions are on their way
- [x] `OmiOu` Upload 3c: Ready, AI still working, steps shown · the same, "Show steps" chosen
- [x] `np4UC` Upload 4: Several ZIPs, running · `/`, laptop, several ZIPs uploading, list closed
- [x] `l2npBd` Upload 4b: Several ZIPs, list shown · the same, "Show all ZIPs" chosen
- [x] `R2yK5` Upload 4c: Several ZIPs, finished · `/`, laptop, one of them a duplicate, one damaged
- [x] `h0Avj` Upload 4d: Several ZIPs, finished, AI still working · `/`, laptop, all new, AI suggestions on their way
- [x] `dRHAD` Upload 4e: Several ZIPs, nothing new · `/`, laptop, only duplicates and failures
- [x] `k73JQW` Upload 4f: Several ZIPs, tablet · `/`, tablet, list shown

## 3 · Review a new pattern `PhNaW`

- [x] `ug1sW` Review: Laptop (no AI) · `/patterns/{id}/review`, laptop, AI off
- [ ] `xy4TI` Review: Laptop (AI suggestions on) · `/patterns/{id}/review`, laptop, AI on with pending suggestions (not compared in 11.1: needs a running AI service; compared in the M10 frame pass (0d35a30))
- [x] `naWwD` Review: Tablet · `/patterns/{id}/review`, tablet
- [x] `x5UDil` Review: Phone (details) · `/patterns/{id}/review`, phone, top of the page
- [x] `cSbGW` Title hints · `/patterns/{id}/review`, all widths, a title from a PDF heading, the folder or the ZIP name
- [ ] `qBuTE` Review: Phone (designs, file menu) · `/patterns/{id}/review`, phone, ⋯ of a file opened (not compared in 11.1: menu state; compared in Task 6.6)
- [x] `fXigW` Review: Laptop (26 designs) · `/patterns/3/edit` or the review of a large set, laptop
- [ ] `eDGRi` Review: Phone (26 designs) · review of a large set, phone, "Needs a look" filter (not compared in 11.1: filter state; compared in Task 6.6)
- [ ] `a7yxlH` Review: Phone (26 designs, move file) · the same, file sheet open (not compared in 11.1: sheet state; compared in Task 6.6)

## 4 · Duplicate upload `mz35L`

- [x] `ASnpu` Duplicate (a): Same ZIP already in library · `/`, laptop, the same ZIP uploaded again
- [x] `B6DQt` Duplicate (b): Some files match another pattern · `/patterns/{id}/review`, laptop, files identical to another pattern
- [x] `PSZEg` Duplicate (a): Phone · `/upload`, phone, the same ZIP uploaded again
- [x] `AAaOV` Duplicate (b): Phone · `/patterns/{id}/review`, phone, files identical to another pattern

## 5 · Upload on the phone `C4W3J`

- [x] `NoDm3` Phone 1: Tap Upload · `/upload`, phone, nothing chosen yet
- [ ] `ZQi89` Phone 2: System file picker · the browser's own picker, not drawn by the app (the browser's own picker, not drawn by the app)
- [ ] `puZdD` Phone 3: Progress · `/upload`, phone, an upload running (not compared in 11.1: the running state is too short to capture; compared in Task 5.7)
- [x] `Tgx3a` Phone 4: Ready: review now or later · `/upload`, phone, an upload finished
- [x] `cMPd4` Phone 4b: Ready, AI still working · `/upload`, phone, an upload finished while its AI suggestions are on their way
- [x] `BmKer` Phone 4c: Ready, AI still working, steps shown · the same, "Show steps" chosen
- [x] `qq9hN` Phone 5: Several ZIPs, running · `/upload`, phone, several ZIPs uploading
- [x] `U0kst` Phone 5b: Several ZIPs, finished · `/upload`, phone, one of them a duplicate, one damaged
- [x] `HzEp9` Phone 5c: Several ZIPs, nothing new · `/upload`, phone, only duplicates and failures

## 6 · Browse and find `HhDtl`

- [x] `z8Rd9` Library: Laptop · `/`, laptop
- [x] `ortH3` Search Results: Laptop, list · `/?q=leaf`, laptop
- [x] `D1V5p` Library: Tablet · `/`, tablet
- [x] `eZuMm` Library: Phone · `/`, phone
- [x] `N3riA` Search Results: Phone, list · `/?q=stickvlies`, phone

## 7 · Pattern detail · 8 · Get the files onto the machine `vTLPJ`

- [x] `I89Am` Detail: Laptop (Autumn Leaves Set) · `/patterns/1`, laptop
- [x] `f93iuA` Detail: Laptop (School Alphabet, 26 designs) · `/patterns/3`, laptop
- [x] `P2eOo` Detail: Tablet · `/patterns/1`, tablet
- [x] `J2bdHm` Detail: Phone · `/patterns/1`, phone
- [x] `wbgNA` Detail: Phone (Instructions tab) · `/patterns/1`, phone, "Instructions" chosen
- [x] `NgLKB` Delete: Laptop dialog · `/patterns/{id}`, laptop, "Delete" chosen
- [x] `C6iCjx` Delete: Phone sheet · `/patterns/{id}`, phone, "Delete" chosen from ⋯

## 9 · Settings `Q8khLj`

- [x] `dpivw` Settings: Laptop · `/settings`, laptop
- [x] `u4vUO` Settings: Phone · `/settings`, phone
- [x] `fST2X` Settings: Phone (update available) · `/settings`, phone, a newer release published
- [x] `zHB8b` Settings: Phone: About · `/settings/about`, phone
- [x] `xaM1J` Settings: Tablet · `/settings`, tablet
- [x] `k5ISlq` Settings: Laptop (delete category) · `/settings`, laptop, "Delete" of a category chosen
- [x] `aif9x` Settings: Phone: Categories · `/settings/categories`, phone, some default categories missing
- [x] `Tzy2Z` Settings: Phone: Categories (all defaults present) · `/settings/categories`, phone, a new library
- [x] `KTGqo` Settings: Phone: Categories (empty) · `/settings/categories`, phone, every category deleted
- [x] `DpfXU` Settings: Laptop (adding default categories) · `/settings`, laptop, while the default categories are added
- [x] `sZ4fM` Settings: Laptop (default categories added) · `/settings`, laptop, right after they were added
- [x] `zrObt` Settings: Laptop: Open-source libraries · `/settings/licenses`, laptop
- [x] `PTFaK` Settings: Laptop: License text · `/settings/licenses/{id}`, laptop
- [x] `dh0x5` Settings: Tablet: Open-source libraries · `/settings/licenses`, tablet
- [x] `h6KAKk` Settings: Tablet: License text · `/settings/licenses/{id}`, tablet
- [x] `bMNKZ` Settings: Phone: Open-source libraries · `/settings/licenses`, phone
- [x] `xcW0m` Settings: Phone: License text · `/settings/licenses/{id}`, phone
- [x] `Z2Jbc`, `ZZ6x6`, `e3l4K` Tags · `/settings/tags`, laptop, tablet and phone, more than 10 tags
- [x] `d6UpA`, `boCfW`, `sjHaK` Tags (filter) · the same, with and without a match
- [x] `UVuYT`, `fOIuC`, `mRthi` Tags (few, none) · the same, up to 10 tags and none
- [x] `D82F9`, `Wxp2p`, `D86Kc`, `aKaVj`, `mX2AQ` Tags (renaming) · the same, in the row on laptop and tablet, in a sheet on the phone, also to a name that exists
- [x] `yAkrN`, `vGzRp` Tags (delete) · the same, "Delete" of a tag chosen
- [ ] `cm94g` Settings: Phone (rename category) · `/settings/categories`, phone, rename sheet open (not compared in 11.1: sheet state; compared in Task 9.3)
- [ ] `g4QSO` Settings: Phone (delete category) · `/settings/categories`, phone, delete sheet open (not compared in 11.1: sheet state; compared in Task 9.3)

## 10 · Sign in `e9sCLd`

- [x] `t6hEyb` Sign in: Laptop · `/sign-in`, laptop, password set
- [x] `XIrII` Sign in: Tablet · `/sign-in`, tablet
- [x] `f4JImg` Sign in: Phone (wrong password) · `/sign-in`, phone, after a wrong password

## 11 · Split and merge `J4oxi`

- [x] `dgd12` Split 1: The question on the review · `/patterns/{id}/review`, laptop, a new ZIP with several motifs
- [x] `jjOeL` Split 2 · the same, "Split…" chosen, one pattern per motif
- [x] `HVIcS` Split 3 · the same, "Take out some designs" chosen
- [x] `a0zIMU` Split 4: 27 designs · `/patterns/3/edit`, laptop, "Split…" chosen in a set without sizes
- [x] `q54cO` Split 5 · `/to-review`, laptop, right after a split
- [x] `JfbZs` Split 6 · `/patterns/{id}`, laptop, "Delete" of a pattern whose ZIP others use
- [x] `nUYF8` Split 7 · `/`, laptop, a ZIP uploaded again after its set was split
- [x] `ZCXSv`, `u7o7O` Split 8: Tablet · question and dialog, tablet
- [x] `q8b193`, `kWwAD`, `pahVV`, `G2MGd` Split 9 to 12: Phone · question, dialog, taking out designs, ⋯ sheet
- [x] `M94804`, `BOxYY` Merge: Selecting · `/` and `/?view=list`, laptop, "Select" chosen
- [x] `yTVjM` Merge: Dialog · the same, "Merge…" chosen
- [x] `yrOvr` Merge: Original ZIPs · `/patterns/{id}` of a merged set, laptop, "Original ZIPs" open
- [x] `ry8SO` Merge: Tablet · `/`, tablet, "Select" chosen
- [x] `NBWt0`, `gVacA`, `lyAfd` Merge: Phone · selecting, dialog, ⋯ sheet of a merged set
- [x] `pNn2A`, `gbJ1X` Split: Per original ZIP · `/patterns/{id}/edit` of a merged set, "Split…" chosen, laptop and phone
- [x] `TGWvx`, `zMlFA` Merge: Search, picks not shown · `/?q=…` with patterns picked before the search, laptop and phone
- [x] `FFnd5` Texts and states: the hints above the buttons while no design or every design is ticked
- [x] `FFnd5` Component states and texts

## 12 · BERNINA companion files `A6Xxl`

- [x] `lYYDD` Pattern page · `/patterns/{id}`, laptop, right after the download of an EXP with an INF and a BMP
- [x] `o4D6W` File menu · `/patterns/{id}/edit`, laptop, ⋯ of an EXP with companions
- [x] `uV9Rr` Delete, two companions · the same, "Delete file" chosen
- [ ] `Id4RI`, `ubhNy` Delete, no companion and one companion · the same dialog with the other two texts (texts compared, no screenshot)
- [x] `M622pj` Open design · `/patterns/{id}/edit`, phone
- [x] `ShaMS` File sheet · the same, ⋯ of an EXP with companions
- [x] `jp1Nh` Delete, two companions · the same, "Delete file" chosen
- [ ] `s9FWmy`, `VuIgY` Delete, no companion and one companion · the same sheet with the other two texts (texts compared, no screenshot)
- [x] `ajQIi` Pattern page · `/patterns/{id}`, phone, right after the download of an EXP with companions

## 13 · Many formats and instructions per design `nh007`

- [x] `pL60T` 26 letters in 10 formats · `/patterns/{id}/edit`, laptop, one design open, one being renamed
- [x] `del1j` Menu of an instruction chip and move picker · the same
- [x] `hSgBR` Small set, menu of an instruction · `/patterns/{id}/edit`, laptop
- [x] `b9F1U` Compact list next to "My notes" · `/patterns/{id}`, laptop, three general instructions
- [x] `CAIlf` Tile menu · `/patterns/{id}`, laptop, a large set with an instruction per design
- [x] `lTv7Z` Section with 1, 2, 3 and no instructions, and without other files · `/patterns/{id}/edit`, laptop
- [x] `IA1q0` Row with German texts · the same as `XUbtE`, with a long name
- [x] `XUbtE` The same set as `pL60T` · `/patterns/{id}/edit`, tablet
- [x] `p4CDDo` Instructions tab · `/patterns/{id}`, phone, "Instructions" chosen
- [x] `wZqQt` Compact list · `/patterns/{id}/edit`, phone, three general instructions
- [x] `McTNZ` No instructions left, no other files · the same
- [x] `L22KM` Sheet of an instruction · `/patterns/{id}/edit`, phone, ⋯ of an instruction in a design
- [x] `Y0lsq4` Move sheet · the same, "Move to design…" and "Whole pattern" chosen

## 14 · Library with saved patterns only

- [x] `z8Rd9`, `D1V5p`, `eZuMm` Library · `/`, laptop, tablet and phone
- [x] `T8cBU`, `d1n2q`, `oHhO3` To review · `/to-review`, laptop, tablet and phone
- [x] `TJJrA`, `yXQrY`, `HGAum` Only patterns to review · `/` with no saved pattern and one or more to review
- [x] `u9Xwh`, `H8n7xm`, `QuZA1` Matches under To review · `/?q=…` that also finds patterns to review
- [x] `O250Ok`, `dpN1P`, `EKsiT` No patterns found · `/?q=…` that only finds patterns to review
- [x] `PvyZs`, `FzEk4`, `tuwEE` Row states · `/?view=list`, laptop, tablet and phone
- [x] `pXrLy` Formats on a card · `/`, with and without the preferred format

## 15 · Photos and files of a pattern `f93D9X`

- [x] `L2F0cy`, `IhqCQ` Photos and files · `/patterns/{id}/edit`, laptop, with added photos and files, English and German
- [x] `cZC1o`, `K8fN6` Photo menu · the same, ⋯ of a photo from the ZIP and of an added one
- [x] `AZayG` Hidden photos · the same, "Hidden photos" open
- [x] `lYaQw` Uploading and failed · the same, while photos and files are on their way
- [x] `QubQ3` File menu · the same, ⋯ of an added file
- [x] `CFTiu`, `Ir0kp` Rename · the same, "Rename…" chosen, and a name that is taken
- [x] `METWj`, `kyRfW` Delete · the same, "Delete photo" and "Delete file" of something added
- [x] `ucSbG` No photos, no instructions · the same, a pattern without either
- [x] `WhIB2` Tablet · `/patterns/{id}/edit`, tablet
- [x] `EdI7O`, `XzJMh`, `K9fmcB`, `I1pQ1C` Phone · the strip in English and German, the sheet of a photo, hidden photos
- [x] `k8xeHS`, `H72Zq`, `uqC71` Phone · uploading, renaming and deleting a file

## Kept differences

Differences the app keeps on purpose, so a walk does not report them again:

- Previews and photos are never cropped; frames that draw a cropped fill show the whole image on the frame background.
- The "To review" count pill uses dark text on a light background for AA contrast instead of white on orange.
- Pattern pages on the phone have no tab bar; the download block sits in the sticky bar at the bottom (`J2bdHm`, `wbgNA`).
- File rows are 44 px high for touch instead of 40 px.
- A delete sheet on the phone has a red confirm button, as the dialog does.
- The phone upload screen is a page with the tab bar instead of a sheet over the library (`NoDm3`, `Tgx3a`); the phone duplicate notice is inline instead of a sheet (`PSZEg`).
- A design can carry a comment ("Add comment"), which the frames do not draw.
- Corner panels sit 24 px from the bottom right; the frames place them at different heights.
- Inputs use 16 px text, monospace fields included (the frames draw 13 px), so iOS does not zoom on focus.
- The Grid and List buttons are 44 px high below 1200 px for touch.
- The thumbnail row on the tablet detail page has a 14 px gap.
- Success text uses `accent-ink` instead of the frames' green, for AA contrast.
- The switch off-track uses `text-muted` instead of the frames' lighter grey, for contrast.
- Images whose control already carries the pattern's name have `alt=""`, so a screen reader does not read the name twice.
- A split or merge that fails says why in a banner inside its dialog, because a toast would sit behind it.
- The delete prompt has its own wording for a pattern with several original ZIPs and for ZIPs that other patterns use.
- The edit page on the phone has a ⋯ button once a pattern has two or more designs.
- The note where a title comes from is left out on the review page once the pattern has another title, as after a split by original ZIP, which brings back the title from before the merge.
- On the phone, the chip row of the library also holds the switch between grid and list, at its end.
- A search that finds nothing in the library says "2 matches under To review" without the "more" of the frames (`O250Ok`, `dpN1P`, `EKsiT`).
- Every file row on the phone is 44 px high; `M622pj` spaces the rows without companions wider.
- The files behind an open file sheet are not highlighted (`ShaMS`, `L22KM`).
- The rows of a large set run from left to right, not down the columns (`pL60T`, `XUbtE`).
- `DpfXU` draws the settings without the Tags card; the app always shows it.
- The tile that opens the rest of the gallery says "+4 images", because photos can be among them; the frames say "previews".
- Setting a cover does not move it to the front of the gallery on the edit page: photos from the ZIP come first, then added ones, then stitch previews.
- The cover on the phone has no "Cover · Photo from ZIP" label on it (`EdI7O`).
- The buttons of a tag being renamed are 44 px high on the tablet, those of a category 36 px.
