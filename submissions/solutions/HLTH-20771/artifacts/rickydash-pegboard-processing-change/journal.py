"""Read the scored visits from the two tables in the pinned journal supplement."""
from io import BytesIO
import re
from zipfile import ZipFile

import numpy as np
import pymupdf


def read_table(document, pages, table_number, include_mistakes=False):
    words = []
    for page_offset, page_number in enumerate(pages):
        for left, top, right, bottom, text, *_ in document[page_number - 1].get_text("words"):
            x = (left + right) / 2
            y = 1000 * page_offset + (top + bottom) / 2
            words.append((x, y, text))
    title = next(y for x, y, word in words if word == table_number)
    heading = min(y for x, y, word in words if word == "Participant" and y > title)
    columns = [next(x for x, y, word in words if word == label and abs(y-heading) < 1)
               for label in ("B1", "B2", "B3", "I1", "I2", "I3")]
    control = min(y for x, y, w in words if w == "Control" and y > heading)
    scores = []
    mistakes = []
    for start in (heading, control):
        mean_row = min(y for x, y, w in words if w == "Mean" and x < 145 and y > start)
        # S1 spans two printed lines per person. The group mean has the same format.
        end = mean_row - (14 if include_mistakes else 3)
        region = sorted(((x,y,w) for x,y,w in words if start + 1 < y < end),
                        key=lambda elem: elem[1])
        identifiers = [int(w) for x,y,w in region if abs(x-120) < 10 and w.isdecimal()]
        assert identifiers == list(range(1,11)), (table_number, identifiers)
        by_visit, error_by_visit = [], []
        for column in columns:
            tokens = [w for x,y,w in region if abs(x-column) < 17]
            values = [int(w) for w in tokens if w.isdecimal()]
            assert len(values) == 10, (table_number, column, len(values))
            by_visit.append(values)
            if include_mistakes:
                errors = [int(m.group(1)) for w in tokens if (m := re.fullmatch(r"\((\d+)\)", w))]
                assert len(errors) == 10, (table_number, column, "mistakes", len(errors))
                error_by_visit.append(errors)
        scores.extend(zip(*by_visit))
        if include_mistakes:
            mistakes.extend(zip(*error_by_visit))
    return np.asarray(scores), np.asarray(mistakes)


def journal_visits(archive):
    with ZipFile(BytesIO(archive)) as bundle:
        pdf = bundle.read("brainsci-4133005-supplementary.pdf")
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        oral, errors = read_table(document, (1,2), "S1.", include_mistakes=True)
        peg, _ = read_table(document, (7,8), "S7.")
    return peg, oral, errors
