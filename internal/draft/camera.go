package draft

type camera struct {
	right, up, toward Vec
	eye               Vec
	perspective       bool
	focal, near       float64
}

type vertex struct {
	p   Point
	z   float64 // 沿视线方向到眼位的深度
	src int     // 来源网格顶点索引，便于回到三维原边
}

func createCamera(view, up Vec) camera {
	z := unit(view)
	x := unit(cross(up, z))
	return camera{right: x, up: cross(z, x), toward: z}
}

// createPerspectiveCamera 以实际眼位、朝向、纸面上方、焦距和最近距离建立透视相机。
func createPerspectiveCamera(eye, view, up Vec, focal, near float64) camera {
	z := unit(view)
	x := unit(cross(up, z))
	return camera{
		right: x, up: cross(z, x), toward: z,
		eye: eye, perspective: true, focal: focal, near: near,
	}
}

// depth 返回世界点沿视线到眼位的距离。
func (c camera) depth(v Vec) float64 {
	base := v
	if c.perspective {
		base = sub(v, c.eye)
	}
	return dot(base, c.toward)
}

func (c camera) project(v Vec) vertex {
	if !c.perspective {
		return vertex{p: Point{dot(v, c.right), dot(v, c.up)}, z: dot(v, c.toward)}
	}
	d := sub(v, c.eye)
	z := dot(d, c.toward)
	return vertex{
		p: Point{c.focal * dot(d, c.right) / z, c.focal * dot(d, c.up) / z},
		z: z,
	}
}

func projectAll(c camera, vs []Vec) []vertex {
	result := make([]vertex, len(vs))
	for i, v := range vs {
		u := c.project(v)
		u.src = i
		result[i] = u
	}
	return result
}

// q 返回透视深度倒数 1/z；正交模式退化为常量 1（屏幕坐标本身线性）。
func (c camera) q(z float64) float64 {
	if c.perspective {
		return 1.0 / z
	}
	return 1.0
}
