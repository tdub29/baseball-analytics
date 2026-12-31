"""Copy compressed column pages, rewriting offsets and the flat footer only."""

from copy import deepcopy
from importlib.resources import files
from pathlib import Path
from struct import pack

import pyarrow.parquet as pq
import thriftpy2
from archive import TRADES
from thriftpy2.protocol import TCompactProtocol
from thriftpy2.transport import TMemoryBuffer

format_spec = thriftpy2.load(str(files("fastparquet") / "parquet.thrift"), module_name="archive_thrift")


def project(src, groups, out: Path):
    src.ranges(groups, TRADES)
    if not hasattr(src, "metadata"):
        src.metadata = format_spec.FileMetaData()
        src.metadata.read(TCompactProtocol(TMemoryBuffer(src.footer[:-8])))
    meta = format_spec.FileMetaData(
        version=src.metadata.version,
        schema=deepcopy(src.metadata.schema),
        created_by=src.metadata.created_by,
    )
    names = src.file.schema_arrow.names
    keep = [names.index(field) for field in TRADES]
    schema = meta.schema
    if len(schema) != len(names) + 1:
        raise ValueError("Expected the release's flat schema")
    schema[0].num_children = len(keep)
    meta.schema = [schema[0]] + [schema[i + 1] for i in keep]
    meta.key_value_metadata = None
    if meta.column_orders:
        meta.column_orders = [meta.column_orders[i] for i in keep]
    rows = src.metadata.row_groups
    chosen = []
    with out.open("wb") as f:
        f.write(b"PAR1")
        for g in groups:
            group = deepcopy(rows[g])
            cols = group.columns
            selected = [cols[i] for i in keep]
            group.file_offset = f.tell()
            group.sorting_columns = None
            group.ordinal = None
            for col in selected:
                data = col.meta_data
                start = data.dictionary_page_offset or data.data_page_offset
                base = src.spans[start]
                with (src.path / str(base)).open("rb") as part:
                    part.seek(start - base)
                    pages = part.read(data.total_compressed_size)
                if len(pages) != data.total_compressed_size:
                    raise ValueError(f"Short column in row group {g}")
                delta = f.tell() - start
                data.data_page_offset += delta
                if data.dictionary_page_offset is not None:
                    data.dictionary_page_offset += delta
                if col.offset_index_offset or col.column_index_offset or data.bloom_filter_offset:
                    raise ValueError("Unexpected optional page index")
                f.write(pages)
            group.columns = selected
            group.total_byte_size = sum(c.meta_data.total_uncompressed_size for c in selected)
            group.total_compressed_size = sum(c.meta_data.total_compressed_size for c in selected)
            chosen.append(group)
        meta.row_groups = chosen
        meta.num_rows = sum(r.num_rows for r in chosen)
        buf = TMemoryBuffer()
        meta.write(TCompactProtocol(buf))
        footer = buf.getvalue()
        f.write(footer)
        f.write(pack("<I", len(footer)) + b"PAR1")
    p = pq.ParquetFile(out)
    if p.schema_arrow.names != TRADES or p.metadata.num_rows != meta.num_rows:
        raise ValueError("Projection failed schema or row reconciliation")
