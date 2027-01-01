"""Render band codes as a projected PNG for the existing Leaflet map."""

import struct
import zlib

import numpy as np
from pyproj import Transformer


RAMP = ["#086c62", "#2c9b8a", "#75bea4", "#d9d990", "#f0bf68", "#e78951"]


def palette(bands):
    ramp = np.array([[int(color[i:i + 2], 16) for i in (1, 3, 5)] for color in RAMP])
    steps = np.linspace(0, len(ramp) - 1, bands)
    channels = [np.interp(steps, np.arange(len(ramp)), ramp[:, n]) for n in range(3)]
    timed = np.rint(np.column_stack(channels)).astype(np.uint8)
    colors = np.vstack(([118, 127, 125], timed, [167, 73, 113]))
    return ["#" + bytes(map(int, row)).hex() for row in colors]


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def render(grid, path):
    width, height = grid["width"], grid["height"]
    cell = grid["cell_size_m"]
    left, bottom = grid["southwest_m"]
    right, top = left + width * cell, bottom + height * cell
    project = Transformer.from_crs(grid["crs"], "EPSG:3857", always_xy=True)
    inverse = Transformer.from_crs("EPSG:3857", grid["crs"], always_xy=True)
    west, south, east, north = project.transform_bounds(left, bottom, right, top)
    # Sample twice per source cell to preserve discrete bands at oblique edges.
    columns, rows = width * 2, height * 2
    xs = west + (np.arange(columns) + 0.5) * (east - west) / columns
    ys = north - (np.arange(rows) + 0.5) * (north - south) / rows
    x, y = inverse.transform(*np.meshgrid(xs, ys))
    u = np.floor((x - left) / cell).astype(int)
    v = np.floor((y - bottom) / cell).astype(int)
    inside = (0 <= u) & (u < width) & (0 <= v) & (v < height)
    source = np.array([
        np.repeat([code for code, _ in row], [length for _, length in row])
        for row in grid["rows_south_to_north"]
    ], dtype=np.uint8)
    pixels = np.zeros((rows, columns), dtype=np.uint8)
    pixels[inside] = source[v[inside], u[inside]] + 1
    colors = palette(len(grid["band_upper_minutes"]))
    rgb = bytes(3) + b"".join(bytes.fromhex(color[1:]) for color in colors)
    header = struct.pack(">IIBBBBB", columns, rows, 8, 3, 0, 0, 0)
    scanlines = b"".join(b"\0" + row.tobytes() for row in pixels)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) + png_chunk(b"PLTE", rgb)
        + png_chunk(b"tRNS", bytes([0, 70] + [182] * (len(colors) - 1)))
        + png_chunk(b"IDAT", zlib.compress(scanlines, level=9)) + png_chunk(b"IEND", b"")
    )
    lonlat = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    west_lon, south_lat = lonlat.transform(west, south)
    east_lon, north_lat = lonlat.transform(east, north)
    return {
        "bounds_latlon": [[south_lat, west_lon], [north_lat, east_lon]],
        "colors_by_code": colors,
    }
