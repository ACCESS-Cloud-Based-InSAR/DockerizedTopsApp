import importlib
from pathlib import Path

import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.crs import CRS


# the package re-exports the function under the module's name, so import the module explicitly
co = importlib.import_module('isce2_topsapp.convert_offsets')


NODATA = -10000.0


def write_raster(path: Path, bands: list[np.ndarray]) -> None:
    profile = {
        'driver': 'ISCE',
        'crs': CRS.from_epsg(4326),
        'transform': Affine(0.1, 0, 10, 0, -0.1, 40),
        'width': bands[0].shape[1],
        'height': bands[0].shape[0],
        'count': len(bands),
        'dtype': 'float32',
    }
    with rasterio.open(path, 'w', **profile) as ds:
        for i, band in enumerate(bands, start=1):
            ds.write(band.astype('float32'), i)


@pytest.mark.parametrize('flip_azimuth', [False, True])
def test_convert_offsets_azimuth_sign(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flip_azimuth: bool) -> None:
    monkeypatch.chdir(tmp_path)
    Path('merged').mkdir()
    monkeypatch.setattr(co, 'get_conversion_factors', lambda _: (14.0, 2.5))

    azimuth = np.array([[1.0, -2.0, 0.0], [NODATA, 0.5, 3.0]])
    range_ = np.array([[1.0, 2.0, -1.0], [4.0, NODATA, 0.0]])
    amplitude = np.array([[1.0, 1.0, 1.0], [1.0, 1.0, 0.0]])  # last pixel is amplitude no-data
    write_raster(tmp_path / 'offsets.geo', [azimuth, range_])
    write_raster(tmp_path / 'amp.geo', [amplitude])

    co.convert_offsets('offsets.geo', 'amp.geo', 'unused.xml', flip_azimuth=flip_azimuth)

    with rasterio.open('merged/filt_dense_offsets_m.geo') as ds:
        az_m, rg_m = ds.read(1), ds.read(2)

    sign = -1.0 if flip_azimuth else 1.0
    expected_az = np.array([[sign * 14.0, sign * -28.0, 0.0], [NODATA, sign * 7.0, NODATA]], dtype='float32')
    expected_rg = np.array([[2.5, 5.0, -2.5], [10.0, NODATA, NODATA]], dtype='float32')
    np.testing.assert_array_equal(az_m, expected_az)
    np.testing.assert_array_equal(rg_m, expected_rg)
    # zeros stay +0.0 when flipped
    assert not np.signbit(az_m[0, 2])
