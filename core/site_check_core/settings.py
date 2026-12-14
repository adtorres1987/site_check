"""Central Site Check settings.

Fixed domain values (CRS, region) are named constants. Paths can be
overridden with environment variables, so each interface (QGIS,
Docker, CI) points at its own data without touching the code.
"""

import math
import os
from dataclasses import dataclass
from pathlib import Path

AREA_CRS = "EPSG:3310"
"""CRS for computing areas: California Albers (meters, equal area)."""

WEB_CRS = "EPSG:4326"
"""Input and output CRS for the web (WGS 84)."""

AREA_TOLERANCE_PCT = 1.0
"""Largest accepted difference (percentage points) against a reference computation."""

REGION_OUTSIDE_TOLERANCE_PCT = 1.0
"""Largest % of the site that may fall outside the region (digitizing differences)."""

M2_PER_KM2 = 1_000_000.0

MIN_CITY_SHARE_PCT = 1.0
"""Smallest % of the site for naming a city: less is usually data misalignment."""

MAX_BODY_BYTES = 5 * 1024 * 1024
"""Largest request body (5 MiB): far more than a site polygon needs."""

DEFAULT_MAX_SITE_AREA_KM2 = 50.0
"""Largest site area (50 km², about 12,350 acres): it covers large solar projects."""

MAX_SITE_AREA_ENV = "SITE_CHECK_MAX_SITE_AREA_KM2"
"""Environment variable that overrides the maximum area, in km²."""

DEFAULT_MIN_SITE_AREA_M2 = 1.0
"""Smallest site area: less is a degenerate polygon or the wrong CRS."""

MIN_SITE_AREA_ENV = "SITE_CHECK_MIN_SITE_AREA_M2"
"""Environment variable that overrides the minimum area, in m²."""

REFERENCE_DATA_DIR_ENV = "SITE_CHECK_REFERENCE_DIR"
"""Environment variable that overrides the reference layer folder."""

_REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Region:
    """Region the analysis covers.

    Attributes:
        name: Readable name, used in reports and error messages.
        state_fips: State FIPS code.
        county_geoid: County GEOID per the Census (state + county).
        county_name: County name as CDTFA writes it in its city boundaries.
    """

    name: str
    state_fips: str
    county_geoid: str
    county_name: str


REGION = Region(
    name="San Bernardino County, CA",
    state_fips="06",
    county_geoid="06071",
    county_name="San Bernardino County",
)


def reference_data_dir() -> Path:
    """Return the folder where the reference GeoPackages live.

    Returns:
        The path in `SITE_CHECK_REFERENCE_DIR` if it is set; otherwise
        `data/reference/` inside the repository.
    """
    override = os.environ.get(REFERENCE_DATA_DIR_ENV)
    if override:
        return Path(override)
    return _REPO_ROOT / "data" / "reference"


def max_site_area_m2() -> float:
    """Return the maximum site area, in m².

    Returns:
        `SITE_CHECK_MAX_SITE_AREA_KM2` (in km²) if it is set; otherwise
        `DEFAULT_MAX_SITE_AREA_KM2`.

    Raises:
        ValueError: If the variable is not a finite number greater than zero.
    """
    return _positive_env(MAX_SITE_AREA_ENV, DEFAULT_MAX_SITE_AREA_KM2) * M2_PER_KM2


def min_site_area_m2() -> float:
    """Return the minimum site area, in m².

    Returns:
        `SITE_CHECK_MIN_SITE_AREA_M2` if it is set; otherwise `DEFAULT_MIN_SITE_AREA_M2`.

    Raises:
        ValueError: If the variable is not a finite number greater than zero.
    """
    return _positive_env(MIN_SITE_AREA_ENV, DEFAULT_MIN_SITE_AREA_M2)


def _positive_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number, got '{raw}'")
    return value
