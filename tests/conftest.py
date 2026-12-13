# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import os
import tempfile

import numpy as np
import pytest

# Qt reads its settings location once, at first use: point it at a throwaway folder before
# anything can touch the real ~/.config.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="phph-config-")


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch):
    """Keep the LUT library out of the real home folder while testing."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))


@pytest.fixture
def gradient():
    """A 96x128 linear-light test picture: horizontal ramp, plus colour variation in rows."""
    h, w = 96, 128
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :].repeat(h, 0)
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None].repeat(w, 1)
    return np.stack([x, 0.5 * x + 0.25 * y, 0.2 + 0.6 * y * (1 - x)], axis=-1).astype(np.float32)


@pytest.fixture
def grey_card():
    return np.full((32, 32, 3), 0.18, np.float32)
