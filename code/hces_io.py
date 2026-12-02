"""Readers for the HCES 2022-23 unit-level files.

MoSPI distributes the levels as SPSS system files (.sav). This module contains a small,
dependency-free SPSS reader (numpy + pandas only) that supports uncompressed, bytecode-
compressed (.sav) and zlib-compressed (.zsav) files, following the public PSPP
documentation of the system-file format. CSV and Stata (.dta) copies are also accepted.

Files are read in chunks so the largest level (8 million rows) fits in a few hundred MB.
"""
import io
import re
import struct
import zipfile
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

LEVEL_RE = re.compile(r"level[\s_\-]*0*(\d{1,2})(?!\d)", re.I)
DATA_EXT = (".sav", ".zsav", ".csv", ".dta")


# =============================================================================== SPSS reader
class SavReader:
    """Minimal reader for SPSS system files (numeric and short-string variables)."""

    RAW_CHUNK = 8 << 20          # bytes read from disk at a time

    def __init__(self, path):
        self.path = Path(path)
        self.f = open(self.path, "rb")
        self._parse_dictionary()

    # ------------------------------------------------------------------ dictionary
    def _i(self):
        return struct.unpack(self.e + "i", self.f.read(4))[0]

    def _parse_dictionary(self):
        f = self.f
        hdr = f.read(176)
        if hdr[:4] not in (b"$FL2", b"$FL3"):
            raise ValueError(f"{self.path.name}: not an SPSS system file")
        self.e = "<" if struct.unpack("<i", hdr[64:68])[0] in (2, 3) else ">"
        e = self.e
        _, self.case_size, self.compression, _, ncases = struct.unpack(e + "5i", hdr[64:84])
        self.bias = struct.unpack(e + "d", hdr[84:92])[0]
        self.ncases = ncases if ncases >= 0 else None
        self.sysmis = -np.finfo(np.float64).max
        records, vlabels, long_names, encoding, charcode = [], [], {}, None, None
        while True:
            rt = self._i()
            if rt == 2:
                typ, has_lab, n_miss, _prt, _wrt = struct.unpack(e + "5i", f.read(20))
                name = f.read(8).decode("latin-1").strip()
                label = b""
                if has_lab:
                    n = self._i()
                    label = f.read((n + 3) // 4 * 4)[:n]
                if n_miss:
                    f.read(8 * abs(n_miss))
                records.append({"type": typ, "name": name, "label": label})
            elif rt == 3:
                labels = []
                for _ in range(self._i()):
                    raw = f.read(8)
                    n = f.read(1)[0]
                    labels.append((raw, f.read((n + 8) // 8 * 8 - 1)[:n]))
                if self._i() != 4:
                    raise ValueError("value-label record not followed by variable list")
                k = self._i()
                idx = struct.unpack(e + f"{k}i", f.read(4 * k))
                vlabels.append((idx, labels))
            elif rt == 6:
                f.read(80 * self._i())
            elif rt == 7:
                sub, size, count = struct.unpack(e + "3i", f.read(12))
                data = f.read(size * count)
                if sub == 13:
                    for pair in data.decode("latin-1").split("\t"):
                        if "=" in pair:
                            k, v = pair.split("=", 1)
                            long_names[k.strip().upper()] = v.strip()
                elif sub == 20:
                    encoding = data.decode("ascii", "ignore").strip("\x00 ")
                elif sub == 3 and size == 4 and count >= 8:
                    charcode = struct.unpack(e + "8i", data[:32])[7]
                elif sub == 4 and size == 8 and count >= 1:
                    self.sysmis = struct.unpack(e + "d", data[:8])[0]
                elif sub == 16 and size == 8 and count == 2:
                    self.ncases = struct.unpack(e + "2q", data)[1]
            elif rt == 999:
                self._i()
                break
            else:
                raise ValueError(f"{self.path.name}: unexpected record type {rt}")
        self.data_offset = f.tell()
        self.encoding = (encoding or {65001: "utf-8", 1252: "cp1252", 2: "ascii"}.get(charcode)
                         or "utf-8")
        if self.case_size <= 0:
            self.case_size = len(records)

        # one entry per real variable: unit position(s) inside each case
        self.variables = []
        rec_to_var = {}
        for pos, r in enumerate(records):
            if r["type"] == -1:
                continue
            nunits = 1 if r["type"] == 0 else (r["type"] + 7) // 8
            name = long_names.get(r["name"].upper(), r["name"]).lower()
            rec_to_var[pos] = len(self.variables)
            self.variables.append({"name": name, "unit": pos, "nunits": nunits,
                                   "string": r["type"] > 0, "width": max(r["type"], 0),
                                   "label": r["label"].decode(self.encoding, "replace")})
        self.value_labels = {}
        for idx, labels in vlabels:
            for i in idx:
                v = self.variables[rec_to_var[i - 1]]
                d = self.value_labels.setdefault(v["name"], {})
                for raw, lab in labels:
                    key = (raw.decode(self.encoding, "replace").rstrip() if v["string"]
                           else struct.unpack(e + "d", raw)[0])
                    d[key] = lab.decode(self.encoding, "replace")

    @property
    def columns(self):
        return [v["name"] for v in self.variables]

    def describe(self):
        return pd.DataFrame([{k: v[k] for k in ("name", "label", "string", "width")}
                             for v in self.variables])

    # ------------------------------------------------------------------ raw byte streams
    def _raw_chunks(self, size=None):
        size = size or self.RAW_CHUNK
        f = self.f
        if self.compression == 2:                       # zlib-compressed (.zsav)
            f.seek(self.data_offset)
            _zh, zt_ofs, _zt_len = struct.unpack(self.e + "3q", f.read(24))
            f.seek(zt_ofs)
            _bias, _zero, _bsize, nblocks = struct.unpack(self.e + "2q2i", f.read(24))
            blocks = [struct.unpack(self.e + "2q2i", f.read(24)) for _ in range(nblocks)]
            for _uofs, cofs, _usize, csize in blocks:
                f.seek(cofs)
                yield zlib.decompress(f.read(csize))
        else:
            f.seek(self.data_offset)
            while True:
                b = f.read(size)
                if not b:
                    return
                yield b

    # ------------------------------------------------------------------ bytecode decoding
    def _decoded_values(self, need_str):
        """Yield (float_values, string_bytes) for consecutive runs of 8-byte data units."""
        bias, e = self.bias, self.e
        carry = b""
        for chunk in self._raw_chunks():
            buf = carry + chunk
            nwords = len(buf) // 8
            words = np.frombuffer(buf, dtype=np.uint8, count=nwords * 8).reshape(nwords, 8)
            cnt = (words == 253).sum(axis=1).tolist()
            # locate command blocks: each is followed by one raw word per code 253
            pos, cmd = 0, []
            app = cmd.append
            while pos < nwords:
                nxt = pos + 1 + cnt[pos]
                if nxt > nwords:
                    break
                app(pos)
                pos = nxt
            carry = buf[pos * 8:]
            if not cmd:
                continue
            cmd = np.asarray(cmd, dtype=np.int64)
            is_cmd = np.zeros(pos, dtype=bool)
            is_cmd[cmd] = True
            raw = words[:pos][~is_cmd]
            codes = words[cmd].reshape(-1)
            codes = codes[codes != 0]
            stop = np.flatnonzero(codes == 252)
            done = bool(stop.size)
            if done:
                codes = codes[:stop[0]]
            m_raw = codes == 253
            n_raw = int(m_raw.sum())
            vals = np.empty(codes.size, dtype=np.float64)
            vals[m_raw] = np.ascontiguousarray(raw[:n_raw]).view(e + "f8").reshape(-1)
            small = (codes >= 1) & (codes <= 251)
            vals[small] = codes[small].astype(np.float64) - bias
            vals[(codes == 254) | (codes == 255)] = np.nan
            sb = None
            if need_str:
                sb = np.full((codes.size, 8), 32, dtype=np.uint8)
                sb[m_raw] = raw[:n_raw]
            yield vals, sb
            if done:
                return

    def _uncompressed_values(self, need_str):
        width = self.case_size * 8
        for chunk in self._raw_chunks(size=width * 50_000):
            n = len(chunk) // 8
            arr = np.frombuffer(chunk, dtype=np.uint8, count=n * 8).reshape(n, 8)
            vals = np.ascontiguousarray(arr).view(self.e + "f8").reshape(-1).astype(np.float64)
            yield vals, (arr if need_str else None)

    # ------------------------------------------------------------------ public API
    def iter_chunks(self, columns=None, chunksize=250_000, filter_fn=None, as_string=()):
        """Yield DataFrames of `chunksize` cases with the requested columns (lower-case).

        String variables holding only digits (codes such as '01' or '035') are returned as
        numbers, converted in bulk; columns named in `as_string` are always returned as text.
        """
        as_string = {c.lower() for c in as_string}
        byname = {v["name"]: v for v in self.variables}
        if columns is None:
            sel = self.variables
        else:
            missing = [c for c in columns if c.lower() not in byname]
            if missing:
                raise KeyError(f"{self.path.name}: columns not found {missing}; "
                               f"available: {self.columns}")
            sel = [byname[c.lower()] for c in columns]
        need_str = any(v["string"] for v in sel)
        cs = self.case_size
        gen = (self._uncompressed_values(need_str) if self.compression == 0
               else self._decoded_values(need_str))
        pend_v, pend_s, pend_n = [], [], 0
        target = chunksize * cs
        for vals, sb in gen:
            pend_v.append(vals)
            if need_str:
                pend_s.append(sb)
            pend_n += vals.size
            if pend_n >= target:
                v = np.concatenate(pend_v)
                s = np.concatenate(pend_s) if need_str else None
                ncomplete = v.size // cs
                yield self._frame(v[:ncomplete * cs], None if s is None else s[:ncomplete * cs],
                                  sel, ncomplete, filter_fn, as_string)
                pend_v = [v[ncomplete * cs:]]
                pend_s = [s[ncomplete * cs:]] if need_str else []
                pend_n = pend_v[0].size
        if pend_n:
            v = np.concatenate(pend_v)
            s = np.concatenate(pend_s) if need_str else None
            ncomplete = v.size // cs
            if ncomplete:
                yield self._frame(v[:ncomplete * cs], None if s is None else s[:ncomplete * cs],
                                  sel, ncomplete, filter_fn, as_string)

    @staticmethod
    def _digits(b):
        """Bulk-convert an (n, w) array of ASCII digits/space padding to floats (None if not digits)."""
        d = b.astype(np.int16) - 48
        isdig = (d >= 0) & (d <= 9)
        isblank = (b == 32) | (b == 0)
        if not (isdig | isblank).all():
            return None
        val = np.zeros(b.shape[0])
        for j in range(b.shape[1]):
            val = np.where(isdig[:, j], val * 10 + d[:, j], val)
        val[~isdig.any(axis=1)] = np.nan
        return val

    def _frame(self, v, s, sel, n, filter_fn, as_string=()):
        v = v.reshape(n, self.case_size)
        out = {}
        for var in sel:
            if var["string"]:
                b = s.reshape(n, self.case_size, 8)[:, var["unit"]:var["unit"] + var["nunits"], :]
                b = np.ascontiguousarray(b.reshape(n, var["nunits"] * 8))[:, :var["width"]]
                if var["name"] not in as_string:
                    num = self._digits(b)
                    if num is not None:
                        out[var["name"]] = num
                        continue
                strs = np.ascontiguousarray(b).view(f"S{var['width']}").reshape(-1)
                out[var["name"]] = pd.Series(strs).str.decode(self.encoding, "replace").str.strip()
            else:
                col = v[:, var["unit"]].copy()
                col[col == self.sysmis] = np.nan
                out[var["name"]] = col
        df = pd.DataFrame(out)
        return filter_fn(df) if filter_fn is not None else df

    def read(self, columns=None, filter_fn=None, chunksize=250_000, as_string=()):
        parts = list(self.iter_chunks(columns, chunksize, filter_fn, as_string))
        return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=columns)

    def close(self):
        self.f.close()


# =============================================================================== locating files
def list_data_files(raw_dir):
    """All data files under raw_dir (zip archives are listed member by member)."""
    found = []
    for p in sorted(Path(raw_dir).rglob("*")):
        if p.is_file() and p.suffix.lower() in DATA_EXT:
            found.append((p, None))
        elif p.is_file() and p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                for m in z.namelist():
                    if Path(m).suffix.lower() in DATA_EXT:
                        found.append((p, m))
    return found


def level_of(name):
    m = LEVEL_RE.search(Path(name).name)
    return int(m.group(1)) if m else None


def find_level(raw_dir, level):
    hits = [(p, m) for p, m in list_data_files(raw_dir) if level_of(m or p.name) == level]
    if not hits:
        raise FileNotFoundError(f"No file for LEVEL {level:02d} found under {raw_dir}")
    pref = {".sav": 0, ".zsav": 1, ".dta": 2, ".csv": 3}
    hits.sort(key=lambda h: pref.get(Path(h[1] or h[0].name).suffix.lower(), 9))
    return hits[0]


def _materialise(path, member, interim):
    """Extract a zip member once into the interim folder (SPSS reading needs a real file)."""
    if member is None:
        return Path(path)
    target = Path(interim) / Path(member).name
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path) as z, z.open(member) as src, open(target, "wb") as dst:
            while True:
                b = src.read(16 << 20)
                if not b:
                    break
                dst.write(b)
    return target


# =============================================================================== generic reader
def iter_level(raw_dir, level, columns, interim, chunksize=250_000, filter_fn=None, as_string=()):
    """Iterate over a level's records as DataFrames with lower-case column names."""
    path, member = find_level(raw_dir, level)
    ext = Path(member or path.name).suffix.lower()
    cols = [c.lower() for c in columns]
    if ext in (".sav", ".zsav"):
        r = SavReader(_materialise(path, member, interim))
        try:
            yield from r.iter_chunks(cols, chunksize, filter_fn, as_string)
        finally:
            r.close()
    elif ext == ".csv":
        src = _materialise(path, member, interim)
        strs = {c.lower() for c in as_string}
        for df in pd.read_csv(src, chunksize=chunksize, usecols=lambda c: c.strip().lower() in cols,
                              low_memory=False, converters={c: str for c in strs}):
            df.columns = [c.strip().lower() for c in df.columns]
            df = df[cols]
            yield filter_fn(df) if filter_fn else df
    elif ext == ".dta":
        src = _materialise(path, member, interim)
        with pd.read_stata(src, chunksize=chunksize, convert_categoricals=False) as it:
            for df in it:
                df.columns = [c.lower() for c in df.columns]
                df = df[cols]
                yield filter_fn(df) if filter_fn else df
    else:
        raise ValueError(f"Unsupported file type {ext}")


def read_level(raw_dir, level, columns, interim, filter_fn=None, chunksize=250_000, as_string=()):
    parts = list(iter_level(raw_dir, level, columns, interim, chunksize, filter_fn, as_string))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=columns)


def level_metadata(raw_dir, level, interim):
    """Column list, labels, value labels and record count for one level (inventory use)."""
    path, member = find_level(raw_dir, level)
    ext = Path(member or path.name).suffix.lower()
    if ext in (".sav", ".zsav"):
        r = SavReader(_materialise(path, member, interim))
        meta = {"file": str(member or path.name), "format": "SPSS", "ncases": r.ncases,
                "compression": r.compression, "encoding": r.encoding,
                "variables": r.describe(), "value_labels": r.value_labels}
        r.close()
        return meta
    src = _materialise(path, member, interim)
    head = (pd.read_csv(src, nrows=5) if ext == ".csv" else pd.read_stata(src).head())
    return {"file": str(member or path.name), "format": ext, "ncases": None,
            "variables": pd.DataFrame({"name": [c.lower() for c in head.columns]}),
            "value_labels": {}}
