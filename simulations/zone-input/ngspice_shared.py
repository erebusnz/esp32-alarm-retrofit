"""Run real ngspice through its shared library; no Python circuit solver."""

import ctypes as ct
import os
from ctypes.util import find_library
from pathlib import Path


class Vec(ct.Structure):
    _fields_ = [
        ("name", ct.c_char_p),
        ("type", ct.c_int),
        ("flags", ct.c_short),
        ("real", ct.POINTER(ct.c_double)),
        ("complex", ct.c_void_p),
        ("length", ct.c_int),
    ]


class Spice:
    def __init__(self):
        path = os.environ.get("NGSPICE_DLL")
        if not path and os.name == "nt":
            path = str(
                Path(os.environ.get("ProgramFiles", "C:/Program Files"))
                / "KiCad/10.0/bin/ngspice.dll"
            )
        path = path or find_library("ngspice")
        if not path:
            raise RuntimeError(
                "Install the ngspice shared library or set NGSPICE_DLL to its full path"
            )
        if os.name == "nt":
            self.dll_dir = os.add_dll_directory(str(Path(path).resolve().parent))
        self.dll = ct.CDLL(path)
        self.log = []
        cb = ct.CFUNCTYPE(ct.c_int, ct.c_char_p, ct.c_int, ct.c_void_p)
        self.callback = cb(lambda s, i, u: (self.log.append(s.decode(errors="replace")), 0)[1])
        self.dll.ngSpice_Init(self.callback, None, None, None, None, None, None)
        self.dll.ngSpice_Command.argtypes = [ct.c_char_p]
        self.dll.ngGet_Vec_Info.restype = ct.POINTER(Vec)
        self.dll.ngGet_Vec_Info.argtypes = [ct.c_char_p]
        self.command("version")
        self.version = "\n".join(self.log)

    def command(self, s):
        result = self.dll.ngSpice_Command(s.encode())
        if result:
            raise RuntimeError((s, result, self.log[-10:]))

    def load(self, deck):
        self.command("destroy all")
        self.log = []
        lines = deck.splitlines()
        array = (ct.c_char_p * (len(lines) + 1))(*[s.encode() for s in lines], None)
        if self.dll.ngSpice_Circ(array):
            raise RuntimeError(self.log)

    def vector(self, name):
        import numpy as np

        p = self.dll.ngGet_Vec_Info(name.encode())
        if not p:
            raise RuntimeError((name, self.log))
        return np.ctypeslib.as_array(p.contents.real, shape=(p.contents.length,)).copy()
