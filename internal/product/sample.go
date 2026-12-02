package product

import "local/occlusion-draft/internal/draft"

func sample() draft.Input {
	return draft.Input{
		Vertices: []draft.Vec{
			{-2, -1, 0}, {2, -1, 0}, {0, 1.6, 0}, {-0.8, -1.5, 1.6}, {0.8, -1.5, 1.6}, {0.8, 0.8, 1.6}, {-0.8, 0.8, 1.6},
			{-0.8, -1.5, 2.1}, {0.8, -1.5, 2.1}, {0.8, 0.8, 2.1}, {-0.8, 0.8, 2.1},
		},
		Triangles: []draft.Triangle{{0, 1, 2}, {4, 3, 5}, {3, 6, 5}, {7, 8, 9}, {7, 9, 10}, {3, 4, 8}, {3, 8, 7}, {4, 5, 9}, {4, 9, 8}, {5, 6, 10}, {5, 10, 9}, {6, 3, 7}, {6, 7, 10}},
		View:      draft.Vec{0.2, 0.13, 1}, Up: draft.Vec{0, 1, 0}, Crease: 35,
	}
}
