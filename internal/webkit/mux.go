package webkit

import (
	"net/http"

	"local/occlusion-draft/web"
)

type Routes struct {
	Path              string
	BodyLimit         int64
	Sample            func() any
	SamplePerspective func() any
	Work              http.HandlerFunc
	Checks            map[string]Check
}

func makeHandler(routes Routes) http.Handler {
	mux := http.NewServeMux()
	mux.Handle("GET /", http.FileServerFS(web.Assets))
	mux.HandleFunc("GET "+routes.Path+"/sample", func(w http.ResponseWriter, r *http.Request) {
		JSON(w, http.StatusOK, routes.Sample())
	})
	if routes.SamplePerspective != nil {
		mux.HandleFunc("GET "+routes.Path+"/perspective-sample", func(w http.ResponseWriter, r *http.Request) {
			JSON(w, http.StatusOK, routes.SamplePerspective())
		})
	}
	mux.HandleFunc("POST "+routes.Path, func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, routes.BodyLimit)
		routes.Work(w, r)
	})
	return securityHeaders(mux)
}
