"""scripts/inspect_pickle.py

Load a single .pkl file into a pandas DataFrame (or arbitrary object) and
print concise statistics:
 - type
 - shape (if DataFrame/Series/ndarray)
 - dtypes (first 10)
 - memory_usage
 - null counts (first 10)
 - numeric describe()
 - head (first 5 rows)

Usage:
  python scripts/inspect_pickle.py path/to/file.pkl

If pandas is not installed the script will attempt to load via pickle and
print the object's type and repr head.
"""

from __future__ import annotations

import argparse
import pickle
import sys
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
except Exception:
    pd = None
    np = None


def inspect(path: Path):
    if not path.exists():
        print("File not found:", path)
        return 2
    print("Inspecting:", path)
    try:
        if pd is not None:
            obj = pd.read_pickle(path)
            print("Loaded with pandas. Type:", type(obj))
            if hasattr(obj, "shape"):
                print("Shape:", obj.shape)
            try:
                mem = obj.memory_usage(deep=True)
                # memory_usage may return Series for DataFrame; sum to scalar
                if hasattr(mem, "sum"):
                    print("Memory (bytes):", int(mem.sum()))
                else:
                    print("Memory (bytes):", int(mem))
            except Exception:
                pass
            if hasattr(obj, "dtypes"):
                print("\nDtypes (first 10):")
                print(obj.dtypes.head(10))
            if hasattr(obj, "isna"):
                print("\nNull counts (first 10 cols):")
                try:
                    print(obj.isna().sum().head(10))
                except Exception:
                    pass
            # numeric describe
            try:
                num_desc = obj.select_dtypes(include=[np.number]).describe().T
                if not num_desc.empty:
                    print("\nNumeric summary (first 5 numeric cols):")
                    print(num_desc.head(5))
            except Exception:
                pass
            # head
            try:
                print("\nHead:")
                print(obj.head(5))
            except Exception:
                pass
            return 0
        else:
            # fallback: raw pickle
            with open(path, "rb") as fh:
                obj = pickle.load(fh)
            print("Loaded with pickle. Type:", type(obj))
            try:
                s = repr(obj)
                print("repr head:")
                print(s[:1000])
            except Exception:
                pass
            return 0
    except Exception as e:
        print("Error inspecting pickle:", e)
        return 3


def main():
    p = argparse.ArgumentParser()
    p.add_argument("path", help="Path to .pkl file to inspect")
    args = p.parse_args()
    path = Path(args.path)
    rc = inspect(path)
    sys.exit(rc)


if __name__ == "__main__":
    main()
