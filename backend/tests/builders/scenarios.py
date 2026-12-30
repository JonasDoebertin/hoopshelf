from pathlib import Path

from tests.builders.documents import docx_bytes, pdf_bytes
from tests.builders.embroidery import embroidery_bytes
from tests.builders.images import jpeg_bytes, solid_image_bytes
from tests.builders.zips import ZipBuilder

_AUTUMN_DESIGNS = [
    f"HB_{motif}_{size}" for motif in ("eiche", "ahorn", "eichel") for size in (100, 130)
]
_AUTUMN_FORMATS = ("exp", "pes", "jef", "dst")


def _herbst_design_bytes(design: str, fmt: str) -> bytes:
    """Bytes of a design of the HB shop, the same in every archive that carries it."""
    size = float(design.rsplit("_", 1)[1])
    return embroidery_bytes(fmt, width_mm=size, height_mm=size, stitches=400, colors=3, seed=design)


def autumn_leaves_zip(path: Path) -> Path:
    archive = ZipBuilder()
    for design in _AUTUMN_DESIGNS:
        for fmt in _AUTUMN_FORMATS:
            archive.add(f"{design}.{fmt}", _herbst_design_bytes(design, fmt))
    archive.add(
        "Herbst_Anleitung.pdf",
        pdf_bytes(
            [
                ("Herbstblätter – Autumn Leaves Set", 24),
                ("Stickanleitung und Garnfarben", 11),
                ("Material: Leinen, Stickvlies", 11),
            ],
            title="Herbstblätter",
        ),
    )
    archive.add("Herbst_Vorschau.jpg", jpeg_bytes(800, 600))
    archive.add("Lizenz_Nutzungsbedingungen.txt", "Nur für den privaten Gebrauch.\n".encode())
    archive.add("__MACOSX/._HB_eiche_100.exp", b"\x00\x05\x16\x07")
    archive.add(".DS_Store", b"\x00\x00\x00\x01Bud1")
    return archive.build(path)


def herbst_basics_zip(path: Path) -> Path:
    archive = ZipBuilder()
    for fmt in _AUTUMN_FORMATS:
        archive.add(f"HB_eiche_100.{fmt}", _herbst_design_bytes("HB_eiche_100", fmt))
    for fmt in ("exp", "pes"):
        archive.add(f"HB_linde_100.{fmt}", _herbst_design_bytes("HB_linde_100", fmt))
    return archive.build(path)


def school_alphabet_zip(path: Path, misnamed_o: bool = True) -> Path:
    archive = ZipBuilder()
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        for fmt in ("exp", "pes", "vp3"):
            name = f"Schul_ABC_{letter}.{fmt}"
            if misnamed_o and letter == "O" and fmt == "pes":
                name = "ABC_O.pes"
            archive.add(
                name, embroidery_bytes(fmt, width_mm=60, height_mm=60, stitches=300, seed=letter)
            )
    archive.add("Schulalphabet_Vorschau.jpg", jpeg_bytes(800, 600))
    archive.add("Lizenz.txt", b"Private use only.\n")
    archive.add("Lies_mich.txt", b"Alphabet applique set.\n")
    return archive.build(path)


def fox_zip(path: Path) -> Path:
    archive = ZipBuilder()
    for fmt in ("exp", "pes"):
        archive.add(
            f"FX_0423_4x4.{fmt}", embroidery_bytes(fmt, width_mm=100, height_mm=100, seed="FX_0423")
        )
    return archive.build(path)


def bernina_zip(path: Path) -> Path:
    """Two designs with the companions of their EXP files, and a photo and an INF of their own."""
    archive = ZipBuilder()
    for name in ("Fox", "Owl"):
        for fmt in ("exp", "pes"):
            archive.add(f"{name}.{fmt}", embroidery_bytes(fmt, stitches=300, seed=name))
        archive.add(f"{name}.inf", f"thread colors of {name}".encode())
        archive.add(f"{name}.bmp", solid_image_bytes(100, 100, fmt="BMP"))
    archive.add("Fox.art80", b"BERNINA software 8")
    archive.add("Preview.bmp", solid_image_bytes(400, 300, fmt="BMP"))
    archive.add("Shop.inf", b"another INF")
    return archive.build(path)


def fruit_minis_zip(path: Path) -> Path:
    """Two designs with a PDF each, one found by its folder and one by its name, and a general one."""
    archive = ZipBuilder()
    for name in ("Apple", "Pear"):
        for fmt in ("exp", "pes"):
            archive.add(f"{name}/{name}.{fmt}", embroidery_bytes(fmt, stitches=300, seed=name))
    sheets = {"Apple/_Overview.pdf": "Apple sheet", "Sheets/Pear.pdf": "Pear sheet"}
    for file_name, heading in sheets.items():
        archive.add(file_name, pdf_bytes([(heading, 24), ("Three thread colors", 11)]))
    archive.add("Manual.pdf", pdf_bytes([("Fruit Minis", 24), ("Use tear-away stabilizer", 11)]))
    return archive.build(path)


def many_formats_zip(path: Path) -> Path:
    """A set in the formats of many machines, with a PDF per letter; one letter lacks its PES."""
    archive = ZipBuilder()
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        name = f"Schul_ABC_{letter}"
        for fmt in ("exp", "pes", "jef", "dst", "vp3", "hus", "xxx", "vip", "sew", "art80"):
            if letter == "O" and fmt == "pes":
                continue
            archive.add(f"{name}.{fmt}", _bytes_in_any_format(fmt, letter))
        archive.add(f"{name}.pdf", pdf_bytes([(f"Letter {letter}", 24), ("Satin stitch", 11)]))
    archive.add("Lizenz.txt", b"Private use only.\n")
    return archive.build(path)


def _bytes_in_any_format(fmt: str, seed: str) -> bytes:
    """The app lists formats it cannot read, so any content will do for them."""
    if fmt in ("vip", "sew", "art80"):
        return f"{fmt} of {seed}".encode()
    return embroidery_bytes(fmt, width_mm=50, height_mm=60, stitches=300, seed=seed)


def christmas_gnome_zip(path: Path) -> Path:
    archive = ZipBuilder()
    for fmt in ("pes", "jef", "hus"):
        inner = ZipBuilder()
        for design in ("Wichtel_gross", "Wichtel_klein"):
            inner.add(f"{design}.{fmt}", embroidery_bytes(fmt, stitches=300, colors=3, seed=design))
        archive.add_nested(f"{fmt.upper()}.zip", inner)
    archive.add(
        "Anleitung.docx",
        docx_bytes(
            [
                ("Heading 1", "Weihnachtswichtel"),
                ("Normal", "Zuerst den Stoff einspannen."),
                ("Normal", "Der Wichtel bekommt zuletzt seinen langen Bart."),
            ]
        ),
    )
    return archive.build(path)


SCENARIOS = {
    "autumn_leaves": autumn_leaves_zip,
    "herbst_basics": herbst_basics_zip,
    "school_alphabet": school_alphabet_zip,
    "fox": fox_zip,
    "christmas_gnome": christmas_gnome_zip,
    "bernina": bernina_zip,
    "fruit_minis": fruit_minis_zip,
    "many_formats": many_formats_zip,
}
