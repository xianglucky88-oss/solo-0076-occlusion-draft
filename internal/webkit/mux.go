package webkit

import (
	"net/http"

	"local/occlusion-draft/web"
)

type ExtraRoute struct {
	Method string
	Path   string
	Work   http.HandlerFunc
}

type Routes struct {
	Path      string
	BodyLimit int64
	Sample    func() any
	Work      http.HandlerFunc
	Extra     []ExtraRoute
	Checks    map[string]Check
}

func makeHandler(routes Routes) http.Handler {
	mux := http.NewServeMux()
	mux.Handle("GET /", http.FileServerFS(web.Assets))
	mux.HandleFunc("GET "+routes.Path+"/sample", func(w http.ResponseWriter, r *http.Request) {
		JSON(w, http.StatusOK, routes.Sample())
	})
	mux.HandleFunc("POST "+routes.Path, func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, routes.BodyLimit)
		routes.Work(w, r)
	})
	for _, extra := range routes.Extra {
		mux.HandleFunc(extra.Method+" "+extra.Path, func(w http.ResponseWriter, r *http.Request) {
			r.Body = http.MaxBytesReader(w, r.Body, routes.BodyLimit)
			extra.Work(w, r)
		})
	}
	return securityHeaders(mux)
}
