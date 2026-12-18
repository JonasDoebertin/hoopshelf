# Hoopshelf UI: design system and user flows

If you can read the repository, the full product design is in `docs/superpowers/specs/2026-12-18-hoopshelf-design.md` (German). This prompt covers everything you need for the UI.

## What you are designing

Hoopshelf is a self-hosted web app for a personal library of machine embroidery patterns. It runs in a Docker container on a home NAS, and other people will self-host it too.

The main user is a hobby embroiderer, not a technical person. She buys and downloads embroidery patterns from many online shops. Every pattern arrives as a ZIP file with cryptic file names and the same design in 5 to 10 machine formats (EXP, PES, JEF, DST, VP3 and others). Some come with a PDF or Word instruction, some with a preview image, some with neither. Today these ZIPs sit unpacked in one messy folder.

Hoopshelf replaces that folder. She uploads a ZIP. The app unpacks it, sorts what is inside, draws stitch previews from the embroidery files, suggests a title and adds the pattern to a calm, visual library. Success means she finds a pattern quickly, sees what it looks like and downloads the file for her machine in one or two clicks.

She uses a MacBook most of the time. There she downloads embroidery files and copies them to a USB stick for her machine. She also uploads new patterns from her smartphone right after buying them. A tablet should work as well.

## Design direction

- Modern and calm, with generous whitespace. Light mode only, no dark mode.
- Some color, used with intent: one confident accent color for primary actions and highlights, a soft secondary tint for surfaces and status, warm neutrals for the rest. The pattern photos and stitch previews bring most of the color, so the interface frames them instead of competing with them.
- No frills: no heavy gradients, glassmorphism, decorative illustrations or ornamental animation. Subtle shadows, rounded corners and motion that gives feedback are fine.
- Friendly, highly readable typography. The library is a visual catalogue, so images come first.
- Responsive: design every screen for phone (390 px), tablet (834 px portrait) and laptop (1440 px). On the phone, uploading and reviewing must work fully. Do not squeeze the laptop layout onto the phone.
- Touch targets of at least 44 px on phone and tablet. Text contrast of at least WCAG AA.
- UI copy in English. German is the first translation and runs about 30% longer, so leave room in buttons, labels and navigation.
- The app must feel instant and never do a full page load. Show skeletons or inline progress instead of blank screens.

## Step 1: build the design system first

Before any screen, create a component library page with the design tokens and every recurring component. Build screens only from these components, and add to the library when a screen needs something new. Name components clearly, because they will become Svelte components later.

Tokens: color palette (accent, secondary, neutrals, success, warning, danger, info), type scale, spacing scale, radii, shadows, breakpoints.

Components, at least:

- App shell: top bar with logo, search and an Upload button. Navigation for Library, To review and Settings, with a compact version on the phone.
- Buttons: primary, secondary, ghost, danger and icon button, in sizes, with a loading state.
- Form fields: text input, textarea, search field, password field, select, a combobox that creates a new option inline ("Create category 'Christmas'"), a tag input with autocomplete and removable chips, and a monospace textarea for JSON.
- Pattern card for the grid: cover image, title, category, number of designs, a marker that shows whether the preferred format (for example EXP) is included, and the "To review" status.
- Pattern row for the list view, with the same information.
- Design item, one motif inside a pattern: stitch preview, name, size in cm, stitch count, number of colors, a comment and its files.
- Format pill and file row with a download action. The preferred format is highlighted and listed first.
- Image gallery with thumbnails and a "Set as cover" action. Stitch previews and photos from the ZIP sit side by side, and each is labeled as one or the other.
- Upload dropzone for the laptop and an upload button with file picker for the phone.
- Progress indicator with named steps: Uploading, Unpacking, Reading designs, Drawing previews, Getting AI suggestions (the last only when AI is set up).
- Suggestion field: a suggested value with Accept and Dismiss actions.
- Badges and chips for category, tag, format and status.
- Banners for info, warning, error and success. Toasts.
- Dialog for confirmations, shown as a bottom sheet on the phone.
- Action menu, for example "Move to design...", "Move to other files", "Delete file".
- Filter bar: category filter, tag filter, sort and a grid/list switch.
- Empty states and skeleton loaders.
- Document preview frame for PDF instructions.

## Step 2: design these user flows

Show each flow as a sequence of screens. Show the key screens on phone, tablet and laptop. Use the sample data below.

1. Empty library (first run). A welcoming empty state whose main action is uploading the first pattern.

2. Upload a ZIP on the laptop. She drags a ZIP onto the window or the dropzone, and the progress indicator walks through the steps. A set with 26 designs takes a few seconds. Show that progress without blocking the rest of the app. When it is done, she lands on the review screen.

3. Review a new pattern. This is the heart of the app. She sees and can change:
   - the title, prefilled with a suggestion cleaned up from the ZIP name or the PDF heading;
   - the cover image, chosen from the images in the ZIP and the stitch previews (by default the first image from the ZIP, or a stitch preview if there is none);
   - the category: exactly one, picked from an alphabetical list or created right there;
   - tags: free text, with autocomplete from existing tags;
   - notes: free text for her own instructions;
   - the detected designs, each with stitch preview, size, stitch count, colors and its files grouped by format. She can rename a design, move a file to another design, move files between a design and "Other files", and delete a file;
   - instructions (PDF, Word) and other files.

   She saves or discards the upload. If she leaves without saving, the pattern stays in the library, marked "To review".

   When an AI service is set up, the suggested title, category and tags appear as suggestions that she accepts or dismisses one by one. Without AI, which is the default, the screen must still look complete, with no empty AI slots.

4. Duplicate upload. (a) She uploads a ZIP that is already in the library: a clear notice links to the existing pattern, and nothing new is created. (b) Some embroidery files match those of an existing pattern: a warning, and she can continue anyway.

5. Upload on the phone. She has just bought a pattern on her phone. She opens Hoopshelf, taps Upload, picks the ZIP in the file picker and watches the progress. Then she either reviews it right away on the phone or leaves it for later.

6. Browse and find. The library shows a grid of cover images (the default) or a list. Search covers titles, notes, comments, tags, categories, design names and the text of PDF instructions. She can filter by category and tags, sort by date added or title, and quickly see everything marked "To review". Each card shows whether her preferred format is included.

7. Pattern detail. Cover and gallery, title, category, tags, notes and instructions (a PDF opens in the browser, a Word file downloads). Then the designs, each with preview, details, comment and files, preferred format first. A set with 26 designs, such as an alphabet, must stay easy to scan. Actions: edit, download the original ZIP, delete with confirmation.

8. Get the files onto the machine (laptop). This is the most frequent task. On the pattern detail, one obvious action downloads all designs in the preferred format as one ZIP ("Download all as EXP"). Every single file can also be downloaded on its own. She then copies the files to a USB stick.

9. Settings.
   - Preferred format: EXP, PES, JEF, DST, VP3, HUS and others.
   - Categories: an alphabetical list where she can rename and delete.
   - Optional password. If it is set through the Docker environment, the field is locked and shows a short note saying so.
   - AI suggestions: endpoint URL, API key, extra request parameters as JSON and a "Test connection" button. Off by default, with a short note that the app works fully offline without it.
   - Language: English or German.

10. Sign in. Only shown when a password is set: a simple, friendly screen with a single password field.

## Sample data

Use realistic content, including the messy file names the app has to deal with:

- "Autumn Leaves Set": 6 designs, each in EXP, PES, JEF and DST, in 10x10 cm and 13x18 cm, with a PDF instruction and one product photo.
- "School Alphabet": 26 letters, each in EXP, PES and VP3, with one sample image of a stitched word.
- "Fox in the Woods": 1 design with files named "FX_0423_4x4.exp" and "FX_0423_4x4.pes" and no image, so the stitch preview is the cover.
- "Christmas Gnome": 2 designs with a Word instruction "Anleitung.docx", marked "To review".
- Categories such as Animals, Christmas, Fonts, Kids and Seasons. Tags such as baby, gift, towel and in-the-hoop.
- Design details such as "10.0 x 9.6 cm, 12,431 stitches, 5 colors".

## Out of scope

No dark mode, no user accounts or profiles, no uploading several ZIPs at once, no editing of embroidery files, no sharing or social features.
