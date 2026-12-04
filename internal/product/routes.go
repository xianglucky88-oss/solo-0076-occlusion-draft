package product

import (
	"local/occlusion-draft/internal/draft"
	"local/occlusion-draft/internal/webkit"
	"net/http"
)

const endpoint = "/api/occlusion-draft"

func Routes() webkit.Routes {
	return webkit.Routes{
		Path: endpoint, BodyLimit: 512 << 10,
		Sample:            func() any { return sample() },
		SamplePerspective: func() any { return perspectiveSample() },
		Work:              render, Checks: checks(),
	}
}
func render(w http.ResponseWriter, r *http.Request) {
	var input draft.Input
	if err := webkit.Decode(r, &input); err != nil {
		webkit.Problem(w, 400, err)
		return
	}
	out, err := draft.Render(r.Context(), input)
	if err != nil {
		webkit.Problem(w, 422, err)
		return
	}
	webkit.JSON(w, 200, out)
}
