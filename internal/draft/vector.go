package draft

import "math"

type Vec [3]float64
type Point [2]float64

func sub(a, b Vec) Vec     { return Vec{a[0] - b[0], a[1] - b[1], a[2] - b[2]} }
func dot(a, b Vec) float64 { return a[0]*b[0] + a[1]*b[1] + a[2]*b[2] }
func cross(a, b Vec) Vec {
	return Vec{a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]}
}
func norm(a Vec) float64              { return math.Sqrt(dot(a, a)) }
func unit(a Vec) Vec                  { n := norm(a); return Vec{a[0] / n, a[1] / n, a[2] / n} }
func edge(a, b, c Point) float64      { return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0]) }
func mix(a, b Point, t float64) Point { return Point{a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t} }
