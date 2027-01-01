"""All metadata: every field wormscore's reader gets from one image's original file, as Fiji's Show Info or
LAS X's Properties list them, with wormscore's own reading at the top and, for each value, where the vendor's
software shows it (checkreading.VENDOR).

Read from the original file when the page is opened: only metadata, never a pixel plane, and nothing is
written. Served by Browse images only (browse.py), so only before the blind set is built and after Unblind;
the scoring server has no route to it.

Where the fields come from, by format (the same objects readers.py reads the image from):
- Leica .lif: the image's element of the file's XML (its description, channels, dimensions and the
  attachments with the confocal settings); a series nested in it is left out, as readers._own does.
- Zeiss .czi: the file's metadata XML (one for every scene).
- OME-TIFF: the OME-XML of the file or of its companion file, with only this image's Image element;
  OriginalMetadata annotations are listed by their own key and value. The first plane's TIFF tags follow.
- Nikon .nd2: the nd2 library's text info, attributes, metadata and experiment, and the first frame's
  metadata for this stage position.
- Olympus .oib/.oif: every section of the main settings file.
- Olympus .oir: the image and file XML blocks, and the properties of the first frame.
- ImageJ TIFF: the ImageJ metadata and the first plane's TIFF tags.
"""
import dataclasses
import datetime as dt
import enum
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from . import __version__
from . import checkreading as CR
from . import readers as R
from .nomenclature import as_html as genotype_html
from .pages import esc, logo_svg, page

MAX_ROWS = 50000          # a Leica file's series has a few thousand; this only stops a runaway file
MAX_VALUE = 4000          # characters of one value (a base64 thumbnail, a LUT table)
OIR_BLOCKS = {"FILEINFO": "File info", "LSMIMAGE": "Image", "ANNOTATION": "Annotation", "OVERLAY": "Overlay",
              "LUT": "Colour table", "IMAGEDEFINITION": "Image definition", "EVENTLIST": "Event list",
              "CAMERAIMAGE": "Camera image", "FRAMEPROPERTIES": "Frame properties"}
SKIP_TAGS = {"StripOffsets", "StripByteCounts", "TileOffsets", "TileByteCounts", "ImageDescription",
             "IJMetadata", "IJMetadataByteCounts", "ColorMap"}


class Fields:
    """Rows of (section, name, value), in the file's order, with a cap."""
    def __init__(self):
        self.rows, self.cut = [], False

    def add(self, section, name, value):
        if len(self.rows) >= MAX_ROWS:
            self.cut = True
            return
        text = (value if isinstance(value, str) else str(value)).replace(chr(13) + chr(10), chr(10)).replace(chr(13), chr(10))
        text = " ".join(text.split()) if "\n" not in text.strip() else text.strip()
        if len(text) > MAX_VALUE:
            text = text[:MAX_VALUE] + f" ... ({len(text) - MAX_VALUE} more characters)"
        self.rows.append((section, str(name), text))


def _local(tag):
    return tag.split("}", 1)[-1] if isinstance(tag, str) else str(tag)


def _label(elem, tag):
    """An element's own name for its section: its Name, else its Id ("Objective:0" under the tag Objective is 0)."""
    label = elem.get("Name") or elem.get("Id") or elem.get("ID") or ""
    if label.lower().startswith(tag.lower() + ":"):
        label = label[len(tag) + 1:]
    return label.strip()


def _xml(out, elem, section="", skip=()):
    """Every attribute and text of an XML element and the elements in it. A section is named by its path,
    each step by its tag and its Name (or Id/ID) where it has one, and numbered where siblings share a tag.
    Records that keep their name in one attribute and their value in another (Leica's Identifier/Description
    with Variant, and Key/Value pairs) are listed by that name."""
    attrs = dict(elem.attrib)
    name = attrs.get("Description") or attrs.get("Identifier") or attrs.get("Attribute")
    if name and "Variant" in attrs:
        value = attrs["Variant"] + (f" {attrs['Unit']}" if attrs.get("Unit") else "")
        out.add(section, name, value)
        attrs = {k: v for k, v in attrs.items() if k not in ("Variant", "Unit", "Description", "Identifier", "Attribute")}
    for k, v in attrs.items():
        out.add(section, k, v)
    kids = [c for c in elem if _local(c.tag) not in skip]
    keys = {_local(c.tag) for c in kids}
    if keys and keys <= {"Key", "Value"} and elem.findtext("Key") is not None:     # <Key>name</Key><Value>v</Value>
        out.add(section, elem.findtext("Key") or "", elem.findtext("Value") or "")
        return
    text = (elem.text or "").strip()
    if text:
        out.add(section, _local(elem.tag), text)
    count = {}
    for c in kids:
        count[_local(c.tag)] = count.get(_local(c.tag), 0) + 1
    seen = {}
    for c in kids:
        tag = _local(c.tag)
        seen[tag] = seen.get(tag, 0) + 1
        label = _label(c, tag)
        step =f"{tag} {label}" if label else f"{tag} {seen[tag]}" if count[tag] > 1 else tag
        if not c.attrib and not len(c) and (c.text or "").strip():
            out.add(section, tag if count[tag] == 1 else f"{tag} {seen[tag]}", c.text.strip())     # a leaf: a field here
            continue
        _xml(out, c, f"{section} / {step}" if section else step, skip)


def _items(value):
    """The named parts of a container object (dataclass, named tuple, dict, list of containers), or None for a
    plain value (a list of plain values is one value)."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return [(f.name, getattr(value, f.name)) for f in dataclasses.fields(value)]
    if hasattr(value, "_asdict"):
        return list(value._asdict().items())
    if isinstance(value, dict):
        return list(value.items())
    if isinstance(value, (list, tuple)) and any(_items(v) is not None for v in value):
        return [(str(i), v) for i, v in enumerate(value, start=1)]
    return None


def _plain(value):
    if isinstance(value, enum.Enum):
        return value.name
    if isinstance(value, (list, tuple)):
        return ", ".join(map(str, value))
    return "" if value is None else value


def _obj(out, value, section, depth=0):
    """A Python object from a reader library (the nd2 library's dataclasses, dicts and lists)."""
    items = _items(value)
    if items is None or depth > 12:
        out.add(section, "(value)", _plain(value) if items is None else repr(value)[:200])
        return
    for k, v in items:
        if _items(v) is not None:
            _obj(out, v, f"{section} / {k}", depth + 1)
        else:
            out.add(section, k, _plain(v))


def _tiff_tags(out, page, section):
    for tag in page.tags.values():
        if tag.name in SKIP_TAGS or (isinstance(tag.value, (tuple, list)) and len(tag.value) > 16):
            continue
        value = tag.value
        if isinstance(value, bytes):
            value = value.decode("latin-1", "replace")
        out.add(section, tag.name, value)


def _leica(out, path, index):
    im = R._lif_series(R._lif(path))[index]
    elem = im["element"]
    for k, v in elem.attrib.items():
        out.add("Element", k, v)
    image = elem.find("./Data/Image")
    if image is not None:
        _xml(out, image, "Image", skip=("Children",))
    for k in ("Memory",):
        m = elem.find(k)
        if m is not None:
            _xml(out, m, k)


def _zeiss(out, path):
    import czifile
    with czifile.CziFile(str(path)) as f:
        md = f.xml_element if not callable(f.xml_element) else f.xml_element()
    inner = md.find("Metadata")        # ImageDocument / Metadata / Experiment, Information, Scaling, ...
    _xml(out, inner if inner is not None else md, "")


def _ome_xml(path):
    """(the OME root, whether it came from a companion file, firsts of each series), as readers.ome_images finds it."""
    import re
    import tifffile
    with tifffile.TiffFile(str(path)) as f:
        xml = f.ome_metadata
        firsts = [R._first_page(s) for s in f.series]
        first_page = f.pages[0] if len(f.pages) else None
        tags = Fields()
        if first_page is not None:
            _tiff_tags(tags, first_page, "TIFF tags (first plane)")
    md = R._ome_root(ET.fromstring(xml)) if xml else None
    companion_used = md is None or md.find(".//o:Pixels", R.OME_NS) is None
    if companion_used:
        named = (md.find("o:BinaryOnly", R.OME_NS).get("MetadataFile")
                 if md is not None and md.find("o:BinaryOnly", R.OME_NS) is not None else None)
        companion = Path(re.sub(r"(_t\d+_p\d+)?\.ome\.tiff?$", ".companion.ome", str(path)))
        # only a plain file name next to this file, as readers.ome_images
        if named and re.fullmatch(r"[^\\/:]+", named) and named not in (".", "..") and (Path(path).parent / named).is_file():
            companion = Path(path).parent / named
        md = None
        if companion.is_file():
            if companion.name.lower().endswith((".tif", ".tiff")):
                with tifffile.TiffFile(str(companion)) as cf:
                    md = R._ome_root(ET.fromstring(cf.ome_metadata or "<none/>"))
            else:
                md = R._ome_root(ET.parse(str(companion)).getroot())
    own_uuid = (md.get("UUID") or "").strip() if md is not None else ""
    return md, companion_used, firsts, own_uuid, tags


def _ome(out, path, index):
    md, companion_used, firsts, own_uuid, tags = _ome_xml(path)
    if md is not None:
        images = md.findall(".//o:Image", R.OME_NS)
        mine = None
        if images:
            first = firsts[index] if index < len(firsts) else None
            mine = images[R._ome_image_index(images, index, first, Path(path).name, own_uuid, companion_used)]
        for k, v in md.attrib.items():
            if not k.startswith("{"):
                out.add("OME", k, v)
        for child in md:
            tag = _local(child.tag)
            if tag == "Image" and child is not mine:
                continue
            if tag == "StructuredAnnotations":
                for ann in child:
                    om = ann.find(".//{*}OriginalMetadata")
                    if om is not None:
                        out.add("Original metadata", om.findtext("{*}Key") or "", om.findtext("{*}Value") or "")
                    else:
                        _xml(out, ann, f"Annotation {ann.get('ID', '')}".strip())
                continue
            label = _label(child, tag)
            _xml(out, child, f"{tag} {label}" if label else tag, skip=("BinData", "TiffData"))
    out.rows += tags.rows


def _nikon(out, path, index):
    with R._nd2().ND2File(str(path)) as f:
        for name, value in (("Text info", f.text_info), ("Attributes", f.attributes), ("Metadata", f.metadata),
                            ("Experiment", f.experiment)):
            try:
                _obj(out, value, name)
            except Exception as exc:          # a library object that does not unpack: said, not a crash
                out.add(name, "(not read)", type(exc).__name__)
        try:
            first = next((i for i, ix in enumerate(f.loop_indices) if ix.get("P", 0) == index), 0)
            _obj(out, f.frame_metadata(first), "Frame metadata (first frame of this image)")
        except Exception as exc:
            out.add("Frame metadata", "(not read)", type(exc).__name__)


def _olympus(out, path):
    import oiffile
    with oiffile.OifFile(str(path)) as f:
        md = f.mainfile
    for section, values in md.items():
        if isinstance(values, dict):
            for k, v in values.items():
                out.add(section, k, v)
        else:
            out.add("", section, values)


def _oir(out, path):
    import oirfile
    with R._oir_open(path) as f:
        blocks = f.xml_metadata
    for kind, texts in blocks.items():
        texts = [t for t in (texts or []) if isinstance(t, str) and t.strip()]
        if kind == oirfile.METADATA.FRAMEPROPERTIES:
            texts = texts[:1]
        for n, text in enumerate(texts, start=1):
            name = OIR_BLOCKS.get(kind.name, kind.name.title()) + (f" {n}" if len(texts) > 1 else "")
            try:
                root = ET.fromstring(text)
            except ET.ParseError:
                out.add(name, "(not XML)", text[:200])
                continue
            _xml(out, root, name + (" (first frame)" if kind == oirfile.METADATA.FRAMEPROPERTIES else ""))


def _imagej(out, path):
    import tifffile
    with tifffile.TiffFile(str(path)) as f:
        for k, v in (f.imagej_metadata or {}).items():
            if k in ("Labels", "Ranges", "LUTs") and isinstance(v, (list, tuple)) and len(v) > 16:
                v = f"{len(v)} values"
            out.add("ImageJ", k, v)
        _tiff_tags(out, f.pages[0], "TIFF tags (first plane)")


def raw_fields(img):
    """Fields of the original file for one image (an inventory record with "_reader"): a Fields object."""
    kind, path, index = img["_reader"][:3]
    out = Fields()
    if kind == "lif":
        _leica(out, path, int(index))
    elif kind == "czi":
        _zeiss(out, path)
    elif kind == "nd2":
        _nikon(out, path, int(index))
    elif kind == "oif":
        _olympus(out, path)
    elif kind == "oir":
        _oir(out, path)
    elif kind == "ij":
        _imagej(out, path)
    else:
        _ome(out, path, int(index))
    return out


def _source(cfg, name):
    return next((s for s in cfg.get("sources") or [] if s.get("name") == name), None)


def fresh_reading(img, cfg):
    """The image as the reader gives it now (readers.images_in), or None with the reason it could not be read."""
    path = Path(img["local_path"])
    if not path.is_file():
        return None, f"The original file is not at {path}."
    try:
        found = R.images_in(path, cfg, _source(cfg, img.get("source")))
    except (Exception, SystemExit) as exc:
        return None, f"wormscore could not read the file: {R._no_formula(str(exc)[:200]) or type(exc).__name__}"
    match = [x for x in found if str(x["_reader"][2]) == str(img["_reader"][2])]
    if not match:
        return None, f"The file no longer holds {img.get('location_in_file', 'this image')}."
    return match[0], ""


def recorded(img):
    """An inventory record in the reader's shape, for the summary when the file cannot be read now."""
    out = dict(img)
    names = img.get("channel_names")
    out["channel_names"] = names.split("/") if isinstance(names, str) else list(names or [])
    out["flags"] = [f for f in str(img.get("flags") or "").split("; ") if f]
    return out


SCRIPT = r"""
const q = document.getElementById("q"), rows = [...document.querySelectorAll("#fields tbody tr[data-t]")];
const shown = document.getElementById("shown"), none = document.getElementById("none");
// 1.28.0: matches are marked in the rows shown (the first 2,000, so a file with many fields stays quick) and in their
// section titles, so a row that matched by its section says why
const MARK_MAX = 2000, marked = new Set();
function unmark() { for (const el of marked) el.innerHTML = el._plain; marked.clear(); }
function mark(el, words) {
  if (el._plain === undefined) el._plain = el.innerHTML;
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  const re = new RegExp(words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "gi");
  let any = false;
  for (const t of nodes) {
    const s = t.nodeValue, parts = [];
    let last = 0;
    for (const m of s.matchAll(re)) {
      if (!m[0]) continue;
      parts.push(document.createTextNode(s.slice(last, m.index)));
      const k = document.createElement("mark"); k.textContent = m[0]; parts.push(k);
      last = m.index + m[0].length;
    }
    if (!parts.length) continue;
    parts.push(document.createTextNode(s.slice(last)));
    t.replaceWith(...parts);
    any = true;
  }
  if (any) marked.add(el);
}
function filter() {
  const words = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  let n = 0;
  unmark();
  for (const tr of rows) {
    const hit = words.every(w => tr.dataset.t.includes(w));
    tr.hidden = !hit;
    if (hit && words.length && n < MARK_MAX) for (const c of tr.cells) mark(c, words);
    if (hit) n++;
  }
  if (words.length) for (const th of document.querySelectorAll("#fields th.sec")) mark(th, words);
  for (const body of document.querySelectorAll("#fields tbody")) body.hidden = ![...body.querySelectorAll("tr[data-t]")].some(r => !r.hidden);
  shown.textContent = words.length ? `${n.toLocaleString()} of ${rows.length.toLocaleString()} fields` : `${rows.length.toLocaleString()} fields`;
  none.hidden = n > 0;
}
let wait;
q.addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(filter, rows.length > 5000 ? 150 : 0); });
// the section titles stop under the search bar, whatever its height
const bar = document.querySelector(".find");
if (bar) new ResizeObserver(() => document.documentElement.style.setProperty("--find-h", bar.offsetHeight + "px")).observe(bar);
document.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f" && document.activeElement !== q) { e.preventDefault(); q.focus(); q.select(); }
});
async function copy(text, said) {
  try { await navigator.clipboard.writeText(text); }
  catch {
    const t = document.createElement("textarea"); t.value = text; document.body.append(t); t.select();
    document.execCommand("copy"); t.remove();
  }
  said.textContent = "Copied"; clearTimeout(said._t); said._t = setTimeout(() => (said.textContent = ""), 2000);
}
const cells = tr => [...tr.cells].map(c => c.textContent.trim());
document.getElementById("copyFields").addEventListener("click", e => {
  const lines = rows.filter(r => !r.hidden).map(r => [r.parentElement.dataset.s, ...cells(r)].join("\t"));
  copy(["Section\tName\tValue", ...lines].join("\n"), document.getElementById("saidFields"));
});
document.getElementById("copySummary").addEventListener("click", () => {
  const lines = [...document.querySelectorAll("#summary tbody tr")].map(r => cells(r).join("\t"));
  copy(lines.join("\n"), document.getElementById("saidSummary"));
});
document.getElementById("print").addEventListener("click", () => window.print());
filter();
"""

CSS = """
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--space-xs) var(--space-xl);
  margin: var(--space-lg) 0 0; }
.facts div { min-width: 0; }
.facts div.whole { grid-column: 1 / -1; }
.facts dt { color: var(--muted); font-size: var(--text-xs); }
.facts dd { margin: 0; overflow-wrap: anywhere; }
.head-row { display: flex; align-items: baseline; justify-content: space-between; gap: var(--space-md);
  margin: var(--space-2xl) 0 var(--space-sm); flex-wrap: wrap; }
.head-row h2 { margin: 0; }
.head-row .acts { display: flex; align-items: center; gap: var(--space-sm); }
#summary td:first-child { width: 11rem; color: var(--muted); }
#summary td:nth-child(2) { font-weight: 500; overflow-wrap: anywhere; }
#summary td.none { color: var(--muted); font-weight: 400; }
#summary td:nth-child(3) { color: var(--muted); width: 42%; }
/* in a narrow window "Read as" was a few letters wide */
@media (max-width: 720px) { #summary { table-layout: fixed; } #summary th:first-child { width: 28%; } #summary th:nth-child(3) { width: 34%; } }
.how { margin: var(--space-sm) 0 0; color: var(--muted); font-size: var(--text-sm); }
.find { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: var(--space-md); flex-wrap: wrap;
  padding: var(--space-sm) 0; background: var(--bg); border-bottom: 1px solid var(--line); }
.find input { flex: 1 1 260px; max-width: 420px; padding: 6px 10px; border-radius: var(--radius-sm);
  border: 1px solid var(--line-input); background: var(--panel); color: var(--text); font: inherit; }
#shown { color: var(--muted); font-size: var(--text-sm); font-variant-numeric: tabular-nums; }
#fields { table-layout: fixed; }
#fields th.sec { padding-top: var(--space-lg); color: var(--text); font-size: var(--text-sm); font-weight: 600;
  border-bottom: 1px solid var(--line-strong); overflow-wrap: anywhere;
  /* 1.28.0: the section stays in view under the search bar while its fields scroll (Ch1 and Ch2 look alike) */
  position: sticky; top: var(--find-h, 0px); z-index: 1; background: var(--bg); }
#fields th.sec .up { color: var(--muted); font-weight: 400; }
/* search matches: a soft highlight of its own, never the warning colour */
#fields mark { background: var(--hit); color: inherit; border-radius: 2px; padding: 0 1px; }
:root { --hit: rgba(255, 216, 74, .28); }
:root[data-theme="light"] { --hit: #fff0a6; }
#fields td { overflow-wrap: anywhere; }
#fields td:first-child { width: 34%; color: var(--muted); }
#fields td:last-child { font-family: "Cascadia Mono", Consolas, ui-monospace, Menlo, monospace; font-size: var(--text-xs);
  white-space: pre-wrap; }
.note { padding: var(--space-sm) var(--space-md); border: 1px solid var(--warn); background: var(--warn-soft);
  border-radius: var(--radius-sm); margin: var(--space-lg) 0 0; max-width: none; }
@media print {
  .find { position: static; }
  #fields th.sec { position: static; }
  #fields mark { background: none; padding: 0; }
  #fields td:last-child { font-size: 7.5pt; }
  /* a field list thousands of rows long: tight rows on paper (about half the pages) */
  #fields td { padding: 1pt 6pt 1pt 0; font-size: 7.5pt; line-height: 1.25; }
  #fields th.sec { padding-top: 6pt; font-size: 8.5pt; }
  .how { font-size: 8.5pt; }
}
"""


def collect(item, img, cfg):
    """What the page and the text file show for one Browse item (its summary dict and its inventory record)."""
    fresh, why = fresh_reading(img, cfg)
    rows, vendor = CR.reading_rows(fresh or recorded(img), cfg)
    fields, field_error = Fields(), ""
    if fresh is not None:
        try:
            fields = raw_fields(img)
        except (Exception, SystemExit) as exc:
            field_error = f"The fields could not be listed: {str(exc)[:200] or type(exc).__name__}"
    name = item.get("file") or Path(img["local_path"]).name
    where = img.get("location_in_file", "")
    facts = [(k, str(v)) for k, v in [("Code", item["code"] if item.get("coded") else ""), ("Genotype", item.get("genotype") or ""),
                                      ("Image in file", where), ("Format", img.get("format", "")),
                                      ("File", img.get("local_path", ""))] if v]
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{Path(name).stem}_{where}").strip("_.")[:120] or "image"
    return {"name": name, "where": where, "facts": facts, "rows": rows, "vendor": vendor, "fields": fields, "why": why,
            "field_error": field_error, "made": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "file_name": f"{stem}_metadata.txt"}


def text(d):
    """The page as plain text, to keep or attach to an email (as OMERO's original_metadata.txt): the facts, wormscore's
    reading with where the vendor's software shows each value, then every field under its section."""
    software = d["vendor"][0] if d["vendor"] else ""
    lines = [f"All metadata of {d['name']}, {d['where']}",
             f"Read from the original file by wormscore {__version__} on {d['made']}. Nothing was written.", ""]
    lines += [f"{k}: {v}" for k, v in d["facts"]]
    if d["why"] or d["field_error"]:
        lines += ["", d["why"] or d["field_error"]]
    lines += ["", "wormscore's reading", f"Setting\tRead as\t{f'Where {software} shows it' if software else 'Where to find it'}"]
    lines += ["\t".join(map(str, r)).rstrip("\t") for r in d["rows"]]
    lines += ([d["vendor"][1], *d["vendor"][2]] if d["vendor"] else [CR.NO_VENDOR])
    lines += ["", f"Every field in the file ({len(d['fields'].rows)})"]
    section = None
    for s, k, v in d["fields"].rows:
        if s != section:
            lines += ["", f"[{s or 'File'}]"]
            section = s
        lines.append(f"{k} = {v}")
    return "\r\n".join(lines) + "\r\n"


def page_html(project_name, item, img, cfg, theme="dark", d=None, download_href=None):
    """The All metadata page for one Browse item (its summary dict and its inventory record)."""
    d = d or collect(item, img, cfg)
    name, rows, vendor, fields, why, field_error = d["name"], d["rows"], d["vendor"], d["fields"], d["why"], d["field_error"]
    facts = d["facts"]
    facts_html ="".join(f'<div{" class=\"whole\"" if k == "File" else ""}><dt>{esc(k)}</dt><dd>{genotype_html(v) if k == "Genotype" else esc(str(v))}</dd></div>'
                         for k, v in filter(None, facts) if v)
    software = vendor[0] if vendor else ""
    # 1.28.0: a value the file does not hold is muted, so it reads as absent and not as data
    summary_rows = "".join(f'<tr><td>{esc(k)}</td><td{" class=\"none\"" if str(v).startswith("not recorded") else ""}>'
                           f"{esc(str(v))}</td><td>{esc(w)}</td></tr>" for k, v, w in rows)
    how = ""
    if vendor:
        how = f'<p class="how">{esc(vendor[1])}</p>' + "".join(f'<p class="how">{esc(n)}</p>' for n in vendor[2])
    else:
        how = f'<p class="how">{esc(CR.NO_VENDOR)}</p>'
    groups, order = {}, []
    for section, key, value in fields.rows:
        if section not in groups:
            groups[section] = []
            order.append(section)
        groups[section].append((key, value))
    bodies = []
    for section in order:
        trs = "".join(f'<tr data-t="{esc((section + " " + k + " " + v).lower())}"><td>{esc(k)}</td><td>{esc(v)}</td></tr>'
                      for k, v in groups[section])
        # 1.28.0: the path the sections share is quiet, so the part that changes (Channel Ch1-T1, LaserScanInfo) reads first
        up, _, last = (section or "File").rpartition(" / ")
        title = (f'<span class="up">{esc(up)} / </span>' if up else "") + esc(last)
        bodies.append(f'<tbody data-s="{esc(section)}"><tr><th class="sec" colspan="2" scope="rowgroup">'
                      f'{title}</th></tr>{trs}</tbody>')
    note = ""
    if why:
        note = f'<p class="note">{esc(why)} The summary below is what Scan data recorded; the file\'s own fields cannot be listed.</p>'
    elif field_error:
        note = f'<p class="note">{esc(field_error)}</p>'
    cut = (f'<p class="note">This file has more than {MAX_ROWS:,} fields; the first {MAX_ROWS:,} are listed.</p>'
           if fields.cut else "")
    where_head = f"Where {esc(software)} shows it" if software else "Where to find it"
    n = len(fields.rows)
    body = f"""
<main class="doc">
  <header class="masthead">
    <div>
      <div class="brand">{logo_svg(22)}<span>wormscore</span></div>
      <h1>{esc(name)}</h1>
      <p class="byline">All metadata. Read from the original file by wormscore {esc(__version__)} on {esc(d["made"])}. Nothing was written.</p>
    </div>
    <div class="tools no-print">
      <button type="button" class="btn primary" id="print">Save as PDF</button>
      <a class="btn" href="{esc(download_href or "")}" download="{esc(d["file_name"])}"
         title="Everything on this page as a text file, to keep or attach to an email">Download .txt</a>
    </div>
  </header>
  <dl class="facts">{facts_html}</dl>
  {note}
  <div class="head-row"><h2>wormscore's reading</h2>
    <span class="acts no-print"><span class="copied" id="saidSummary" role="status"></span>
    <button type="button" class="btn" id="copySummary">Copy</button></span></div>
  <table id="summary"><thead><tr><th scope="col">Setting</th><th scope="col">Read as</th><th scope="col">{where_head}</th></tr></thead>
  <tbody>{summary_rows}</tbody></table>
  {how}
  <div class="head-row"><h2>Every field in the file</h2></div>
  {cut}
  <div class="find no-print">
    <input id="q" type="search" placeholder="Search names and values" aria-label="Search the fields" autocomplete="off" spellcheck="false">
    <span id="shown" role="status">{n:,} fields</span>
    <span class="copied" id="saidFields" role="status"></span>
    <button type="button" class="btn" id="copyFields" title="Copies the fields shown, as tab-separated text for a spreadsheet">Copy</button>
  </div>
  <p id="none" class="muted" hidden>No field matches.</p>
  <table id="fields"><thead class="sr"><tr><th scope="col">Name</th><th scope="col">Value</th></tr></thead>
  {"".join(bodies)}</table>
</main>"""
    return page(f"{name}: all metadata - wormscore", body, theme, CSS, SCRIPT,
                footer_left=f"{project_name} · {name} · {img.get('location_in_file', '')}")


def _item(browse, item_id):
    it = browse.items[item_id]
    if it["img"] is None:
        raise ValueError("This image is not in the project's scan (inventory.csv), so its file is not known. Run Scan data.")
    return browse.summary(it), it["img"]


def page_for(browse, item_id, theme=None):
    """The page for one image of a Browse session (browse.Browse)."""
    from .pages import app_theme
    summary, img = _item(browse, item_id)
    return page_html(browse.cfg["project_name"], summary, img, browse.cfg, theme or app_theme(),
                     download_href=f"/metadata/{item_id}.txt")


def text_for(browse, item_id):
    """(the text file's bytes, its file name) for one image of a Browse session. Sent with its name in the headers:
    a name set only in the page was not kept by every browser (the file was saved as a long code with no extension)."""
    summary, img = _item(browse, item_id)
    d = collect(summary, img, browse.cfg)
    return text(d).encode("utf-8"), d["file_name"]
