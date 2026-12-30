"""Add OOXML extensions unsupported by the OpenPyXL writer, without resaving the model."""

import re
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from equitylens.data.market import number


def finish(raw, cache, sparks):
    out = BytesIO()
    with ZipFile(BytesIO(raw)) as source, ZipFile(out, "w", ZIP_DEFLATED) as dest:
        for name in source.namelist():
            data = source.read(name)
            match = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", name)
            if match:
                index = int(match[1])
                results = cache.get(index, {})

                def store(m):
                    val = results.get(m[2])
                    if val is None:
                        return m[0]
                    start = m[1]
                    if isinstance(val, str):
                        start = start.replace("<c ", '<c t="str" ', 1)
                    elif isinstance(val, bool):
                        start = start.replace("<c ", '<c t="b" ', 1)
                        val = int(val)
                    elif number(val) is None:
                        return m[0]
                    return start + "<v>" + escape(str(val)) + "</v>"

                xml = data.decode("utf-8")
                if results:
                    xml = re.sub(r'(<c r="([A-Z]+[0-9]+)"[^>]*><f>[^<]*</f>)<v></v>', store, xml)
                if index in sparks:
                    extension = (
                        '<extLst><ext uri="{05C60535-1F16-4fd2-B633-F4F36F0B64E0}" '
                        'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main">'
                        '<x14:sparklineGroups xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main">'
                    )
                    for addr, ref in sparks[index]:
                        extension += (
                            '<x14:sparklineGroup lineWeight="1.6" displayHidden="1" displayEmptyCellsAs="gap" last="1">'
                            '<x14:colorSeries rgb="FF3478E5"/><x14:colorLast rgb="FF1554C0"/>'
                            "<x14:sparklines><x14:sparkline><xm:f>" + escape(ref) + "</xm:f>"
                            "<xm:sqref>" + addr + "</xm:sqref></x14:sparkline></x14:sparklines>"
                            "</x14:sparklineGroup>"
                        )
                    extension += "</x14:sparklineGroups></ext></extLst>"
                    xml = xml.replace("</worksheet>", extension + "</worksheet>")
                data = xml.encode("utf-8")
            dest.writestr(name, data)
    return out.getvalue()
