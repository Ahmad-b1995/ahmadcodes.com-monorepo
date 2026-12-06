#!/usr/bin/env python3
"""Turn one resume variant (.tex) into a plain, ATS-friendly Word file (.docx).

Recruiters often ask for Word. This reads the same .tex the PDFs are built
from, so the facts stay in one place. No third-party packages: a .docx is a
zip of XML parts, written here with the standard library.

Usage: python3 resume/tex2docx.py resume/ahmad-bagheri-resume-fullstack.tex
Writes the .docx next to the .tex.
"""
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ACCENT = "0E7490"
MUTED = "475569"


def clean(s: str) -> str:
    s = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", s)
    s = s.replace(r"\&", "&").replace(r"\%", "%").replace(r"\#", "#")
    s = s.replace("--", "\u2013").replace("~", " ")
    s = re.sub(r"\\textit\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def runs(text: str, size=20, italic=False, color=None, bold_all=False) -> str:
    """Split on \\textbf{...} and return w:r elements."""
    out = []
    for i, part in enumerate(re.split(r"\\textbf\{([^}]*)\}", text)):
        if not part.strip():
            continue
        lead = " " if part[:1].isspace() and out else ""
        trail = " " if part[-1:].isspace() else ""
        part = lead + clean(part) + trail
        bold = bold_all or i % 2 == 1
        rpr = f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        if bold:
            rpr = "<w:b/>" + rpr
        if italic:
            rpr = "<w:i/>" + rpr
        if color:
            rpr = f'<w:color w:val="{color}"/>' + rpr
        out.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def para(inner: str, after=40, before=0, tab=False, bullet=False, border=False, center=False) -> str:
    ppr = f'<w:spacing w:before="{before}" w:after="{after}"/>'
    if tab:
        ppr += '<w:tabs><w:tab w:val="right" w:pos="10500"/></w:tabs>'
    if bullet:
        ppr = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' + ppr
    if border:
        ppr += f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="{ACCENT}"/></w:pBdr>'
    if center:
        ppr += '<w:jc w:val="center"/>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{inner}</w:p>"


def tab_line(left: str, right: str, size=20, italic=False, bold=False) -> str:
    return para(runs(left, size, italic, bold_all=bold) + '<w:r><w:tab/></w:r>' + runs(right, size, italic, bold_all=bold), after=0, tab=True)


def heading(title: str) -> str:
    return para(runs(title, 24, color=ACCENT, bold_all=True), before=160, after=60, border=True)


def build(tex: str) -> str:
    body = []
    m = re.search(r"\\documentTitle\{\s*([^}]*?)\s*\}\{(.*?)\n  \}", tex, re.S)
    name, contacts = m.group(1), m.group(2)
    items = []
    for url, shown in re.findall(r"\\href\{([^}]*)\}\{\\raisebox\{[^}]*\}\{\\fa\w+\}~([^}]*)\}", contacts):
        if "linkedin.com" in url or "github.com" in url:
            shown = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
        items.append(shown)
    loc = re.search(r"\\faMapMarker\}~([^\\$]*)", contacts)
    if loc:
        items.insert(2, loc.group(1).strip())
    body.append(para(runs(name, 40, color=ACCENT, bold_all=True), after=40, center=True))
    body.append(para(runs("  |  ".join(clean(i) for i in items), 18), after=120, center=True))

    summary = re.search(r"\\tinysection\{Summary\}\s*(.*?)\n\s*\\section", tex, re.S).group(1)
    body.append(heading("Summary"))
    body.append(para(runs(summary, 20), after=60))

    skills = re.search(r"\\section\{Skills\}(.*?)\\end\{multicols\}", tex, re.S).group(1)
    body.append(heading("Skills"))
    for item in re.findall(r"\\item (.*)", skills):
        body.append(para(runs(item, 20), after=20))

    exp = re.search(r"\\section\{Experience\}(.*?)(?=\\section\{|\\end\{document\})", tex, re.S).group(1)
    body.append(heading("Experience"))
    for block in re.split(r"(?=\\headingBf\{)", exp):
        hb = re.search(r"\\headingBf\{\s*(.*?)\s*\}\{\s*(.*?)\s*\}", block)
        if not hb:
            continue
        hi = re.search(r"\\headingIt\{\s*(.*?)\s*\}\{\s*(.*?)\s*\}", block)
        desc = re.search(r"\\companyDescription\{\s*(.*?)\s*\}\n", block)
        body.append(para("", after=40))
        body.append(tab_line(hb.group(1), hb.group(2), bold=True))
        if hi:
            body.append(tab_line(hi.group(1), hi.group(2), italic=True))
        if desc:
            body.append(para(runs(desc.group(1), 19, italic=True, color=MUTED), after=20))
        for b in re.findall(r"\\item (.*)", block):
            body.append(para(runs(b, 20), after=10, bullet=True))

    oss = re.search(r"\\section\{Open Source\}(.*?)\\end\{itemize\}", tex, re.S)
    if oss:
        body.append(heading("Open Source"))
        for b in re.findall(r"\\item (.*)", oss.group(1)):
            body.append(para(runs(b, 20), after=10, bullet=True))
    return "".join(body)


DOC = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
       '<w:body>{body}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
       '<w:pgMar w:top="720" w:right="860" w:bottom="720" w:left="860" w:header="0" w:footer="0" w:gutter="0"/>'
       '</w:sectPr></w:body></w:document>')
STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
          '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
          '<w:sz w:val="20"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="252" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
          '</w:styles>')
NUMBERING = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
             '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/>'
             '<w:lvlText w:val="\u2013"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="500" w:hanging="250"/></w:pPr></w:lvl></w:abstractNum>'
             '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                 '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                 '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
                 '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
                 '</Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '</Relationships>')
DOC_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
            '</Relationships>')
CORE = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{title}</dc:title><dc:creator>{name}</dc:creator></cp:coreProperties>')


def main(path: str) -> Path:
    src = Path(path)
    tex = src.read_text()
    name = re.search(r"\\documentTitle\{\s*([^}]*?)\s*\}", tex).group(1)
    out = src.with_suffix(".docx")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/_rels/document.xml.rels", DOC_RELS)
        z.writestr("word/document.xml", DOC.format(body=build(tex)))
        z.writestr("word/styles.xml", STYLES)
        z.writestr("word/numbering.xml", NUMBERING)
        z.writestr("docProps/core.xml", CORE.format(title=escape(name + " CV"), name=escape(name)))
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(main(p))
