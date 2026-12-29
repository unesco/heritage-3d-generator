"""Local footprints exercise the smooth exporter without fetching map data."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import trimesh
from shapely.geometry import MultiPolygon, Polygon, box

import smooth_export


def city_for(geometry):
    buildings = pd.DataFrame({"geometry": [geometry], "height": [5]})
    return SimpleNamespace(
        extras={"building_gdf": buildings},
        dem=SimpleNamespace(elevation=np.full((16, 20), 7.0)),
        land_cover=SimpleNamespace(classes=np.zeros((16, 20))),
        voxels=SimpleNamespace(meta=SimpleNamespace(meshsize=2.0)),
    )


class CourtyardTests(unittest.TestCase):
    def setUp(self):
        # Use the real projector with a local grid, skipping geodetic setup.
        grid = smooth_export.GridProjector({
            "origin": (10, 40), "u_vec": (0, 1), "v_vec": (1, 0),
            "adj_mesh": (2, 2),
        })
        factory = patch.object(
            smooth_export.GridProjector, "from_city", return_value=grid
        )
        self.addCleanup(factory.stop)
        factory.start()

    def test_multiple_courtyards_and_plain_building(self):
        outer = box(12, 44, 22, 54)
        holes = [box(14, 46, 16, 48), box(18, 48, 20, 52)]
        block = Polygon(outer.exterior, [h.exterior for h in holes])
        city = city_for(MultiPolygon([block, box(24, 44, 28, 48)]))
        courtyard, plain = smooth_export._building_meshes(city, {})

        self.assertTrue(courtyard.is_volume)
        self.assertEqual(courtyard.euler_number, -2)
        self.assertAlmostEqual(courtyard.volume, (100 - 4 - 8) * 5)
        expected_area = 2 * block.area + 5 * block.length
        self.assertAlmostEqual(courtyard.area, expected_area)
        np.testing.assert_allclose(courtyard.bounds, [[2, 4, 7], [12, 14, 12]])
        self.assertTrue(plain.is_volume)
        self.assertAlmostEqual(plain.volume, 16 * 5)

    def test_narrow_courtyards_remain_open(self):
        # Snapping collapses one hole and joins the other to the outer wall.
        holes = [box(16.5, 48.5, 17.5, 49.5), box(12.5, 46, 14.5, 52)]
        shell = box(12, 44, 22, 54).exterior
        block = Polygon(shell, [h.exterior for h in holes])
        building, = smooth_export._building_meshes(city_for(block), {})
        self.assertTrue(building.is_volume)
        self.assertEqual(building.euler_number, -2)
        self.assertAlmostEqual(building.volume, (100 - 1 - 12) * 5)

    def test_courtyard_survives_glb_export(self):
        shell = box(12, 44, 22, 54).exterior
        block = Polygon(shell, [box(15, 47, 19, 51).exterior])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "model.glb"
            result = smooth_export.export_smooth_glb(city_for(block), path)
            self.assertEqual(result, path)
            scene = trimesh.load_scene(path)
        self.assertIn("terrain", scene.geometry)
        building = scene.geometry["building_0"]
        self.assertTrue(building.is_volume)
        self.assertEqual(building.euler_number, 0)
        self.assertAlmostEqual(building.volume, (100 - 16) * 5)


if __name__ == "__main__":
    unittest.main()
